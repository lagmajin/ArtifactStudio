"""Measure depth-feature retention under Artifact's local mesh interpolation proxy.

This mirrors the regular-grid source samples and TL-to-BR triangle split only.
It does not model a camera, renderer, UVs, or GPU rasterization.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import platform
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import measure_mesh_sample_retention as sample_audit


ROOT = Path(__file__).resolve().parents[2]
RUN_ID = "rd19e_mesh_interpolation_retention"
MAP_SIZES = sample_audit.MAP_SIZES
GRIDS = sample_audit.GRIDS
WIDTHS_PX = sample_audit.WIDTHS_PX
ANGLES_DEG = sample_audit.ANGLES_DEG
PHASES = sample_audit.PHASES
BACKGROUND_VALUE = sample_audit.BACKGROUND_VALUE
LINE_VALUE = sample_audit.LINE_VALUE
MIDPOINT_VALUE = (BACKGROUND_VALUE + LINE_VALUE) / 2.0
SOURCE_FILES = (
    ROOT / "ArtifactCore/include/Image/DepthMap.ixx",
    ROOT / "ArtifactCore/include/Geometry/DepthMeshGenerator.ixx",
    ROOT / "ArtifactCore/src/Mesh/Mesh.cpp",
)
VISUAL_CASES = (
    (1536, 1024, 64, 1, 0.0, 0.5),
    (1536, 1024, 64, 1, 45.0, 0.5),
    (1536, 1024, 64, 4, 45.0, 0.5),
    (1536, 1024, 512, 1, 0.0, 0.5),
    (1536, 1024, 512, 1, 45.0, 0.5),
    (1536, 1024, 512, 4, 45.0, 0.5),
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def grid_vertex_depth(source: np.ndarray, grid: int) -> tuple[np.ndarray, np.ndarray]:
    height, width = source.shape
    sample_x = np.minimum(width - 1, np.arange(grid, dtype=np.int64) * width // grid)
    sample_y = np.minimum(height - 1, np.arange(grid, dtype=np.int64) * height // grid)
    samples = source[np.ix_(sample_y, sample_x)]
    return samples.astype(np.float32) / 255.0, samples


def line_endpoints(width: int, height: int, angle_deg: float,
                   offset_px: float) -> tuple[float, float, float, float]:
    angle = math.radians(angle_deg)
    tangent_x, tangent_y = math.cos(angle), math.sin(angle)
    normal_x, normal_y = -tangent_y, tangent_x
    center_x = (width - 1) * 0.5 + normal_x * offset_px
    center_y = (height - 1) * 0.5 + normal_y * offset_px
    half_length = min(width, height) * 0.35
    return (
        center_x - tangent_x * half_length,
        center_y - tangent_y * half_length,
        center_x + tangent_x * half_length,
        center_y + tangent_y * half_length,
    )


def interpolate_mesh_local(vertex_depth: np.ndarray, width: int, height: int) -> np.ndarray:
    """Evaluate piecewise-affine z over normalized plane coordinates.

    Grid vertex positions span [0, 1]. Pixel index coordinates map linearly
    across that parameter domain. Cell quads split on TL-to-BR as in Mesh.cpp.
    """
    grid = vertex_depth.shape[0]
    x_grid = np.arange(width, dtype=np.float32) * (grid - 1) / max(1, width - 1)
    y_grid = np.arange(height, dtype=np.float32) * (grid - 1) / max(1, height - 1)
    ix = np.minimum(np.floor(x_grid).astype(np.int32), grid - 2)
    iy = np.minimum(np.floor(y_grid).astype(np.int32), grid - 2)
    u = x_grid - ix
    v = y_grid - iy
    output = np.empty((height, width), dtype=np.float32)

    columns = ix[None, :]
    horizontal = u[None, :]
    for y_start in range(0, height, 32):
        y_stop = min(height, y_start + 32)
        rows = iy[y_start:y_stop, None]
        vertical = v[y_start:y_stop, None]
        z00 = vertex_depth[rows, columns]
        z10 = vertex_depth[rows, columns + 1]
        z11 = vertex_depth[rows + 1, columns + 1]
        z01 = vertex_depth[rows + 1, columns]
        top_triangle = horizontal >= vertical
        output_block = output[y_start:y_stop]
        top_values = (
            z00 * (1.0 - horizontal)
            + z10 * (horizontal - vertical)
            + z11 * vertical
        )
        bottom_values = (
            z00 * (1.0 - vertical)
            + z11 * horizontal
            + z01 * (vertical - horizontal)
        )
        output_block[top_triangle] = top_values[top_triangle]
        output_block[~top_triangle] = bottom_values[~top_triangle]
    return output


def calculate_metrics(source: np.ndarray, reconstructed: np.ndarray,
                      vertex_samples: np.ndarray) -> dict:
    background = BACKGROUND_VALUE / 255.0
    line = LINE_VALUE / 255.0
    midpoint = MIDPOINT_VALUE / 255.0
    line_mask = source == LINE_VALUE
    predicted_line = reconstructed >= midpoint
    positive = int(np.count_nonzero(line_mask & predicted_line))
    false_positive = int(np.count_nonzero(~line_mask & predicted_line))
    false_negative = int(np.count_nonzero(line_mask & ~predicted_line))
    union = positive + false_positive + false_negative
    denominator = line - background
    line_values = reconstructed[line_mask]
    if line_values.size:
        contrast = (line_values - background) / denominator
        contrast_mean = float(np.mean(contrast))
        contrast_peak = float(np.max(contrast))
        line_mae = float(np.mean(np.abs(line_values - line)))
    else:
        contrast_mean = contrast_peak = line_mae = 0.0
    outside_count = int(np.count_nonzero(~line_mask))
    sample_values = vertex_samples
    return {
        "normalized_depth_mae": float(np.mean(np.abs(reconstructed - source.astype(np.float32) / 255.0))),
        "line_depth_mae": line_mae,
        "line_contrast_retention_mean": contrast_mean,
        "line_contrast_retention_peak": contrast_peak,
        "midpoint_precision": positive / (positive + false_positive) if positive + false_positive else 0.0,
        "midpoint_recall": positive / (positive + false_negative) if positive + false_negative else 0.0,
        "midpoint_iou": positive / union if union else 1.0,
        "outside_line_false_positive_fraction": false_positive / outside_count if outside_count else 0.0,
        "source_line_pixels": int(np.count_nonzero(line_mask)),
        "predicted_midpoint_pixels": int(np.count_nonzero(predicted_line)),
        "vertex_sample_hit_count": int(np.count_nonzero(sample_values == LINE_VALUE)),
        "vertex_sample_count": int(sample_values.size),
        "vertex_sample_hit_fraction": float(np.mean(sample_values == LINE_VALUE)),
    }


def summarize(rows: list[dict]) -> list[dict]:
    keys = ("map_width", "map_height", "grid", "line_width_px", "angle_deg")
    groups: dict[tuple, list[dict]] = {}
    for row in rows:
        groups.setdefault(tuple(row[key] for key in keys), []).append(row)
    metric_names = (
        "normalized_depth_mae", "line_depth_mae", "line_contrast_retention_mean",
        "line_contrast_retention_peak", "midpoint_precision", "midpoint_recall",
        "midpoint_iou", "outside_line_false_positive_fraction",
        "vertex_sample_hit_fraction",
    )
    summaries = []
    for key, group in sorted(groups.items()):
        summary = dict(zip(keys, key))
        summary["phase_count"] = len(group)
        for metric in metric_names:
            values = [float(row[metric]) for row in group]
            summary[f"{metric}_mean"] = float(np.mean(values))
            summary[f"{metric}_min"] = float(np.min(values))
            summary[f"{metric}_max"] = float(np.max(values))
        summaries.append(summary)
    return summaries


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def make_overlay(output: Path, source: np.ndarray, reconstructed: np.ndarray,
                 endpoints: tuple[float, float, float, float], grid: int,
                 case: tuple) -> str:
    width, height = source.shape[1], source.shape[0]
    x0, y0, x1, y1 = endpoints
    x_center, y_center = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    roi_w, roi_h = min(width, 900), min(height, 500)
    left = max(0, min(width - roi_w, int(round(x_center - roi_w * 0.5))))
    top = max(0, min(height - roi_h, int(round(y_center - roi_h * 0.5))))
    region = np.s_[top:top + roi_h, left:left + roi_w]
    truth = source[region]
    predicted = np.rint(np.clip(reconstructed[region], 0.0, 1.0) * 255).astype(np.uint8)
    difference = np.abs(predicted.astype(np.int16) - truth.astype(np.int16))
    error_view = np.clip(difference * 4, 0, 255).astype(np.uint8)
    tile_w, tile_h, header, gutter = roi_w, roi_h, 28, 8
    canvas = Image.new("RGB", (tile_w * 3 + gutter * 2, tile_h + header), "#24272b")
    draw = ImageDraw.Draw(canvas)
    labels = ("source depth", "mesh-local linear z", "absolute error ×4")
    tiles = (truth, predicted, error_view)
    for index, (label, tile) in enumerate(zip(labels, tiles)):
        x = index * (tile_w + gutter)
        draw.text((x + 4, 7), f"{label} | grid={grid} case={case[2:]}", fill="#f2f2f2")
        canvas.paste(Image.fromarray(tile, "L").convert("RGB"), (x, header))
    path = output / f"mesh-local-{case[0]}x{case[1]}-grid{grid}-w{case[3]}-a{str(case[4]).replace('.', 'p')}-p{str(case[5]).replace('.', 'p')}.png"
    canvas.save(path)
    return sha256(path)


def run(output_root: Path, run_id: str) -> Path:
    output = output_root / run_id
    if output.exists():
        raise FileExistsError(f"refusing to overwrite capture directory: {output}")
    output.mkdir(parents=True)
    overlay_dir = output / "overlays"
    overlay_dir.mkdir()
    metrics_rows = []
    overlay_hashes = {}
    for width, height in MAP_SIZES:
        for grid in GRIDS:
            x_step, y_step = width / grid, height / grid
            for line_width in WIDTHS_PX:
                for angle in ANGLES_DEG:
                    radians = math.radians(angle)
                    projected_cell = math.hypot(x_step * math.sin(radians),
                                                y_step * math.cos(radians))
                    for phase in PHASES:
                        offset = phase * projected_cell
                        endpoints = line_endpoints(width, height, angle, offset)
                        source = sample_audit.make_line_map(width, height, line_width, endpoints)
                        vertices, vertex_samples = grid_vertex_depth(source, grid)
                        reconstructed = interpolate_mesh_local(vertices, width, height)
                        metrics = calculate_metrics(source, reconstructed, vertex_samples)
                        row = {
                            "map_width": width, "map_height": height, "grid": grid,
                            "line_width_px": line_width, "angle_deg": angle,
                            "phase": phase, "phase_offset_px": offset,
                            **metrics,
                        }
                        metrics_rows.append(row)
                        case = (width, height, grid, line_width, angle, phase)
                        if case in VISUAL_CASES:
                            prefix = f"{width}x{height}-g{grid}-w{line_width}-a{str(angle).replace('.', 'p')}-p{str(phase).replace('.', 'p')}"
                            source_path = output / f"{prefix}-source.png"
                            Image.fromarray(source, "L").save(source_path)
                            reconstructed_u8 = np.rint(np.clip(reconstructed, 0, 1) * 255).astype(np.uint8)
                            reconstructed_path = output / f"{prefix}-interpolated.png"
                            Image.fromarray(reconstructed_u8, "L").save(reconstructed_path)
                            overlay_hashes[prefix] = {
                                "source_sha256": sha256(source_path),
                                "interpolated_sha256": sha256(reconstructed_path),
                                "overlay_sha256": make_overlay(
                                    overlay_dir, source, reconstructed, endpoints, grid, case),
                            }

    summary_rows = summarize(metrics_rows)
    conditions_path = output / "conditions.csv"
    summary_path = output / "phase_summary.csv"
    write_csv(conditions_path, metrics_rows)
    write_csv(summary_path, summary_rows)
    manifest = {
        "run_id": run_id,
        "condition_count": len(metrics_rows),
        "summary_count": len(summary_rows),
        "conditions_csv_sha256": sha256(conditions_path),
        "phase_summary_csv_sha256": sha256(summary_path),
        "map_sizes": [list(size) for size in MAP_SIZES],
        "grids": list(GRIDS),
        "line_widths_px": list(WIDTHS_PX),
        "angles_deg": list(ANGLES_DEG),
        "phases": list(PHASES),
        "background_value": BACKGROUND_VALUE,
        "line_value": LINE_VALUE,
        "midpoint_threshold": MIDPOINT_VALUE,
        "interpolation": "affine triangle interpolation on normalized local plane; TL-to-BR diagonal",
        "python": platform.python_version(),
        "numpy": np.__version__,
        "pillow": __import__("PIL").__version__,
        "diagnostic_script_sha256": sha256(Path(__file__).resolve()),
        "sample_audit_script_sha256": sha256(Path(sample_audit.__file__).resolve()),
        "source_sha256": {path.relative_to(ROOT).as_posix(): sha256(path)
                          for path in SOURCE_FILES},
        "overlays_sha256": overlay_hashes,
        "limitations": [
            "Synthetic hard line maps only; no natural-image prevalence or model estimate.",
            "Exact source sample and triangle topology are mirrored, but plane-to-pixel mapping is a normalized local-coordinate proxy.",
            "No GPU rasterization, perspective, camera transform, UV, visibility, color, or final renderer pixels.",
            "Metrics are descriptive and do not imply a grid recommendation or acceptance threshold.",
        ],
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent / "captures")
    parser.add_argument("--run-id", default=RUN_ID)
    args = parser.parse_args()
    print(run(args.output.resolve(), args.run_id))


if __name__ == "__main__":
    main()
