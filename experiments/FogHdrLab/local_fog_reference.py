"""Render a CPU reference for bounded fog, wind advection and single scattering."""

import argparse
import math
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from fog_height_image_fixture_rd import HEIGHT, WIDTH, pack_pfm, ray_for_pixel

CAMERA = (0.0, 4.0, 0.0)
LOW = (-18.0, -1.0, 12.0)
HIGH = (18.0, 4.0, 52.0)
FOG_COLOR = (0.46, 0.59, 0.72)


def interval(ray, distance):
    start, end = 0.0, distance
    for origin, direction, low, high in zip(CAMERA, ray, LOW, HIGH):
        if abs(direction) < 1e-12:
            if not low <= origin <= high:
                return 0.0, 0.0
            continue
        first, second = sorted(((low - origin) / direction, (high - origin) / direction))
        start, end = max(start, first), min(end, second)
    return start, end


def integrate(rgb, ray, distance, mode, time, steps, shutter_edge=0.0):
    start, end = interval(ray, distance)
    if end <= start:
        return rgb
    if mode == "local":
        transmittance = math.exp(-0.12 * (end - start))
        return tuple(c * transmittance + f * (1 - transmittance) for c, f in zip(rgb, FOG_COLOR))

    step = (end - start) / steps
    transmittance, scatter, light = 1.0, 0.0, 0.0
    for j in range(steps):
        s = start + (j + 0.5) * step
        x, y, z = (origin + direction * s for origin, direction in zip(CAMERA, ray))
        # Advect the density pattern through a fixed world-space volume.
        variation = 0.5 + 0.5 * math.sin(0.45 * (x - 5 * time) + 0.19 * z)
        density = 0.12 * (0.25 + 0.75 * variation)
        absorbed = -math.expm1(-density * step)
        contribution = transmittance * absorbed
        scatter += contribution
        if mode in ("beam", "shadow"):
            # An unshadowed collimated beam, angled down toward the valley.
            dx = (x + 15 - 0.04 * (z - 12)) / 2.0
            dy = y - 3 + 0.07 * (z - 12)
            if not (mode == "shadow" and z > 24 and dy > shutter_edge):
                light += contribution * max(0.0, 1.0 - dx * dx - dy * dy) ** 2
        transmittance *= 1 - absorbed
    return tuple(c * transmittance + f * scatter + tint * light
                 for c, f, tint in zip(rgb, FOG_COLOR, (3.0, 2.3, 1.5)))


def render(inputs, output, mode, time, steps, shutter_edge=0.0):
    color = (inputs / "source.rgba32f").read_bytes()
    depth = (inputs / "depth.r32f").read_bytes()
    if len(color) != WIDTH * HEIGHT * 16 or len(depth) != WIDTH * HEIGHT * 4:
        raise ValueError("Unexpected Fog HDR Lab fixture dimensions")
    pixels = []
    for i, (rgba, (distance,)) in enumerate(zip(struct.iter_unpack("<4f", color),
                                               struct.iter_unpack("<f", depth))):
        ray = ray_for_pixel(i % WIDTH, i // WIDTH)
        pixels.append(integrate(rgba[:3], ray, distance * 120, mode, time, steps, shutter_edge))
    pack_pfm(output, pixels)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--mode", choices=("local", "wind", "beam", "shadow"), required=True)
    parser.add_argument("--time", type=float, default=0.0)
    parser.add_argument("--steps", type=int, default=128)
    parser.add_argument("--shutter-edge", type=float, default=0.0)
    args = parser.parse_args()
    if args.steps < 1 or not math.isfinite(args.time) or not math.isfinite(args.shutter_edge):
        parser.error("Expected positive steps and finite time")
    render(args.inputs, args.output, args.mode, args.time, args.steps, args.shutter_edge)
