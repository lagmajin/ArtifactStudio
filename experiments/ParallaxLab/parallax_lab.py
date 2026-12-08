"""Deterministic synthetic evaluation for single-image 2.5D parallax.

This offline proxy compares forward-splatted RGB-D against an oracle that
retains the original independently composited scene layers. It is not the
Artifact renderer and deliberately implements no hole filling.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import time
from pathlib import Path

import numpy as np
import PIL
from PIL import Image, ImageDraw, ImageFilter


SEED = 20261117
WIDTH = 384
HEIGHT = 256
DISPARITIES = (0, -2, 2, -4, 4, -8, 8, -16, 16)
SCENES = ("flat_disc", "thin_branches", "soft_glass", "stacked_shapes")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def save_rgb(path: Path, image: np.ndarray) -> None:
    Image.fromarray(np.clip(np.rint(image), 0, 255).astype(np.uint8), "RGB").save(path)


def save_l(path: Path, image: np.ndarray) -> None:
    Image.fromarray(np.clip(np.rint(image * 255 if image.dtype.kind == "f" else image),
                            0, 255).astype(np.uint8), "L").save(path)


def antialiased_shape(draw_fn, blur: float = 0.0) -> np.ndarray:
    scale = 4
    canvas = Image.new("L", (WIDTH * scale, HEIGHT * scale), 0)
    draw_fn(ImageDraw.Draw(canvas), scale)
    if blur:
        canvas = canvas.filter(ImageFilter.GaussianBlur(blur * scale))
    canvas = canvas.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    return np.asarray(canvas, dtype=np.float32) / 255.0


def background_for(scene_id: int) -> np.ndarray:
    y, x = np.mgrid[0:HEIGHT, 0:WIDTH]
    x = x.astype(np.float32) / (WIDTH - 1)
    y = y.astype(np.float32) / (HEIGHT - 1)
    phase = scene_id * 0.47
    base = np.stack((
        36 + 28 * x + 10 * np.sin(8 * y + phase),
        64 + 35 * y + 13 * np.sin(6 * x + phase),
        90 + 38 * (1 - x) + 11 * np.cos(7 * (x + y) + phase),
    ), axis=-1)
    rng = np.random.default_rng(SEED + scene_id)
    grain = rng.normal(0.0, 1.25, (HEIGHT, WIDTH, 1)).astype(np.float32)
    return np.clip(base + grain, 0, 255).astype(np.float32)


def composite(background: np.ndarray, layers: list[dict]) -> np.ndarray:
    image = background.copy()
    for layer in layers:
        alpha = layer["alpha"][..., None]
        image = layer["rgb"] * alpha + image * (1.0 - alpha)
    return image


def shift_plane(image: np.ndarray, dx: int, fill: np.ndarray | float = 0) -> np.ndarray:
    out = np.empty_like(image)
    out[...] = fill
    if dx == 0:
        out[...] = image
    elif dx > 0:
        out[:, dx:] = image[:, :-dx]
    else:
        out[:, :dx] = image[:, -dx:]
    return out


def rgb_for(color: tuple[int, int, int]) -> np.ndarray:
    return np.broadcast_to(np.array(color, np.float32), (HEIGHT, WIDTH, 3)).copy()


def make_scene(name: str) -> tuple[np.ndarray, np.ndarray, list[dict], np.ndarray]:
    scene_id = SCENES.index(name)
    background = np.rint(np.clip(background_for(scene_id), 0, 255)).astype(np.float32)
    layers: list[dict] = []
    if name == "flat_disc":
        alpha = antialiased_shape(lambda d, s: d.ellipse(
            (112*s, 49*s, 270*s, 214*s), fill=255))
        layers.append({"name": "disc", "depth": 1.0, "alpha": alpha,
                       "rgb": rgb_for((232, 126, 54))})
    elif name == "thin_branches":
        def draw_branches(draw, s):
            paths = [((41, 210), (84, 172), (112, 124), (144, 90), (174, 34)),
                     ((105, 135), (72, 112), (52, 82)),
                     ((123, 113), (164, 126), (201, 158)),
                     ((144, 90), (183, 66), (217, 49)),
                     ((82, 172), (61, 196), (34, 203)),
                     ((163, 127), (176, 165), (203, 186))]
            widths = (3, 2, 2, 1, 2, 1)
            for path, width in zip(paths, widths):
                points = [(x*s, y*s) for x, y in path]
                draw.line(points, fill=255, width=width*s, joint="curve")
                for x, y in path[1:-1]:
                    r = max(1, width) * s
                    draw.ellipse((x*s-r, y*s-r, x*s+r, y*s+r), fill=255)
        alpha = antialiased_shape(draw_branches)
        layers.append({"name": "branches", "depth": 1.0, "alpha": alpha,
                       "rgb": rgb_for((226, 208, 134))})
    elif name == "soft_glass":
        alpha = antialiased_shape(lambda d, s: d.rounded_rectangle(
            (91*s, 42*s, 283*s, 218*s), radius=19*s, fill=156), blur=1.4)
        y, x = np.mgrid[0:HEIGHT, 0:WIDTH]
        streak = np.exp(-((x - (117 + 0.34*y)) / 3.2) ** 2) * 0.25
        alpha = np.clip(alpha + streak.astype(np.float32), 0, 0.82)
        glass = np.empty((HEIGHT, WIDTH, 3), np.float32)
        glass[...] = (177, 216, 224)
        gloss = np.clip(streak[..., None] * np.array([190, 200, 205]), 0, 65)
        layers.append({"name": "glass", "depth": 1.0, "alpha": alpha,
                       "rgb": np.clip(glass + gloss, 0, 255)})
    else:
        shapes = [((72, 69, 203, 198), (223, 93, 70), 0.38),
                  ((151, 37, 300, 163), (85, 189, 154), 0.68),
                  ((217, 102, 348, 221), (100, 131, 231), 1.0)]
        for index, (box, color, depth) in enumerate(shapes):
            alpha = antialiased_shape(lambda d, s, b=box:
                d.rounded_rectangle(tuple(v*s for v in b), radius=14*s, fill=255))
            layers.append({"name": f"shape_{index}", "depth": depth,
                           "alpha": alpha, "rgb": rgb_for(color)})

    for layer in layers:
        layer["rgb"] = np.rint(np.clip(layer["rgb"], 0, 255)).astype(np.float32)
        layer["alpha"] = np.rint(np.clip(layer["alpha"], 0, 1) * 255).astype(np.float32) / 255.0

    source = np.rint(np.clip(composite(background, layers), 0, 255)).astype(np.float32)
    depth = np.full((HEIGHT, WIDTH), 0.12, dtype=np.float32)
    for layer in layers:
        mask = layer["alpha"] > 0.5
        depth[mask] = layer["depth"]
    depth = np.rint(np.clip(depth, 0, 1) * 255).astype(np.float32) / 255.0
    # The disocclusion oracle marks pixels that showed foreground in the
    # source but reveal the far background after translating all layers.
    return source.astype(np.float32), depth, layers, background


def oracle_render(layers: list[dict], background: np.ndarray,
                  disparity: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    moved = []
    for layer in layers:
        dx = int(round(disparity * layer["depth"]))
        moved.append({"name": layer["name"], "depth": layer["depth"],
                      "alpha": shift_plane(layer["alpha"], dx, 0.0),
                      "rgb": shift_plane(layer["rgb"], dx, 0.0)})
    far_x = shift_plane(background, 0, 0.0)
    image = composite(far_x, moved)
    source_visible = np.full((HEIGHT, WIDTH), -1, dtype=np.int16)
    target_visible = np.full((HEIGHT, WIDTH), -1, dtype=np.int16)
    for layer_index, layer in enumerate(layers):
        source_visible[layer["alpha"] > 0.5] = layer_index
        target_visible[moved[layer_index]["alpha"] > 0.5] = layer_index
    # Layers are ordered back-to-front, so a larger source label becoming a
    # smaller target label means a previously hidden surface is now visible.
    disocclusion = source_visible > target_visible
    image = np.rint(np.clip(image, 0, 255)).astype(np.float32)
    return image, target_visible >= 0, disocclusion


def rgbd_forward_splat(source: np.ndarray, depth: np.ndarray,
                       disparity: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    yy, xx = np.mgrid[0:HEIGHT, 0:WIDTH]
    dx = np.rint(disparity * depth).astype(np.int32)
    tx = xx + dx
    valid = (tx >= 0) & (tx < WIDTH)
    flat_valid = np.flatnonzero(valid.ravel())
    target_indices = (yy * WIDTH + tx).ravel()[flat_valid]
    z = depth.ravel()[flat_valid]
    order = np.lexsort((-z, target_indices))
    ordered_targets = target_indices[order]
    first = np.r_[True, ordered_targets[1:] != ordered_targets[:-1]]
    selected_order = order[first]
    selected_source = flat_valid[selected_order]
    selected_target = target_indices[selected_order]
    output = np.zeros((HEIGHT * WIDTH, 3), dtype=np.float32)
    coverage = np.zeros(HEIGHT * WIDTH, dtype=bool)
    output[selected_target] = source.reshape(-1, 3)[selected_source]
    coverage[selected_target] = True
    foreground = np.zeros(HEIGHT * WIDTH, dtype=bool)
    foreground[selected_target] = depth.ravel()[selected_source] > 0.3
    return (output.reshape(HEIGHT, WIDTH, 3), coverage.reshape(HEIGHT, WIDTH),
            foreground.reshape(HEIGHT, WIDTH))


def largest_hole_component(hole: np.ndarray) -> int:
    # Connected-component size via iterative flood fill. This favors
    # determinism over speed for the small offline fixtures.
    visited = np.zeros(hole.shape, dtype=bool)
    height, width = hole.shape
    largest = 0
    for y, x in zip(*np.nonzero(hole & ~visited)):
        if visited[y, x]:
            continue
        visited[y, x] = True
        stack = [(int(y), int(x))]
        size = 0
        while stack:
            cy, cx = stack.pop()
            size += 1
            for ny, nx in ((cy-1, cx), (cy+1, cx), (cy, cx-1), (cy, cx+1)):
                if 0 <= ny < height and 0 <= nx < width and hole[ny, nx] and not visited[ny, nx]:
                    visited[ny, nx] = True
                    stack.append((ny, nx))
        largest = max(largest, size)
    return largest


def connected_component_count(mask: np.ndarray) -> int:
    visited = np.zeros(mask.shape, dtype=bool)
    height, width = mask.shape
    count = 0
    for y, x in zip(*np.nonzero(mask)):
        if visited[y, x]:
            continue
        count += 1
        visited[y, x] = True
        stack = [(int(y), int(x))]
        while stack:
            cy, cx = stack.pop()
            for ny, nx in ((cy-1, cx), (cy+1, cx), (cy, cx-1), (cy, cx+1)):
                if 0 <= ny < height and 0 <= nx < width and mask[ny, nx] and not visited[ny, nx]:
                    visited[ny, nx] = True
                    stack.append((ny, nx))
    return count


def dilate(mask: np.ndarray, radius: int) -> np.ndarray:
    if radius <= 0:
        return mask.copy()
    image = Image.fromarray(mask.astype(np.uint8) * 255, "L")
    return np.asarray(image.filter(ImageFilter.MaxFilter(2 * radius + 1))) > 0


def erode(mask: np.ndarray, radius: int) -> np.ndarray:
    return ~dilate(~mask, radius)


def summarize_error(error: np.ndarray, mask: np.ndarray) -> dict:
    values = error[mask]
    return {
        "pixels": int(mask.sum()),
        "rgb_mae": float(values.mean()) if values.size else None,
        "rgb_p95": float(np.percentile(values, 95)) if values.size else None,
        "rgb_max": float(values.max()) if values.size else None,
    }


def metrics(preview: np.ndarray, coverage: np.ndarray, oracle: np.ndarray,
            disocclusion: np.ndarray, oracle_foreground: np.ndarray,
            predicted_foreground: np.ndarray, scene_name: str) -> dict:
    hole = ~coverage
    error = np.abs(preview - oracle)
    true_positive_holes = hole & disocclusion
    foreground_boundary = oracle_foreground & ~erode(oracle_foreground, 1)
    boundary_1 = dilate(foreground_boundary, 1)
    boundary_4 = dilate(foreground_boundary, 4)
    boundary_3 = dilate(foreground_boundary, 3)
    disocclusion_boundary = disocclusion & ~erode(disocclusion, 1)
    disocclusion_band_3 = dilate(disocclusion_boundary, 3)
    predicted_boundary = predicted_foreground & ~erode(predicted_foreground, 1)
    target_boundary = foreground_boundary
    edge_match_target = target_boundary & dilate(predicted_boundary, 1)
    edge_match_prediction = predicted_boundary & dilate(target_boundary, 1)
    union_holes = hole | disocclusion
    foreground_true_positive = predicted_foreground & oracle_foreground
    foreground_false_positive = predicted_foreground & ~oracle_foreground
    foreground_false_negative = oracle_foreground & ~predicted_foreground
    distance_bands = {
        "within_1px": boundary_1,
        "2_to_4px": boundary_4 & ~boundary_1,
        "beyond_4px": ~boundary_4,
    }
    return {
        "oracle_visible_pixels": int(oracle_foreground.size),
        "coverage_pixels": int(coverage.sum()),
        "hole_pixels": int(hole.sum()),
        "hole_fraction": float(hole.mean()),
        "largest_hole_component_pixels": int(largest_hole_component(hole)),
        "oracle_disocclusion_pixels": int(disocclusion.sum()),
        "disocclusion_holes": int(true_positive_holes.sum()),
        "disocclusion_hole_recall": (
            float(true_positive_holes.sum() / disocclusion.sum()) if disocclusion.any() else None
        ),
        "disocclusion_hole_precision": (
            float(true_positive_holes.sum() / hole.sum()) if hole.any() else None
        ),
        "disocclusion_hole_iou": (
            float(true_positive_holes.sum() / union_holes.sum()) if union_holes.any() else None
        ),
        "hole_area_by_foreground_boundary_distance": {
            band: {"pixels": int((hole & mask).sum()),
                   "fraction_of_holes": float((hole & mask).sum() / max(1, hole.sum()))}
            for band, mask in distance_bands.items()
        },
        "rgb_error_all_visible": summarize_error(error, np.ones_like(coverage)),
        "rgb_error_covered": summarize_error(error, coverage),
        "rgb_error_foreground": summarize_error(error, oracle_foreground),
        "rgb_error_background": summarize_error(error, ~oracle_foreground),
        "rgb_error_disocclusion": summarize_error(error, disocclusion),
        "rgb_error_foreground_silhouette_boundary_3px": summarize_error(error, boundary_3),
        "rgb_error_disocclusion_boundary_3px": summarize_error(error, disocclusion_band_3),
        "rgb_error_boundary_3px_covered": summarize_error(error, boundary_3 & coverage),
        "foreground_pixels": int(oracle_foreground.sum()),
        "predicted_foreground_pixels": int(predicted_foreground.sum()),
        "foreground_intersection_over_union": float(foreground_true_positive.sum() /
            max(1, (predicted_foreground | oracle_foreground).sum())),
        "foreground_precision": float(foreground_true_positive.sum() /
            max(1, predicted_foreground.sum())),
        "foreground_recall": float(foreground_true_positive.sum() /
            max(1, oracle_foreground.sum())),
        "foreground_false_positive_pixels": int(foreground_false_positive.sum()),
        "foreground_false_negative_pixels": int(foreground_false_negative.sum()),
        "edge_match_within_1px_precision": float(edge_match_prediction.sum() /
            max(1, predicted_boundary.sum())),
        "edge_match_within_1px_recall": float(edge_match_target.sum() /
            max(1, target_boundary.sum())),
        "foreground_edge_symmetric_difference_pixels": int(
            np.logical_xor(predicted_foreground, oracle_foreground).sum()),
        "foreground_connected_components_oracle": connected_component_count(oracle_foreground),
        "foreground_connected_components_prediction": connected_component_count(predicted_foreground),
        "thin_structure_recall_within_1px": (
            float((oracle_foreground & dilate(predicted_foreground, 1)).sum() /
                  max(1, oracle_foreground.sum())) if scene_name == "thin_branches" else None
        ),
        "alpha_error": None,
        "alpha_error_not_applicable_reason":
            "All output pixels are composited over an opaque background; alpha is not rendered by this proxy.",
    }


def benchmark_scene(source: np.ndarray, depth: np.ndarray, layers: list[dict],
                    background: np.ndarray) -> dict:
    def render_sweep() -> None:
        for disparity in DISPARITIES:
            oracle_render(layers, background, disparity)
            rgbd_forward_splat(source, depth, disparity)

    render_sweep()  # warm-up
    samples = []
    for _ in range(5):
        started = time.perf_counter()
        render_sweep()
        samples.append(time.perf_counter() - started)
    return {
        "samples_seconds": samples,
        "median_seconds": float(np.median(samples)),
        "p95_seconds": float(np.percentile(samples, 95)),
        "scope": "oracle plus RGB-D forward splat over all configured shifts; excludes PNG I/O",
    }


def run(output_root: Path, run_id: str) -> Path:
    script_path = Path(__file__).resolve()
    run_dir = output_root / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    manifest = {
        "run_id": run_id,
        "seed": SEED,
        "resolution": [WIDTH, HEIGHT],
        "disparities_px": list(DISPARITIES),
        "scenes": list(SCENES),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "pillow": PIL.__version__,
        "script_sha256": sha256(script_path),
        "renderer": "nearest-depth forward splat of composited RGB-D; no fill",
        "oracle": "independent known source layers translated by depth",
        "peak_process_memory_bytes": None,
        "memory_measurement_note": "Not measured: no consistent portable peak-RSS API is available in the standard runtime on this Windows setup.",
        "render_benchmarks": {},
        "metrics": [],
    }
    started = time.perf_counter()
    for scene_name in SCENES:
        scene_dir = run_dir / scene_name
        scene_dir.mkdir()
        source, depth, layers, background = make_scene(scene_name)
        manifest["render_benchmarks"][scene_name] = benchmark_scene(
            source, depth, layers, background)
        save_rgb(scene_dir / "source.png", source)
        save_l(scene_dir / "depth.png", depth)
        save_rgb(scene_dir / "background.png", background)
        source_alpha = np.zeros((HEIGHT, WIDTH), dtype=np.float32)
        for layer in layers:
            source_alpha = 1.0 - (1.0 - source_alpha) * (1.0 - layer["alpha"])
            save_l(scene_dir / f"alpha_{layer['name']}.png", layer["alpha"])
            save_rgb(scene_dir / f"layer_{layer['name']}.png", layer["rgb"])
        save_l(scene_dir / "source_foreground_alpha.png", source_alpha)
        scene_hash = hashlib.sha256(source.tobytes() + depth.tobytes()).hexdigest()
        for disparity in DISPARITIES:
            oracle, oracle_foreground, disocclusion = oracle_render(layers, background, disparity)
            prediction, coverage, predicted_foreground = rgbd_forward_splat(source, depth, disparity)
            fill_color = np.array([18.0, 22.0, 27.0], dtype=np.float32)
            preview = prediction.copy()
            preview[~coverage] = fill_color
            difference = np.abs(prediction - oracle)
            difference[~coverage] = 255.0
            suffix = f"dx_{disparity:+03d}"
            save_rgb(scene_dir / f"oracle_{suffix}.png", oracle)
            save_rgb(scene_dir / f"rgbd_no_fill_{suffix}.png", preview)
            save_l(scene_dir / f"holes_{suffix}.png", (~coverage).astype(np.float32))
            save_l(scene_dir / f"oracle_disocclusion_{suffix}.png", disocclusion.astype(np.float32))
            save_l(scene_dir / f"oracle_foreground_{suffix}.png", oracle_foreground.astype(np.float32))
            boundary = oracle_foreground & ~erode(oracle_foreground, 1)
            save_l(scene_dir / f"oracle_boundary_3px_{suffix}.png",
                   dilate(boundary, 3).astype(np.float32))
            disocc_boundary = disocclusion & ~erode(disocclusion, 1)
            save_l(scene_dir / f"oracle_disocclusion_boundary_3px_{suffix}.png",
                   dilate(disocc_boundary, 3).astype(np.float32))
            save_l(scene_dir / f"predicted_foreground_{suffix}.png",
                   predicted_foreground.astype(np.float32))
            save_rgb(scene_dir / f"absolute_error_{suffix}.png", difference)
            result = metrics(preview, coverage, oracle, disocclusion,
                             oracle_foreground, predicted_foreground, scene_name)
            result.update({"scene": scene_name, "scene_sha256": scene_hash,
                           "disparity_px": disparity})
            manifest["metrics"].append(result)
    manifest["elapsed_seconds"] = time.perf_counter() - started
    manifest_path = run_dir / "metrics.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                              encoding="utf-8")
    return run_dir


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path,
                        default=Path(__file__).resolve().parent / "captures")
    parser.add_argument("--run-id", default="rd0_no_fill_baseline")
    args = parser.parse_args()
    path = run(args.output, args.run_id)
    print(path)
    print(path / "metrics.json")


if __name__ == "__main__":
    main()
