"""Measure Monte Carlo reference convergence and the pre-registered SH control."""

from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np

from reference import Scene, build_scene, estimate_indirect_irradiance, sample_queries


SEED = 20261214
OUTPUT = Path("temp/NeuralIrradianceLab/rd0/baselines.json")
GRID_MIN = np.asarray((-0.90, 0.10, 0.10), dtype=np.float32)
GRID_MAX = np.asarray((0.90, 1.90, 1.90), dtype=np.float32)


def fibonacci_directions(count: int) -> np.ndarray:
    i = np.arange(count, dtype=np.float32)
    y = 1.0 - 2.0 * (i + 0.5) / count
    radius = np.sqrt(np.maximum(0.0, 1.0 - y * y))
    angle = i * np.float32(np.pi * (3.0 - np.sqrt(5.0)))
    return np.stack((np.cos(angle) * radius, y, np.sin(angle) * radius), axis=1).astype(np.float32)


def real_sh2(normals: np.ndarray) -> np.ndarray:
    x, y, z = normals[:, 0], normals[:, 1], normals[:, 2]
    return np.stack(
        (
            np.full_like(x, 0.2820947918),
            0.4886025119 * y,
            0.4886025119 * z,
            0.4886025119 * x,
            1.0925484306 * x * y,
            1.0925484306 * y * z,
            0.3153915653 * (3.0 * z * z - 1.0),
            1.0925484306 * x * z,
            0.5462742153 * (x * x - y * y),
        ),
        axis=1,
    ).astype(np.float32)


def probe_grid(scene: Scene, resolution: int = 8) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    axes = [np.linspace(GRID_MIN[d], GRID_MAX[d], resolution, dtype=np.float32) for d in range(3)]
    xx, yy, zz = np.meshgrid(*axes, indexing="ij")
    positions = np.stack((xx, yy, zz), axis=-1)
    valid = np.ones((resolution, resolution, resolution), dtype=bool)
    for lower, upper in scene.box_bounds:
        valid &= ~np.all((positions >= lower) & (positions <= upper), axis=-1)
    return positions, valid, np.argwhere(valid)


def fit_probe_sh(scene: Scene, seed: int, samples_per_direction: int = 512) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    positions, valid, active_indices = probe_grid(scene)
    active_positions = positions[valid]
    directions = fibonacci_directions(24)
    sample_positions = np.repeat(active_positions, directions.shape[0], axis=0)
    sample_normals = np.tile(directions, (active_positions.shape[0], 1))
    targets = estimate_indirect_irradiance(scene, sample_positions, sample_normals, samples_per_direction, seed)

    basis = real_sh2(directions)
    coefficients_flat = np.linalg.lstsq(basis, targets.reshape(active_positions.shape[0], directions.shape[0], 3).transpose(1, 0, 2).reshape(directions.shape[0], -1), rcond=None)[0]
    coefficients_active = coefficients_flat.reshape(9, active_positions.shape[0], 3).transpose(1, 0, 2)
    coefficients = np.zeros((8, 8, 8, 9, 3), dtype=np.float32)
    coefficients[valid] = coefficients_active
    return positions, valid, coefficients


