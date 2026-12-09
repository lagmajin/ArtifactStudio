#!/usr/bin/env python3
"""Render a dependency-free orthographic debug capture from physics CSV data."""

from __future__ import annotations

import argparse
import csv
import struct
import zlib
from pathlib import Path


WIDTH = 960
HEIGHT = 540
BACKGROUND = (20, 24, 31)
GRID = (45, 53, 64)
FLOOR = (120, 134, 150)


class Raster:
    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height
        self.pixels = bytearray(BACKGROUND * (width * height))

    def point(self, x: int, y: int, color: tuple[int, int, int]) -> None:
        if 0 <= x < self.width and 0 <= y < self.height:
            offset = (y * self.width + x) * 3
            self.pixels[offset:offset + 3] = bytes(color)

    def line(self, x0: int, y0: int, x1: int, y1: int,
             color: tuple[int, int, int]) -> None:
        dx = abs(x1 - x0)
        sx = 1 if x0 < x1 else -1
        dy = -abs(y1 - y0)
        sy = 1 if y0 < y1 else -1
        error = dx + dy
        while True:
            self.point(x0, y0, color)
            if x0 == x1 and y0 == y1:
                break
            twice = 2 * error
            if twice >= dy:
                error += dy
                x0 += sx
            if twice <= dx:
                error += dx
                y0 += sy

    def disk(self, cx: int, cy: int, radius: int,
             color: tuple[int, int, int]) -> None:
        radius_sq = radius * radius
        for y in range(-radius, radius + 1):
            for x in range(-radius, radius + 1):
                if x * x + y * y <= radius_sq:
                    self.point(cx + x, cy + y, color)

    def square(self, cx: int, cy: int, half_extent: int,
               color: tuple[int, int, int]) -> None:
        for y in range(-half_extent, half_extent + 1):
            for x in range(-half_extent, half_extent + 1):
                self.point(cx + x, cy + y, color)

    def png(self, path: Path) -> None:
        raw = b"".join(b"\x00" + self.pixels[y * self.width * 3:(y + 1) * self.width * 3]
                       for y in range(self.height))

        def chunk(kind: bytes, data: bytes) -> bytes:
            return (struct.pack(">I", len(data)) + kind + data +
                    struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

        payload = (b"\x89PNG\r\n\x1a\n" +
                   chunk(b"IHDR", struct.pack(">IIBBBBB", self.width,
                                               self.height, 8, 2, 0, 0, 0)) +
                   chunk(b"IDAT", zlib.compress(raw, 9)) +
                   chunk(b"IEND", b""))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)


def body_color(index: int) -> tuple[int, int, int]:
    palette = ((247, 157, 71), (87, 188, 164), (116, 157, 237),
               (226, 110, 119), (204, 178, 90), (170, 130, 224))
    return palette[index % len(palette)]


def render_capture(source: Path, output: Path, scenario: str) -> None:
    with source.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    if not rows:
        raise ValueError(f"no physics samples in {source}")

    frames: dict[int, list[dict]] = {}
    for row in rows:
        step = int(row["step"])
        x, y, z = float(row["x"]), float(row["y"]), float(row["z"])
        row["project_x"] = x + 0.45 * z
        row["project_y"] = y - 0.30 * z
        frames.setdefault(step, []).append(row)

    projected = [row for frame in frames.values() for row in frame]
    xs = [row["project_x"] for row in projected]
    ys = [row["project_y"] for row in projected]
    xs.extend((-5.0, 5.0))
    ys.append(0.0)
    if scenario == "ccd":
        xs.extend((-3.3, 0.3))
        ys.extend((0.0, 2.2))
    elif scenario == "body_modes":
        xs.extend((-4.5, 4.5))
        ys.extend((0.0, 3.2))
    margin = 56
    scale = min((WIDTH - margin * 2) / max(max(xs) - min(xs), 1.0),
                (HEIGHT - margin * 2) / max(max(ys) - min(ys), 1.0))

    def screen(x: float, y: float) -> tuple[int, int]:
        px = round(margin + (x - min(xs)) * scale)
        py = round(HEIGHT - margin - (y - min(ys)) * scale)
        return px, py

    raster = Raster(WIDTH, HEIGHT)
    for world_x in range(-20, 21):
        start = screen(float(world_x), 0.0)
        end = screen(float(world_x), -0.30 * 16.0)
        raster.line(*start, *end, GRID)
    for depth in range(-16, 17, 2):
        start = screen(-20.0 + 0.45 * depth, -0.30 * depth)
        end = screen(20.0 + 0.45 * depth, -0.30 * depth)
        raster.line(*start, *end, GRID)
    floor_left = screen(-20.0, 0.0)
    floor_right = screen(20.0, 0.0)
    raster.line(*floor_left, *floor_right, FLOOR)
    if scenario == "ccd":
        wall_top = screen(0.0, 2.0)
        wall_bottom = screen(0.0, 0.0)
        raster.line(*wall_top, *wall_bottom, (235, 87, 88))
        raster.line(*screen(-0.05, 2.0), *screen(0.05, 2.0), (235, 87, 88))
        raster.line(*screen(-0.05, 0.0), *screen(0.05, 0.0), (235, 87, 88))
    elif scenario == "body_modes":
        raster.line(*screen(4.0, 0.0), *screen(4.0, 3.0), (235, 87, 88))

    by_body: dict[str, list[dict]] = {}
    for row in rows:
        by_body.setdefault(row["id"], []).append(row)
    for key, body_rows in by_body.items():
        body_rows.sort(key=lambda row: int(row["step"]))
        index = int(key)
        is_sensor = body_rows[-1].get("motion_type") == "sensor"
        color = (246, 208, 79) if is_sensor else body_color(index)
        points = [screen(row["project_x"], row["project_y"]) for row in body_rows]
        for previous, current in zip(points, points[1:]):
            raster.line(*previous, *current, tuple(channel // 2 for channel in color))
        final_row = body_rows[-1]
        cx, cy = screen(final_row["project_x"], final_row["project_y"])
        radius = max(4, round(float(final_row["radius"]) * scale * 0.72))
        highlight = tuple(min(255, c + 30) for c in color)
        angular_speed = float(final_row.get("wy", 0.0))
        if abs(angular_speed) > 0.05:
            marker_length = round(min(abs(angular_speed), 10.0) * 8.0)
            direction = 1 if angular_speed > 0.0 else -1
            marker_start = (cx, cy - radius - 6)
            marker_end = (cx + direction * marker_length, cy - radius - 6)
            raster.line(*marker_start, *marker_end, highlight)
        if final_row["shape"] == "box":
            raster.square(cx, cy, radius, color)
            raster.square(cx, cy, max(2, radius // 2), highlight)
        else:
            raster.disk(cx, cy, radius, color)
            raster.disk(cx, cy, max(2, radius // 2), highlight)

    raster.png(output)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--scenario", required=True)
    args = parser.parse_args()
    render_capture(args.input, args.output, args.scenario)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
