"""Train and evaluate a small Neural Irradiance Volume research prototype."""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

import mitsuba as mi
import numpy as np
import torch
from torch import nn

from measure_controls import evaluate_probe_sh
from reference import build_scene, estimate_indirect_irradiance, primary_buffer, sample_queries


SEED = 20261214
WORLD_MIN = np.asarray((-1.0, 0.0, 0.0), dtype=np.float32)
WORLD_MAX = np.asarray((1.0, 2.0, 2.0), dtype=np.float32)
OUTPUT_DIR = Path("temp/NeuralIrradianceLab/rd1")
CONTROL_ARRAYS = Path("temp/NeuralIrradianceLab/rd0/control_arrays.npz")
GATES_PATH = Path("experiments/NeuralIrradianceLab/captures/rd0/gates.json")


class IrradianceMLP(nn.Module):
    """Four-layer coordinate MLP with Fourier position encoding."""

    def __init__(self, width: int = 64, bands: int = 8) -> None:
        super().__init__()
        self.bands = bands
        encoded_position_width = 3 + 6 * bands
        input_width = encoded_position_width + 3
        self.layers = nn.Sequential(
            nn.Linear(input_width, width),
            nn.ReLU(inplace=True),
            nn.Linear(width, width),
            nn.ReLU(inplace=True),
            nn.Linear(width, width),
            nn.ReLU(inplace=True),
            nn.Linear(width, 3),
        )
        frequencies = (2.0 ** torch.arange(bands, dtype=torch.float32)) * torch.pi
        self.register_buffer("frequencies", frequencies, persistent=True)

    def forward(self, position: torch.Tensor, normal: torch.Tensor) -> torch.Tensor:
        phase = position.unsqueeze(-1) * self.frequencies
        encoded = torch.cat(
            (position, torch.sin(phase).flatten(1), torch.cos(phase).flatten(1), normal),
            dim=1,
        )
        return torch.nn.functional.softplus(self.layers(encoded))


class HashIrradianceMLP(nn.Module):
    """Compact multilevel hash-grid encoding with a small irradiance MLP."""

    def __init__(self) -> None:
        super().__init__()
        self.resolutions = (8, 16, 32, 64, 128)
        self.table_sizes = (256, 512, 1024, 2048, 2048)
        self.features_per_level = 2
        self.register_buffer(
            "corner_offsets",
            torch.tensor(
                [(x, y, z) for x in (0, 1) for y in (0, 1) for z in (0, 1)],
                dtype=torch.int64,
            ),
            persistent=False,
        )
        self.tables = nn.ParameterList()
        for table_size in self.table_sizes:
            table = nn.Parameter(torch.empty(table_size, self.features_per_level))
            nn.init.uniform_(table, -1.0e-4, 1.0e-4)
            self.tables.append(table)
        encoded_width = len(self.resolutions) * self.features_per_level + 3
        width = 28
        self.layers = nn.Sequential(
            nn.Linear(encoded_width, width),
            nn.ReLU(inplace=True),
            nn.Linear(width, width),
            nn.ReLU(inplace=True),
            nn.Linear(width, width),
            nn.ReLU(inplace=True),
            nn.Linear(width, 3),
        )

    @staticmethod
    def _hash(indices: torch.Tensor, table_size: int) -> torch.Tensor:
        x, y, z = indices.unbind(dim=-1)
        return torch.remainder(x ^ (y * 2654435761) ^ (z * 805459861), table_size)

    def _encode(self, position: torch.Tensor) -> torch.Tensor:
        encoded_levels: list[torch.Tensor] = []
        for resolution, table in zip(self.resolutions, self.tables, strict=True):
            grid = position * float(resolution - 1)
            lower = torch.floor(grid).to(torch.int64)
            lower = torch.minimum(lower, torch.full_like(lower, resolution - 2))
            lower = torch.clamp(lower, min=0)
            fraction = grid - lower.to(grid.dtype)
            offsets = self.corner_offsets
            corner = lower[:, None, :] + offsets[None, :, :]
            hashed = self._hash(corner, table.shape[0])
            fraction_x = fraction[:, 0:1]
            fraction_y = fraction[:, 1:2]
            fraction_z = fraction[:, 2:3]
            weight_x = torch.where(offsets[None, :, 0] == 1, fraction_x, 1.0 - fraction_x)
            weight_y = torch.where(offsets[None, :, 1] == 1, fraction_y, 1.0 - fraction_y)
            weight_z = torch.where(offsets[None, :, 2] == 1, fraction_z, 1.0 - fraction_z)
            weight = weight_x * weight_y * weight_z
            level = (table[hashed] * weight[:, :, None]).sum(dim=1)
            encoded_levels.append(level)
        return torch.cat(encoded_levels, dim=1)

    def forward(self, position: torch.Tensor, normal: torch.Tensor) -> torch.Tensor:
        encoded = torch.cat((self._encode(position), normal), dim=1)
        return torch.nn.functional.softplus(self.layers(encoded))