def evaluate_probe_sh(
    positions: np.ndarray,
    normals: np.ndarray,
    grid_positions: np.ndarray,
    valid: np.ndarray,
    coefficients: np.ndarray,
) -> np.ndarray:
    grid_min = GRID_MIN
    grid_max = GRID_MAX
    resolution = np.asarray(valid.shape, dtype=np.int32)
    coordinate = (positions - grid_min) / (grid_max - grid_min) * (resolution - 1)
    coordinate = np.clip(coordinate, 0.0, resolution - 1.0)
    lower = np.minimum(np.floor(coordinate).astype(np.int32), resolution - 2)
    fraction = coordinate - lower
    blended = np.zeros((positions.shape[0], 9, 3), dtype=np.float32)
    total_weight = np.zeros(positions.shape[0], dtype=np.float32)

    for ox in (0, 1):
        for oy in (0, 1):
            for oz in (0, 1):
                index = lower + np.asarray((ox, oy, oz), dtype=np.int32)
                weight = (
                    (fraction[:, 0] if ox else 1.0 - fraction[:, 0])
                    * (fraction[:, 1] if oy else 1.0 - fraction[:, 1])
                    * (fraction[:, 2] if oz else 1.0 - fraction[:, 2])
                )
                is_valid = valid[index[:, 0], index[:, 1], index[:, 2]]
                weight = weight * is_valid
                blended += coefficients[index[:, 0], index[:, 1], index[:, 2]] * weight[:, None, None]
                total_weight += weight

    missing = total_weight <= 1.0e-8
    if missing.any():
        valid_positions = grid_positions[valid]
        valid_coefficients = coefficients[valid]
        nearest = np.argmin(
            np.sum((positions[missing, None, :] - valid_positions[None, :, :]) ** 2, axis=2), axis=1
        )
        blended[missing] = valid_coefficients[nearest]
        total_weight[missing] = 1.0
    blended /= total_weight[:, None, None]
    return np.einsum("ni,nic->nc", real_sh2(normals), blended)


def statistics(target: np.ndarray, prediction: np.ndarray) -> dict[str, float]:
    difference = prediction.astype(np.float64) - target.astype(np.float64)
    absolute = np.abs(difference)
    return {
        "mae": float(np.mean(absolute)),
        "rmse": float(np.sqrt(np.mean(difference * difference))),
        "p95_absolute_error": float(np.quantile(absolute, 0.95)),
        "p99_absolute_error": float(np.quantile(absolute, 0.99)),
        "max_absolute_error": float(np.max(absolute)),
        "target_mean": float(np.mean(target)),
    }


def run() -> dict[str, object]:
    scene = build_scene()
    result: dict[str, object] = {"seed": SEED, "scene_triangles": int(scene.triangles.shape[0])}

    convergence_positions, convergence_normals = sample_queries(scene, 32, SEED + 1)
    convergence: dict[str, object] = {}
    reference_start = time.perf_counter()
    reference = estimate_indirect_irradiance(scene, convergence_positions, convergence_normals, 32768, SEED + 10)
    reference_seconds = time.perf_counter() - reference_start
    for spp in (128, 512, 2048, 4096, 8192, 16384):
        estimate = estimate_indirect_irradiance(scene, convergence_positions, convergence_normals, spp, SEED + spp)
        convergence[str(spp)] = statistics(reference, estimate)
    repeat = estimate_indirect_irradiance(scene, convergence_positions, convergence_normals, 32768, SEED + 11)
    convergence["independent_32768_spp_repeat"] = statistics(reference, repeat)
    convergence["reference_32768_spp_mean"] = float(np.mean(reference))
    convergence["reference_32768_spp_seconds"] = reference_seconds
    result["reference_convergence"] = convergence

    held_positions, held_normals = sample_queries(scene, 128, SEED + 2)
    held_reference = estimate_indirect_irradiance(scene, held_positions, held_normals, 32768, SEED + 3)
    grid_positions, grid_valid, grid_coefficients = fit_probe_sh(scene, SEED + 4, samples_per_direction=512)
    sh_prediction = evaluate_probe_sh(held_positions, held_normals, grid_positions, grid_valid, grid_coefficients)
    result["uniform_sh_probe_control"] = {
        "grid_resolution": list(grid_valid.shape),
        "valid_probe_count": int(np.count_nonzero(grid_valid)),
        "direction_samples_per_probe": 24,
        "reference_spp_per_direction": 512,
        "fp32_coefficient_bytes": int(np.count_nonzero(grid_valid) * 9 * 3 * 4),
        "comparison_reference_spp": 32768,
        **statistics(held_reference, sh_prediction),
    }

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        OUTPUT.parent / "control_arrays.npz",
        held_positions=held_positions,
        held_normals=held_normals,
        held_reference=held_reference,
        sh_prediction=sh_prediction,
        grid_positions=grid_positions,
        grid_valid=grid_valid,
        grid_coefficients=grid_coefficients,
    )
    OUTPUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    run()
