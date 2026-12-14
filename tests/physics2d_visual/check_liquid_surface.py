#!/usr/bin/env python3
"""Capture a deterministic 2D dam-break pool and recognize its motion."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess


# Mirrors LiquidSurfaceImageTest.cpp: container-normalized solver
# coordinates map onto this rectangle inside a 512x384 frame.
IMAGE_WIDTH = 512
IMAGE_HEIGHT = 384
RECT_X = 36
RECT_Y = 36
RECT_W = 440
RECT_H = 312


def read_ppm(path: Path) -> tuple[int, int, bytes]:
    data = path.read_bytes()
    tokens: list[bytes] = []
    cursor = 0
    while len(tokens) < 4:
        while cursor < len(data) and data[cursor] in b" \t\r\n":
            cursor += 1
        if cursor < len(data) and data[cursor] == ord("#"):
            while cursor < len(data) and data[cursor] not in b"\r\n":
                cursor += 1
            continue
        start = cursor
        while cursor < len(data) and data[cursor] in b" \t\r\n":
            cursor += 1
        if start == cursor:
            raise ValueError(f"Incomplete PPM header in {path}")
        tokens.append(data[start:cursor])

    if tokens[0] != b"P6" or int(tokens[3]) != 255:
        raise ValueError(f"Unsupported PPM format in {path}")
    if cursor >= len(data) or data[cursor] not in b" \t\r\n":
        raise ValueError(f"Missing PPM header separator in {path}")
    separator = data[cursor]
    cursor += 1
    if separator == ord("\r") and cursor < len(data) and data[cursor] == ord("\n"):
        cursor += 1

    width, height = int(tokens[1]), int(tokens[2])
    pixels = data[cursor:]
    if width <= 0 or height <= 0 or len(pixels) != width * height * 3:
        raise ValueError(f"Invalid PPM pixel payload in {path}")
    return width, height, pixels


def water_mask(pixels: bytes) -> bytes:
    # Surface colors are blue-dominant; the dark background and the gray
    # container wall are not, so they stay out of the water region.
    mask = bytearray(len(pixels) // 3)
    for pixel_index, offset in enumerate(range(0, len(pixels), 3)):
        red, green, blue = pixels[offset : offset + 3]
        mask[pixel_index] = int(blue > red + 25 and blue >= 90)
    return bytes(mask)


def image_metrics(mask: bytes, width: int) -> dict[str, float | int]:
    xs: list[int] = []
    ys: list[int] = []
    for pixel_index, water in enumerate(mask):
        if water:
            xs.append(pixel_index % width)
            ys.append(pixel_index // width)
    if not ys:
        return {"water_pixels": 0, "centroid_x": 0.0, "centroid_y": 0.0,
                "min_x": -1, "max_x": -1, "min_y": -1, "max_y": -1}
    return {
        "water_pixels": len(ys),
        "centroid_x": sum(xs) / len(xs),
        "centroid_y": sum(ys) / len(ys),
        "min_x": min(xs),
        "max_x": max(xs),
        "min_y": min(ys),
        "max_y": max(ys),
    }


def bottom_band_pixels(mask: bytes, width: int, height: int) -> int:
    band_top = RECT_Y + RECT_H - 18
    return sum(1 for index, water in enumerate(mask)
               if water and index // width >= band_top)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test-exe", required=True, type=Path)
    parser.add_argument(
        "--output-dir", type=Path,
        help="Parent directory for a timestamped run containing PNG/PPM captures and a JSON report",
    )
    args = parser.parse_args()

    executable = args.test_exe.resolve()
    if not executable.is_file():
        parser.error(f"test executable does not exist: {executable}")

    repo_root = Path(__file__).resolve().parents[2]
    output_root = args.output_dir.resolve() if args.output_dir else repo_root / "output" / "physics2d-visual"
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    output_dir = output_root / f"run-{timestamp}"
    output_dir.mkdir(parents=True, exist_ok=False)

    environment = os.environ.copy()
    environment["QT_QPA_PLATFORM"] = "offscreen"
    environment["ARTIFACT_LIQUID_PREVIEW_DIR"] = str(output_dir)
    run = subprocess.run(
        [str(executable),
         "--gtest_filter=LiquidSurfaceImageTest.DamBreakBlockSettlesIntoFullWidthPool"],
        cwd=repo_root,
        env=environment,
        check=False,
    )
    if run.returncode:
        return run.returncode

    frame_names = {
        "initial": "liquid_frame00_initial.ppm",
        "collapsing": "liquid_frame01_collapsing.ppm",
        "spreading": "liquid_frame02_spreading.ppm",
        "settled": "liquid_frame03_settled.ppm",
    }
    masks: dict[str, bytes] = {}
    metrics: dict[str, dict[str, float | int]] = {}
    for name, filename in frame_names.items():
        path = output_dir / filename
        if not path.is_file():
            raise RuntimeError(f"The test exited without writing {path}")
        width, height, pixels = read_ppm(path)
        if (width, height) != (IMAGE_WIDTH, IMAGE_HEIGHT):
            raise ValueError(f"Unexpected capture dimensions {width}x{height} in {path}")
        masks[name] = water_mask(pixels)
        metrics[name] = {
            **image_metrics(masks[name], width),
            "bottom_band_pixels": bottom_band_pixels(masks[name], width, height),
        }

    initial = metrics["initial"]
    settled = metrics["settled"]
    rect_right = RECT_X + RECT_W
    rect_bottom = RECT_Y + RECT_H
    checks = {
        "each saved frame contains visible water": all(
            int(frame["water_pixels"]) > 2500 for frame in metrics.values()
        ),
        "pool centroid moves right from the suspended block": (
            float(settled["centroid_x"]) > float(initial["centroid_x"]) + 25.0
        ),
        "pool centroid settles below the suspended block": (
            float(settled["centroid_y"]) > float(initial["centroid_y"]) + 15.0
        ),
        "settled pool reaches the container bottom": (
            int(settled["max_y"]) >= rect_bottom - 8
        ),
        "settled pool spans both container walls": (
            int(settled["min_x"]) <= RECT_X + 24
            and int(settled["max_x"]) >= rect_right - 24
        ),
        "settled pool occupies the bottom band": (
            int(settled["bottom_band_pixels"]) > 3000
            and int(initial["bottom_band_pixels"]) < 1500
        ),
        "motion changes the recognized water silhouette": sum(
            first != last for first, last in zip(masks["initial"], masks["settled"])
        ) > 2000,
    }

    report = {
        "test": "LiquidSurfaceImageTest.DamBreakBlockSettlesIntoFullWidthPool",
        "dimensions": {"width": IMAGE_WIDTH, "height": IMAGE_HEIGHT},
        "containerRect": {"x": RECT_X, "y": RECT_Y, "width": RECT_W, "height": RECT_H},
        "frames": {
            name: {"path": frame_names[name], **frame_metrics}
            for name, frame_metrics in metrics.items()
        },
        "checks": checks,
        "passed": all(checks.values()),
    }
    report_path = output_dir / "liquid-surface-vision.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    for name, passed in checks.items():
        print(f"{'PASS' if passed else 'FAIL'}: {name}")
    for name, frame_metrics in metrics.items():
        print(f"{name}: centroid=({frame_metrics['centroid_x']:.2f},"
              f"{frame_metrics['centroid_y']:.2f})"
              f" water={frame_metrics['water_pixels']}"
              f" bottom_band={frame_metrics['bottom_band_pixels']}")
    print(f"Capture directory: {output_dir}")
    print(f"Vision report: {report_path}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