def normalize_position(position: np.ndarray) -> np.ndarray:
    return np.clip((position - WORLD_MIN) / (WORLD_MAX - WORLD_MIN), 0.0, 1.0).astype(np.float32)


def query_metrics(target: np.ndarray, prediction: np.ndarray) -> dict[str, float]:
    error = prediction.astype(np.float64) - target.astype(np.float64)
    absolute = np.abs(error)
    signal_peak = max(float(np.max(target)), 1.0e-8)
    mse = float(np.mean(error * error))
    luminance_error = error @ np.asarray((0.2126, 0.7152, 0.0722), dtype=np.float64)
    return {
        "mae": float(np.mean(absolute)),
        "rmse": float(np.sqrt(mse)),
        "p95_absolute_error": float(np.quantile(absolute, 0.95)),
        "p99_absolute_error": float(np.quantile(absolute, 0.99)),
        "max_absolute_error": float(np.max(absolute)),
        "psnr_db_supporting_only": float(10.0 * np.log10((signal_peak * signal_peak) / max(mse, 1.0e-20))),
        "target_mean": float(np.mean(target)),
        "target_p99": float(np.quantile(target, 0.99)),
        "luminance_mae": float(np.mean(np.abs(luminance_error))),
        "luminance_rmse": float(np.sqrt(np.mean(luminance_error * luminance_error))),
        "luminance_p95_absolute_error": float(np.quantile(np.abs(luminance_error), 0.95)),
    }


def paired_bootstrap_improvement(
    target: np.ndarray, candidate: np.ndarray, control: np.ndarray, seed: int
) -> dict[str, float]:
    candidate_error = np.mean((candidate.astype(np.float64) - target.astype(np.float64)) ** 2, axis=1)
    control_error = np.mean((control.astype(np.float64) - target.astype(np.float64)) ** 2, axis=1)
    per_query_improvement = control_error - candidate_error
    generator = np.random.default_rng(seed)
    rows = generator.integers(0, per_query_improvement.size, size=(10000, per_query_improvement.size))
    bootstrap_means = per_query_improvement[rows].mean(axis=1)
    return {
        "resamples": 10000,
        "seed": seed,
        "mean_sh_squared_error_minus_candidate_squared_error": float(np.mean(per_query_improvement)),
        "confidence_95_lower": float(np.quantile(bootstrap_means, 0.025)),
        "confidence_95_upper": float(np.quantile(bootstrap_means, 0.975)),
        "gate_pass": bool(np.quantile(bootstrap_means, 0.025) > 0.0),
    }


def rgb_image_metrics(target: np.ndarray, prediction: np.ndarray) -> dict[str, float]:
    error = prediction.astype(np.float64) - target.astype(np.float64)
    absolute = np.abs(error)
    luminance_error = error @ np.asarray((0.2126, 0.7152, 0.0722), dtype=np.float64)
    return {
        "linear_rgb_mae": float(np.mean(absolute)),
        "linear_rgb_rmse": float(np.sqrt(np.mean(error * error))),
        "linear_rgb_p95_absolute_error": float(np.quantile(absolute, 0.95)),
        "linear_rgb_p99_absolute_error": float(np.quantile(absolute, 0.99)),
        "linear_rgb_max_absolute_error": float(np.max(absolute)),
        "luminance_mae": float(np.mean(np.abs(luminance_error))),
        "luminance_rmse": float(np.sqrt(np.mean(luminance_error * luminance_error))),
        "luminance_p95_absolute_error": float(np.quantile(np.abs(luminance_error), 0.95)),
    }


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _to_display(linear: np.ndarray) -> np.ndarray:
    mapped = np.maximum(linear, 0.0)
    mapped = mapped / (1.0 + mapped)
    srgb = np.where(mapped <= 0.0031308, mapped * 12.92, 1.055 * np.power(mapped, 1.0 / 2.4) - 0.055)
    return np.clip(np.rint(srgb * 255.0), 0.0, 255.0).astype(np.uint8)


