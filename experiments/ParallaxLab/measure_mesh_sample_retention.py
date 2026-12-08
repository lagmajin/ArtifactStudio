#!/usr/bin/env python3
"""Measure line-feature hits at Artifact's current regular-grid depth samples.

This reproduces only the integer source lookup in DepthMeshGenerator. It does
not model mesh interpolation, rasterization, projection, or rendered pixels.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import platform
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[2]
GENERATOR_SOURCE = ROOT / "ArtifactCore/include/Geometry/DepthMeshGenerator.ixx"
RUN_ID = "rd17_mesh_sample_retention"
MAP_SIZES = ((384, 256), (1536, 1024))
GRIDS = (64, 128, 256, 512)
WIDTHS_PX = (1, 2, 4, 8, 16)
ANGLES_DEG = (0, 22.5, 45, 67.5, 90)
PHASES = tuple(index / 8 for index in range(8))
BACKGROUND_VALUE = 64
LINE_VALUE = 192
VISUAL_CASES = (
    (1536, 1024, 64, 1, 0.0, 0.5),
    (1536, 1024, 64, 1, 45.0, 0.5),
    (1536, 1024, 64, 4, 0.0, 0.5),
    (1536, 1024, 64, 4, 45.0, 0.5),
    (1536, 1024, 64, 8, 0.0, 0.5),
    (1536, 1024, 64, 8, 45.0, 0.5),
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sample_coordinates(width: int, height: int, columns: int, rows: int) -> tuple[np.ndarray, np.ndarray]:
    """Mirror DepthMeshGenerator::generate's integer source lookup exactly."""
    x_indices = np.minimum(width - 1, np.arange(columns, dtype=np.int64) * width // columns)
    y_indices = np.minimum(height - 1, np.arange(rows, dtype=np.int64) * height // rows)
    sample_x, sample_y = np.meshgrid(x_indices, y_indices)
    return sample_x.reshape(-1), sample_y.reshape(-1)


def line_distances(
    sample_x: np.ndarray,
    sample_y: np.ndarray,
    width: int,
    height: int,
    angle_deg: float,
    offset_px: float,
) -> tuple[np.ndarray, tuple[float, float, float, float]]:
    angle = math.radians(angle_deg)
    tangent_x, tangent_y = math.cos(angle), math.sin(angle)
    normal_x, normal_y = -tangent_y, tangent_x
    center_x = (width - 1) * 0.5 + normal_x * offset_px
    center_y = (height - 1) * 0.5 + normal_y * offset_px
    half_length = min(width, height) * 0.35
    x0, y0 = center_x - tangent_x * half_length, center_y - tangent_y * half_length
    x1, y1 = center_x + tangent_x * half_length, center_y + tangent_y * half_length
    vx, vy = x1 - x0, y1 - y0
    projection = np.clip(((sample_x - x0) * vx + (sample_y - y0) * vy) / (vx * vx + vy * vy), 0.0, 1.0)
    nearest_x = x0 + projection * vx
    nearest_y = y0 + projection * vy
    distances = np.hypot(sample_x - nearest_x, sample_y - nearest_y)
    return distances, (x0, y0, x1, y1)


def make_line_map(width: int, height: int, line_width: int, endpoints: tuple[float, float, float, float]) -> np.ndarray:
    x0, y0, x1, y1 = endpoints
    y_coordinates, x_coordinates = np.ogrid[:height, :width]
    vx, vy = x1 - x0, y1 - y0
    projection = np.clip(((x_coordinates - x0) * vx + (y_coordinates - y0) * vy) / (vx * vx + vy * vy), 0.0, 1.0)
    distance = np.hypot(x_coordinates - (x0 + projection * vx), y_coordinates - (y0 + projection * vy))
    image = np.full((height, width), BACKGROUND_VALUE, dtype=np.uint8)
    image[distance <= line_width * 0.5] = LINE_VALUE
    return image


def case_name(width: int, height: int, grid: int, line_width: int, angle: float, phase: float) -> str:
    angle_tag = str(angle).replace(".", "p")
    phase_tag = str(phase).replace(".", "p")
    return f"map_{width}x{height}_grid_{grid}_line_{line_width}px_angle_{angle_tag}_phase_{phase_tag}"


def make_visual(output: Path, width: int, height: int, grid: int, line_width: int, angle: float, phase: float) -> None:
    sample_x, sample_y = sample_coordinates(width, height, grid, grid)
    x_step, y_step = width / grid, height / grid
    radians = math.radians(angle)
    projected_cell = math.hypot(x_step * math.sin(radians), y_step * math.cos(radians))
    distances, endpoints = line_distances(sample_x, sample_y, width, height, angle, phase * projected_cell)
    depth = make_line_map(width, height, line_width, endpoints)
    in_line = distances <= line_width * 0.5
    rgb = np.repeat(depth[:, :, None], 3, axis=2)
    base = Image.fromarray(rgb, "RGB")
    draw = ImageDraw.Draw(base)
    for x, y, hit in zip(sample_x.tolist(), sample_y.tolist(), in_line.tolist()):
        color = (255, 48, 48) if hit else (48, 220, 96)
        radius = 2
        draw.rectangle((x - radius, y - radius, x + radius, y + radius), fill=color)
    canvas = Image.new("RGB", (width, height + 26), (26, 28, 32))
    canvas.paste(base, (0, 26))
    ImageDraw.Draw(canvas).text(
        (8, 7),
        f"{width}x{height} grid={grid} line={line_width}px angle={angle} phase={phase} hits={int(in_line.sum())}/{grid*grid}",
        fill=(238, 238, 238),
    )
    prefix = case_name(width, height, grid, line_width, angle, phase)
    Image.fromarray(depth, "L").save(output / f"{prefix}-depth.png")
    canvas.save(output / f"{prefix}-samples.png")


def run(output_root: Path) -> Path:
    output = output_root / RUN_ID
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite existing capture: {output}")
    output.mkdir(parents=True)

    rows: list[dict[str, object]] = []
    for width, height in MAP_SIZES:
        for grid in GRIDS:
            sample_x, sample_y = sample_coordinates(width, height, grid, grid)
            x_step, y_step = width / grid, height / grid
            for angle in ANGLES_DEG:
                radians = math.radians(angle)
                projected_cell = math.hypot(x_step * math.sin(radians), y_step * math.cos(radians))
                for phase in PHASES:
                    offset = phase * projected_cell
                    distances, _ = line_distances(sample_x, sample_y, width, height, angle, offset)
                    for line_width in WIDTHS_PX:
                        hits = distances <= line_width * 0.5
                        rows.append({
                            "map_width": width,
                            "map_height": height,
                            "columns": grid,
                            "rows": grid,
                            "line_width_px": line_width,
                            "angle_deg": angle,
                            "phase": phase,
                            "normal_offset_px": offset,
                            "vertex_count": grid * grid,
                            "hit_vertex_count": int(hits.sum()),
                            "hit_vertex_fraction": float(hits.mean()),
                            "feature_detected": bool(hits.any()),
                            "minimum_vertex_distance_px": float(distances.min()),
                            "sample_formula": "min(map_size-1, grid_index*map_size/grid_size)",
                        })

    csv_path = output / "conditions.csv"
    fieldnames = list(rows[0].keys())
    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    summaries: list[dict[str, object]] = []
    for width, height in MAP_SIZES:
        for grid in GRIDS:
            for line_width in WIDTHS_PX:
                for angle in ANGLES_DEG:
                    selected = [row for row in rows if row["map_width"] == width and row["map_height"] == height and row["columns"] == grid and row["line_width_px"] == line_width and row["angle_deg"] == angle]
                    detected = [bool(row["feature_detected"]) for row in selected]
                    hit_counts = [int(row["hit_vertex_count"]) for row in selected]
                    summaries.append({
                        "map_width": width,
                        "map_height": height,
                        "columns": grid,
                        "rows": grid,
                        "line_width_px": line_width,
                        "angle_deg": angle,
                        "phase_count": len(selected),
                        "phase_detection_fraction": sum(detected) / len(detected),
                        "minimum_hits_across_phases": min(hit_counts),
                        "maximum_hits_across_phases": max(hit_counts),
                    })

    summary_path = output / "summary.csv"
    with summary_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(summaries[0].keys()))
        writer.writeheader()
        writer.writerows(summaries)

    visual_dir = output / "visual_samples"
    visual_dir.mkdir()
    for case in VISUAL_CASES:
        make_visual(visual_dir, *case)

    manifest = {
        "run_id": RUN_ID,
        "purpose": "source-formula vertex feature hit diagnostic only",
        "not_a_render_quality_or_acceptance_test": True,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "pillow": Image.__version__ if hasattr(Image, "__version__") else __import__("PIL").__version__,
        "generator_source": str(GENERATOR_SOURCE.relative_to(ROOT)).replace("\\", "/"),
        "generator_source_sha256": sha256(GENERATOR_SOURCE),
        "diagnostic_script_sha256": sha256(Path(__file__).resolve()),
        "map_sizes": [list(item) for item in MAP_SIZES],
        "grids": list(GRIDS),
        "line_widths_px": list(WIDTHS_PX),
        "angles_deg": list(ANGLES_DEG),
        "phases": list(PHASES),
        "sample_values": {"background": BACKGROUND_VALUE, "line": LINE_VALUE},
        "condition_count": len(rows),
        "summary_count": len(summaries),
        "condition_csv_sha256": sha256(csv_path),
        "summary_csv_sha256": sha256(summary_path),
        "visual_sample_count": len(VISUAL_CASES),
        "limitations": [
            "Only the current integer source lookup is replicated.",
            "No triangle interpolation, rasterization, UV, camera, occlusion, color, alpha, or GPU behavior is simulated.",
            "Synthetic line patterns are not natural-image prevalence or model-estimation evidence.",
        ],
    }
    manifest_path = output / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"capture={output}")
    print(f"conditions={len(rows)} summaries={len(summaries)} visual_samples={len(VISUAL_CASES)}")
    return output


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent / "captures")
    arguments = parser.parse_args()
    run(arguments.output.resolve())
