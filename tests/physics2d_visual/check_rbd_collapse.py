#!/usr/bin/env python3
"""Capture a deterministic 2D rigid-body fall and recognize its motion."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess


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
        while cursor < len(data) and data[cursor] not in b" \t\r\n":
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


def foreground_mask(pixels: bytes) -> bytes:
    background = (18, 20, 26)
    mask = bytearray(len(pixels) // 3)
    for pixel_index, offset in enumerate(range(0, len(pixels), 3)):
        red, green, blue = pixels[offset : offset + 3]
        mask[pixel_index] = int(
            max(abs(red - background[0]),
                abs(green - background[1]),
                abs(blue - background[2])) > 20
        )
    return bytes(mask)


def image_metrics(mask: bytes, width: int) -> dict[str, float | int]:
    ys: list[int] = []
    xs: list[int] = []
    for pixel_index, foreground in enumerate(mask):
        if foreground:
            xs.append(pixel_index % width)
            ys.append(pixel_index // width)
    if not ys:
        return {"foreground_pixels": 0, "centroid_x": 0.0,
                "centroid_y": 0.0, "min_y": -1, "max_y": -1}
    return {
        "foreground_pixels": len(ys),
        "centroid_x": sum(xs) / len(xs),
        "centroid_y": sum(ys) / len(ys),
        "min_y": min(ys),
        "max_y": max(ys),
    }


def color_metrics(
    pixels: bytes, width: int, color: tuple[int, int, int]
) -> dict[str, float | int]:
    xs: list[int] = []
    ys: list[int] = []
    for offset in range(0, len(pixels), 3):
        if (pixels[offset], pixels[offset + 1], pixels[offset + 2]) != color:
            continue
        pixel_index = offset // 3
        xs.append(pixel_index % width)
        ys.append(pixel_index // width)
    if not ys:
        return {"pixels": 0, "centroid_x": 0.0, "centroid_y": 0.0}
    return {
        "pixels": len(ys),
        "centroid_x": sum(xs) / len(xs),
        "centroid_y": sum(ys) / len(ys),
    }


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
    environment["ARTIFACT_FRACTURE_PREVIEW_DIR"] = str(output_dir)
    run = subprocess.run(
        [str(executable),
         "--gtest_filter=FractureRbdCollapseTest.VoronoiShardsPileOnFloor"],
        cwd=repo_root,
        env=environment,
        check=False,
    )
    if run.returncode:
        return run.returncode

    joint_run = subprocess.run(
        [str(executable),
         "--gtest_filter=Physics2DJointMotionTest.WheelHingeAndWeldProduceRecognizableMotion"],
        cwd=repo_root,
        env=environment,
        check=False,
    )
    if joint_run.returncode:
        return joint_run.returncode

    frame_names = {
        "burst": "rbd_frame00_burst.ppm",
        "falling": "rbd_frame01_falling.ppm",
        "impact": "rbd_frame02_impact.ppm",
        "piled": "rbd_frame03_piled.ppm",
    }
    masks: dict[str, bytes] = {}
    metrics: dict[str, dict[str, float | int]] = {}
    dimensions: tuple[int, int] | None = None
    for name, filename in frame_names.items():
        path = output_dir / filename
        if not path.is_file():
            raise RuntimeError(f"The test exited without writing {path}")
        width, height, pixels = read_ppm(path)
        if dimensions is None:
            dimensions = (width, height)
        elif dimensions != (width, height):
            raise ValueError(f"Capture dimensions changed in {path}")
        if dimensions != (256, 192):
            raise ValueError(f"Unexpected capture dimensions {dimensions} in {path}")
        masks[name] = foreground_mask(pixels)
        metrics[name] = image_metrics(masks[name], width)

    joint_frame_names = {
        "initial": "joint_frame00_initial.ppm",
        "spring": "joint_frame01_spring.ppm",
        "oscillation": "joint_frame02_oscillation.ppm",
        "motor": "joint_frame03_motor.ppm",
    }
    joint_colors = {
        "hinge": (235, 80, 120),
        "wheel": (60, 190, 240),
        "weld": (245, 180, 60),
    }
    joint_metrics: dict[str, dict[str, dict[str, float | int]]] = {}
    for frame_name, filename in joint_frame_names.items():
        path = output_dir / filename
        if not path.is_file():
            raise RuntimeError(f"The joint test exited without writing {path}")
        width, height, pixels = read_ppm(path)
        if dimensions != (width, height):
            raise ValueError(f"Unexpected joint capture dimensions in {path}")
        joint_metrics[frame_name] = {
            body: color_metrics(pixels, width, color)
            for body, color in joint_colors.items()
        }

    burst_y = float(metrics["burst"]["centroid_y"])
    falling_y = float(metrics["falling"]["centroid_y"])
    impact_y = float(metrics["impact"]["centroid_y"])
    piled_y = float(metrics["piled"]["centroid_y"])
    checks = {
        "each saved frame contains visible shards": all(
            int(frame["foreground_pixels"]) > 500 for frame in metrics.values()
        ),
        "falling frame moves below burst frame": falling_y > burst_y + 5.0,
        "impact frame advances below falling frame": impact_y > falling_y + 5.0,
        "settled pile remains below burst frame": piled_y > burst_y + 30.0,
        "settled pile reaches the floor region": int(metrics["piled"]["max_y"]) >= 172,
        "motion changes the recognized silhouette": sum(
            first != last for first, last in zip(masks["burst"], masks["piled"])
        ) > 1000,
        "all joint frames show hinge, wheel, and weld bodies": all(
            all(int(body["pixels"]) > 20 for body in frame.values())
            for frame in joint_metrics.values()
        ),
        "hinge motor moves its recognized body": (
            (float(joint_metrics["motor"]["hinge"]["centroid_x"])
             - float(joint_metrics["initial"]["hinge"]["centroid_x"])) ** 2
            + (float(joint_metrics["motor"]["hinge"]["centroid_y"])
               - float(joint_metrics["initial"]["hinge"]["centroid_y"])) ** 2
        ) ** 0.5 > 5.0,
        "wheel spring moves its recognized body": max(
            ((float(frame["wheel"]["centroid_x"])
              - float(joint_metrics["initial"]["wheel"]["centroid_x"])) ** 2
             + (float(frame["wheel"]["centroid_y"])
                - float(joint_metrics["initial"]["wheel"]["centroid_y"])) ** 2
            ) ** 0.5
            for name, frame in joint_metrics.items()
            if name != "initial"
        ) > 2.0,
        "welded body remains near its authored pose": max(
            ((float(frame["weld"]["centroid_x"])
              - float(joint_metrics["initial"]["weld"]["centroid_x"])) ** 2
             + (float(frame["weld"]["centroid_y"])
                - float(joint_metrics["initial"]["weld"]["centroid_y"])) ** 2
            ) ** 0.5
            for frame in joint_metrics.values()
        ) < 2.0,
    }

    report = {
        "test": "FractureRbdCollapseTest.VoronoiShardsPileOnFloor",
        "dimensions": {"width": dimensions[0], "height": dimensions[1]},
        "frames": {
            name: {"path": frame_names[name], **frame_metrics}
            for name, frame_metrics in metrics.items()
        },
        "jointFrames": joint_metrics,
        "checks": checks,
        "passed": all(checks.values()),
    }
    report_path = output_dir / "physics2d-motion-vision.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    for name, passed in checks.items():
        print(f"{'PASS' if passed else 'FAIL'}: {name}")
    for name, frame_metrics in metrics.items():
        print(f"{name}: centroid_y={frame_metrics['centroid_y']:.2f}, "
              f"foreground={frame_metrics['foreground_pixels']}")
    for name, frame_metrics in joint_metrics.items():
        print(f"joints/{name}: hinge=({frame_metrics['hinge']['centroid_x']:.2f},"
              f"{frame_metrics['hinge']['centroid_y']:.2f}) "
              f"wheel=({frame_metrics['wheel']['centroid_x']:.2f},"
              f"{frame_metrics['wheel']['centroid_y']:.2f}) "
              f"weld=({frame_metrics['weld']['centroid_x']:.2f},"
              f"{frame_metrics['weld']['centroid_y']:.2f})")
    print(f"Capture directory: {output_dir}")
    print(f"Vision report: {report_path}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