def write_png(path: Path, linear: np.ndarray, normalize_error: bool = False) -> None:
    image = np.asarray(linear, dtype=np.float32)
    if normalize_error:
        scale = max(float(np.quantile(image, 0.99)), 1.0e-8)
        image = np.clip(image / scale, 0.0, 1.0)
        image = np.repeat(image, 3, axis=2) if image.shape[2] == 1 else image
        image = np.uint8(np.rint(image * 255.0))
    else:
        image = _to_display(image)
    mi.Bitmap(image).write(str(path))


def predict(model: nn.Module, positions: np.ndarray, normals: np.ndarray, device: torch.device, batch_size: int = 65536) -> np.ndarray:
    position_tensor = torch.from_numpy(normalize_position(positions))
    normal_tensor = torch.from_numpy(normals.astype(np.float32))
    outputs: list[np.ndarray] = []
    model.eval()
    with torch.inference_mode():
        for start in range(0, position_tensor.shape[0], batch_size):
            p = position_tensor[start : start + batch_size].to(device)
            n = normal_tensor[start : start + batch_size].to(device)
            outputs.append(model(p, n).cpu().numpy())
    return np.concatenate(outputs, axis=0) if outputs else np.empty((0, 3), dtype=np.float32)


def benchmark_full_hd(
    model: nn.Module, device: torch.device, warmups: int = 10, repeats: int = 50
) -> dict[str, float]:
    count = 1920 * 1080
    allocation_baseline = torch.cuda.memory_allocated(device)
    torch.cuda.reset_peak_memory_stats(device)
    position = torch.rand((count, 3), device=device, dtype=torch.float32)
    normal = torch.randn((count, 3), device=device, dtype=torch.float32)
    normal = torch.nn.functional.normalize(normal, dim=1)
    model.eval()

    def evaluate() -> None:
        with torch.inference_mode():
            for start in range(0, count, 131072):
                model(position[start : start + 131072], normal[start : start + 131072])

    for _ in range(warmups):
        evaluate()
    torch.cuda.synchronize(device)
    starts = torch.cuda.Event(enable_timing=True)
    ends = torch.cuda.Event(enable_timing=True)
    durations: list[float] = []
    for _ in range(repeats):
        starts.record()
        evaluate()
        ends.record()
        ends.synchronize()
        durations.append(float(starts.elapsed_time(ends)))
    return {
        "resolution": "1920x1080",
        "warmup_runs": warmups,
        "repeats": repeats,
        "median_ms": float(np.median(durations)),
        "p95_ms": float(np.quantile(durations, 0.95)),
        "min_ms": float(np.min(durations)),
        "peak_additional_allocated_vram_bytes": int(torch.cuda.max_memory_allocated(device) - allocation_baseline),
        "measurement": "CUDA events; warmed up; chunked PyTorch inference; excludes G-buffer generation and presentation",
    }


