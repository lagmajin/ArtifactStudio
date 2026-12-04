"""Measure foreground and color differences in same-camera Render Queue captures."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from math import dist
from pathlib import Path

from PIL import Image, ImageChops


def foreground(image):
    background = Image.new("RGB", image.size, image.getpixel((0, 0)))
    channels = ImageChops.difference(image, background).split()
    maximum = ImageChops.lighter(ImageChops.lighter(channels[0], channels[1]), channels[2])
    return maximum.point([0] * 13 + [255] * 243)


def center(mask):
    width = mask.width
    pixels = [index for index, value in enumerate(mask.tobytes()) if value]
    if not pixels:
        raise ValueError("Capture has no foreground")
    return [sum(index % width for index in pixels) / len(pixels),
            sum(index // width for index in pixels) / len(pixels)]


def compare(directory, frame):
    paths = [directory / f"{backend}-{frame:03}.png" for backend in ("cpu", "gpu")]
    cpu, gpu = (Image.open(path).convert("RGB") for path in paths)
    if cpu.size != gpu.size:
        raise ValueError(f"Frame {frame} has mismatched dimensions")
    cpu_mask, gpu_mask = foreground(cpu), foreground(gpu)
    overlap = ImageChops.darker(cpu_mask, gpu_mask).histogram()[255]
    union = ImageChops.lighter(cpu_mask, gpu_mask).histogram()[255]
    delta = ImageChops.difference(cpu, gpu)
    iou = overlap / union
    cpu_center, gpu_center = center(cpu_mask), center(gpu_mask)
    center_distance = dist(cpu_center, gpu_center)
    return {
        "frame": frame,
        "sha256": {path.name: sha256(path.read_bytes()).hexdigest() for path in paths},
        "foreground_iou": iou,
        "cpu_foreground_bounds": cpu_mask.getbbox(),
        "gpu_foreground_bounds": gpu_mask.getbbox(),
        "cpu_foreground_center": cpu_center,
        "gpu_foreground_center": gpu_center,
        "foreground_center_distance_px": center_distance,
        "geometry_passed": iou >= 0.90 and center_distance <= 2.0,
        "max_rgb_delta": max(high for _, high in delta.getextrema()),
    }


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("capture_directory", type=Path)
    directory = parser.parse_args().capture_directory
    frames = [compare(directory, frame) for frame in (0, 90)]
    report = json.dumps(frames, indent=2)
    (directory / "comparison.json").write_text(report + "\n", encoding="utf-8")
    print(report)
    raise SystemExit(0 if all(frame["geometry_passed"] for frame in frames) else 1)