def train_model(
    positions: np.ndarray,
    normals: np.ndarray,
    targets: np.ndarray,
    steps: int,
    batch_size: int,
    device: torch.device,
    candidate: str,
) -> tuple[nn.Module, dict[str, float]]:
    torch.manual_seed(SEED)
    if candidate == "fourier":
        model: nn.Module = IrradianceMLP(width=64, bands=8).to(device)
    elif candidate == "hash":
        model = HashIrradianceMLP().to(device)
    else:
        raise ValueError(f"Unknown candidate: {candidate}")
    optimizer = torch.optim.Adam(model.parameters(), lr=1.0e-2)
    p = torch.from_numpy(normalize_position(positions)).to(device)
    n = torch.from_numpy(normals.astype(np.float32)).to(device)
    target = torch.from_numpy(targets.astype(np.float32)).to(device)
    generator = torch.Generator(device=device)
    generator.manual_seed(SEED)
    loss_start = time.perf_counter()
    loss_value = 0.0
    for _ in range(steps):
        indices = torch.randint(0, p.shape[0], (batch_size,), generator=generator, device=device)
        prediction = model(p[indices], n[indices])
        denominator = prediction.detach().square() + 0.01
        loss = ((prediction - target[indices]).square() / denominator).mean()
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        optimizer.step()
        loss_value = float(loss.detach().item())
    torch.cuda.synchronize(device)
    elapsed = time.perf_counter() - loss_start
    return model, {"steps": steps, "batch_size": batch_size, "final_relative_loss": loss_value, "training_seconds": elapsed}


def run(quick: bool = False, candidate: str = "fourier") -> dict[str, object]:
    if not torch.cuda.is_available():
        raise RuntimeError("PyTorch CUDA is unavailable")
    device = torch.device("cuda")
    output_dir = OUTPUT_DIR if candidate == "fourier" else Path("temp/NeuralIrradianceLab/rd1_hash")
    output_dir.mkdir(parents=True, exist_ok=True)
    scene = build_scene()

    if quick:
        raise RuntimeError("The excluded exploratory pilot is not an R1 acceptance run; use --full")

    training_count = 4096
    training_spp = 512
    steps = 12000
    batch_size = 1024
    image_width = 128
    image_height = 128
    image_spp = 2048

    if not CONTROL_ARRAYS.exists():
        raise FileNotFoundError(f"Run the registered R0 controls first: {CONTROL_ARRAYS}")
    controls = np.load(CONTROL_ARRAYS)
    held_positions = controls["held_positions"]
    held_normals = controls["held_normals"]
    held_reference = controls["held_reference"]
    sh_held_prediction = controls["sh_prediction"]
    gates = json.loads(GATES_PATH.read_text(encoding="utf-8"))

    train_positions, train_normals = sample_queries(scene, training_count, SEED + 1)
    train_targets = estimate_indirect_irradiance(
        scene, train_positions, train_normals, training_spp, SEED + 10
    )
    model, training = train_model(
        train_positions, train_normals, train_targets, steps, batch_size, device, candidate
    )
    held_prediction = predict(model, held_positions, held_normals, device)
    held_validation = query_metrics(held_reference, held_prediction)
    sh_validation = query_metrics(held_reference, sh_held_prediction)
    paired_comparison = paired_bootstrap_improvement(
        held_reference, held_prediction, sh_held_prediction, SEED + 30
    )
    candidate_p95 = held_validation["p95_absolute_error"]
    allowed_p95 = (
        gates["quality"]["control"]["held_out_p95_absolute_error"]
        + gates["reference"]["measured_repeat_p95_absolute_error"]
    )

    pixels, primary_positions, primary_normals, primary_albedos = primary_buffer(
        scene, image_width, image_height
    )
    image_reference_irradiance = estimate_indirect_irradiance(
        scene, primary_positions, primary_normals, image_spp, SEED + 20
    )
    image_prediction_irradiance = predict(model, primary_positions, primary_normals, device)
    image_sh_irradiance = evaluate_probe_sh(
        primary_positions,
        primary_normals,
        controls["grid_positions"],
        controls["grid_valid"],
        controls["grid_coefficients"],
    )
    reference_linear = np.zeros((image_height * image_width, 3), dtype=np.float32)
    prediction_linear = np.zeros_like(reference_linear)
    sh_linear = np.zeros_like(reference_linear)
    reference_linear[pixels] = primary_albedos * image_reference_irradiance / np.float32(np.pi)
    prediction_linear[pixels] = primary_albedos * image_prediction_irradiance / np.float32(np.pi)
    sh_linear[pixels] = primary_albedos * image_sh_irradiance / np.float32(np.pi)
    reference_linear = reference_linear.reshape(image_height, image_width, 3)
    prediction_linear = prediction_linear.reshape(image_height, image_width, 3)
    sh_linear = sh_linear.reshape(image_height, image_width, 3)
    reference_surface = primary_albedos * image_reference_irradiance / np.float32(np.pi)
    prediction_surface = primary_albedos * image_prediction_irradiance / np.float32(np.pi)
    sh_surface = primary_albedos * image_sh_irradiance / np.float32(np.pi)
    image_candidate_metrics = rgb_image_metrics(reference_surface, prediction_surface)
    image_sh_metrics = rgb_image_metrics(reference_surface, sh_surface)
    alpha_input = np.ones((image_height, image_width), dtype=np.float32)
    alpha_output = alpha_input.copy()

    write_png(output_dir / "indirect_reference.png", reference_linear)
    write_png(output_dir / "indirect_neural.png", prediction_linear)
    write_png(output_dir / "indirect_sh_control.png", sh_linear)
    write_png(output_dir / "candidate_reference_error.png", np.abs(prediction_linear - reference_linear), normalize_error=True)
    write_png(output_dir / "sh_reference_error.png", np.abs(sh_linear - reference_linear), normalize_error=True)
    checkpoint_path = output_dir / f"niv_{candidate}_mlp.pt"
    torch.save(model.state_dict(), checkpoint_path)

    deterministic_repeat_a = predict(model, held_positions, held_normals, device)
    deterministic_repeat_b = predict(model, held_positions, held_normals, device)
    deterministic_max_difference = float(np.max(np.abs(deterministic_repeat_a - deterministic_repeat_b)))

    moving_positions = np.stack(
        (
            np.linspace(-0.80, 0.80, 32, dtype=np.float32),
            np.full(32, 1.00, dtype=np.float32),
            np.full(32, 1.00, dtype=np.float32),
        ),
        axis=1,
    )
    moving_normals = np.tile(np.asarray((0.0, 1.0, 0.0), dtype=np.float32), (32, 1))
    moving_reference = estimate_indirect_irradiance(
        scene, moving_positions, moving_normals, 32768, SEED + 21
    )
    moving_prediction = predict(model, moving_positions, moving_normals, device)
    moving_metrics = query_metrics(moving_reference, moving_prediction)

    parameter_count = sum(parameter.numel() for parameter in model.parameters())
    timing = benchmark_full_hd(model, device, warmups=10, repeats=50)
    memory_gate_bytes = gates["performance_and_memory"]["additional_vram_gate_bytes"]
    latency_gate_ms = 16.67
    metrics: dict[str, object] = {
        "status": "R1 candidate comparison; human visual review pending; no product-path claim",
        "method": (
            "four-layer width-64 MLP, eight-band Fourier position encoding, raw normal input, relative L2 training loss"
            if candidate == "fourier"
            else "five-level 2-feature multilevel hash encoding, table sizes 256/512/1024/2048/2048, three-layer width-28 MLP, raw normal input, relative L2 training loss"
        ),
        "training": training,
        "training_data": {
            "query_count": training_count,
            "samples_per_query": training_spp,
            "position_normal_distribution": "seeded mixed surface and free-volume samples",
            "seed": SEED + 1,
        },
        "held_out_query_validation": {
            "candidate": held_validation,
            "matched_memory_sh_control": sh_validation,
            "candidate_p95_gate_limit": allowed_p95,
            "paired_bootstrap_mse_improvement": paired_comparison,
        },
        "indirect_image": {
            "resolution": f"{image_width}x{image_height}",
            "samples_per_pixel_query": image_spp,
            "visible_surface_queries": int(pixels.size),
            "candidate_vs_path_traced_reference": image_candidate_metrics,
            "matched_memory_sh_vs_path_traced_reference": image_sh_metrics,
            "alpha_max_absolute_difference": float(np.max(np.abs(alpha_output - alpha_input))),
            "reference_is_mc_noisy": True,
        },
        "temporal_and_moving_query_checks": {
            "identical_query_three_inference_max_difference": deterministic_max_difference,
            "determinism_gate_pass": deterministic_max_difference <= 1.0e-6,
            "moving_object_world_path_query_count": int(moving_positions.shape[0]),
            "moving_object_candidate_vs_path_traced_reference": moving_metrics,
        },
        "inference_1080p": timing,
        "model": {
            "parameter_count": parameter_count,
            "fp32_parameter_bytes": parameter_count * 4,
            "fp32_state_dict_tensor_bytes": sum(
                tensor.numel() * tensor.element_size() for tensor in model.state_dict().values()
            ),
            "bytes_relative_to_sh_control": (
                sum(tensor.numel() * tensor.element_size() for tensor in model.state_dict().values())
                / gates["quality"]["control"]["fp32_coefficient_bytes"]
            ),
            "candidate": candidate,
            "checkpoint": str(checkpoint_path),
            "checkpoint_sha256": sha256_file(checkpoint_path),
        },
        "gate_results": {
            "paired_quality_pass": paired_comparison["gate_pass"],
            "tail_error_pass": candidate_p95 <= allowed_p95,
            "determinism_pass": deterministic_max_difference <= 1.0e-6,
            "latency_pass": timing["p95_ms"] <= latency_gate_ms,
            "latency_gate_ms": latency_gate_ms,
            "additional_memory_pass": timing["peak_additional_allocated_vram_bytes"] <= memory_gate_bytes,
            "additional_memory_gate_bytes": memory_gate_bytes,
            "visual_review": "pending human review",
        },
        "environment": {
            "torch": torch.__version__,
            "torch_cuda": torch.version.cuda,
            "gpu": torch.cuda.get_device_name(device),
            "mitsuba": mi.__version__,
            "mitsuba_variant": mi.variant(),
            "seed": SEED,
        "quick_mode": False,
        },
        "limitations": [
            "Reference labels use the lab's own cosine-sampled CPU Monte Carlo tracer for a synthetic diffuse room.",
            "This is a small MLP NIV variant, not the paper's hash-grid capacity sweep.",
            "The 128x128 image is a bounded quality-review fixture; the 1080p benchmark uses synthetic random position/normal queries and is model-only.",
            "1080p timing is PyTorch CUDA inference only; it excludes rasterization, G-buffer generation, direct light, and presentation.",
            "No Artifact C++/Diligent integration, D3D12/Vulkan parity, or product image quality is evaluated.",
        ],
    }
    np.savez_compressed(
        output_dir / "comparison_arrays.npz",
        held_positions=held_positions,
        held_normals=held_normals,
        held_reference=held_reference,
        held_candidate=held_prediction,
        held_sh_control=sh_held_prediction,
        moving_positions=moving_positions,
        moving_reference=moving_reference,
        moving_candidate=moving_prediction,
        alpha_input=alpha_input,
        alpha_output=alpha_output,
    )
    (output_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    (output_dir / "manifest.json").write_text(
        json.dumps(
            {
                "fixture": "generated Cornell-room-style diffuse scene",
                "fixture_triangles": int(scene.triangles.shape[0]),
                "seed": SEED,
                "candidate": candidate,
                "training_queries": training_count,
                "training_spp": training_spp,
                "held_out_queries": int(held_positions.shape[0]),
                "held_out_reference_spp": gates["reference"]["reference_samples_per_query"],
                "reference_max_bounces": 5,
                "training_steps": steps,
                "image_resolution": [image_width, image_height],
                "image_reference_spp": image_spp,
                "source_hashes": {
                    "run_experiment.py": sha256_file(Path(__file__)),
                    "reference.py": sha256_file(Path(__file__).with_name("reference.py")),
                    "measure_controls.py": sha256_file(Path(__file__).with_name("measure_controls.py")),
                    "r0_control_arrays.npz": sha256_file(CONTROL_ARRAYS),
                },
                "outputs": [
                    "indirect_reference.png",
                    "indirect_neural.png",
                    "indirect_sh_control.png",
                    "candidate_reference_error.png",
                    "sh_reference_error.png",
                    checkpoint_path.name,
                    "comparison_arrays.npz",
                    "metrics.json",
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(json.dumps(metrics, indent=2))
    return metrics


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--full", action="store_true", help="Run the registered R1 candidate comparison")
    parser.add_argument("--candidate", choices=("fourier", "hash"), default="fourier")
    args = parser.parse_args()
    if not args.full:
        parser.error("R1 comparison requires --full; the excluded pilot cannot be reused")
    run(quick=not args.full, candidate=args.candidate)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
