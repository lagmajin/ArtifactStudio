"""Generate deterministic, synthetic inputs for the Depth Displacement lab."""

from __future__ import annotations

import hashlib
import json
import math
import struct
import sys
import zlib
from pathlib import Path


ROOT = Path(__file__).resolve().parent
FIXTURES = ROOT / "fixtures"
WIDTH = 256
HEIGHT = 256


def channel(value: float) -> int:
    return max(0, min(255, int(round(value))))


def write_ppm(relative_path: str, pixels: bytearray) -> None:
    path = FIXTURES / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    header = f"P6\n{WIDTH} {HEIGHT}\n255\n".encode("ascii")
    path.write_bytes(header + pixels)


def write_pgm(relative_path: str, pixels: bytearray) -> None:
    path = FIXTURES / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    header = f"P5\n{WIDTH} {HEIGHT}\n255\n".encode("ascii")
    path.write_bytes(header + pixels)


def write_pgm16(relative_path: str, pixels: list[int]) -> None:
    path = FIXTURES / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    header = f"P5\n{WIDTH} {HEIGHT}\n65535\n".encode("ascii")
    payload = bytearray()
    for value in pixels:
        payload.extend(struct.pack(">H", value))
    path.write_bytes(header + payload)


def write_png_rgba(relative_path: str, pixels: bytearray) -> None:
    path = FIXTURES / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)

    def chunk(kind: bytes, data: bytes) -> bytes:
        payload = kind + data
        return (struct.pack(">I", len(data)) + payload +
                struct.pack(">I", zlib.crc32(payload) & 0xFFFFFFFF))

    scanlines = bytearray()
    stride = WIDTH * 4
    for y in range(HEIGHT):
        scanlines.append(0)  # PNG filter: None
        scanlines.extend(pixels[y * stride:(y + 1) * stride])
    ihdr = struct.pack(">IIBBBBB", WIDTH, HEIGHT, 8, 6, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
           chunk(b"IDAT", zlib.compress(scanlines, level=9)) +
           chunk(b"IEND", b""))
    path.write_bytes(png)


def write_pfm_rgb(relative_path: str, rows_top_down: list[list[tuple[float, float, float]]]) -> None:
    path = FIXTURES / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    header = f"PF\n{WIDTH} {HEIGHT}\n-1.0\n".encode("ascii")
    pixels = bytearray()
    for row in reversed(rows_top_down):
        for red, green, blue in row:
            pixels.extend(struct.pack("<fff", red, green, blue))
    path.write_bytes(header + pixels)


def build_assets() -> list[dict[str, object]]:
    assets: list[dict[str, object]] = []

    ramp_color = bytearray()
    ramp_depth = bytearray()
    for y in range(HEIGHT):
        for x in range(WIDTH):
            line = x % 16 == 0 or y % 16 == 0
            checker = ((x // 16) + (y // 16)) % 2
            ramp_color.extend((
                255 if line else channel(x * 255 / (WIDTH - 1)),
                255 if line else channel(y * 255 / (HEIGHT - 1)),
                255 if line else (32 if checker == 0 else 224),
            ))
            ramp_depth.append(channel(x * 255 / (WIDTH - 1)))
    write_ppm("color/ramp_grid.ppm", ramp_color)
    write_pgm("depth/ramp_grid.pgm", ramp_depth)

    steps_color = bytearray()
    steps_depth = bytearray()
    for y in range(HEIGHT):
        for x in range(WIDTH):
            band = min(2, (x * 3) // WIDTH)
            boundary = x in (WIDTH // 3, 2 * WIDTH // 3)
            colors = ((32, 180, 236), (244, 184, 42), (190, 48, 70))
            red, green, blue = (245, 245, 245) if boundary else colors[band]
            if ((x // 12) + (y // 12)) % 2 and not boundary:
                red, green, blue = channel(red * 0.72), channel(green * 0.72), channel(blue * 0.72)
            steps_color.extend((red, green, blue))
            steps_depth.append((32, 128, 224)[band])
    write_ppm("color/hard_steps.ppm", steps_color)
    write_pgm("depth/hard_steps.pgm", steps_depth)

    luminance_trap = bytearray()
    for y in range(HEIGHT):
        for x in range(WIDTH):
            red, green, blue = (218, 232, 246)
            # A dark foreground ridge against a bright background deliberately
            # makes luminance disagree with an intuitive near/far interpretation.
            phase = x % 160
            triangle = phase if phase <= 80 else 160 - phase
            ridge = 132 + (triangle - 40) // 3
            if y >= ridge:
                red, green, blue = (30, 62, 44)
            elif y >= ridge - 20 and (x // 18) % 2 == 0:
                red, green, blue = (72, 106, 82)
            sun_dx = x - 48
            sun_dy = y - 48
            if sun_dx * sun_dx + sun_dy * sun_dy < 19 * 19:
                red, green, blue = (255, 236, 112)
            luminance_trap.extend((red, green, blue))
    write_ppm("color/luminance_trap.ppm", luminance_trap)

    transparent_edge = bytearray()
    for y in range(HEIGHT):
        for x in range(WIDTH):
            diagonal_distance_hundredths = abs(y * 100 - (62 * x + 3000))
            coverage = max(0, min(250, 350 - diagonal_distance_hundredths))
            alpha = (coverage * 255 + 125) // 250
            if alpha:
                red, green, blue = (48, 216, 142)
            else:
                # Hidden RGB is intentionally vivid so alpha-edge handling is visible.
                red, green, blue = (244, 24, 220) if (x // 8 + y // 8) % 2 else (12, 220, 244)
            transparent_edge.extend((red, green, blue, alpha))
    write_png_rgba("color/transparent_edge.png", transparent_edge)

    hdr_rows: list[list[tuple[float, float, float]]] = []
    for y in range(HEIGHT):
        row: list[tuple[float, float, float]] = []
        for x in range(WIDTH):
            dx = x - WIDTH // 2
            dy = y - (HEIGHT * 48 // 100)
            radius_squared = dx * dx + dy * dy
            if radius_squared < 22 * 22:
                color = (8.0, 3.0, 0.5)
            elif radius_squared < 48 * 48:
                color = (1.4, 1.1, 0.8)
            else:
                gradient = 0.06 + 0.22 * y / (HEIGHT - 1)
                color = (gradient * 0.8, gradient, gradient * 1.2)
            row.append(color)
        hdr_rows.append(row)
    write_pfm_rgb("color/hdr_highlight.pfm", hdr_rows)

    external_depth = bytearray()
    for y in range(HEIGHT):
        for x in range(WIDTH):
            dx = x - WIDTH // 2
            dy = y - HEIGHT // 2
            radius = min(WIDTH // 2, math.isqrt(dx * dx + dy * dy))
            value = (WIDTH // 2 - radius) * 255 // (WIDTH // 2)
            if abs(x - WIDTH * 0.5) < 2 or abs(y - HEIGHT * 0.5) < 2:
                value = 255 - value
            external_depth.append(value)
    write_pgm("depth/external_depth.pgm", external_depth)

    high_precision_depth = []
    for y in range(HEIGHT):
        for x in range(WIDTH):
            high_precision_depth.append(y * WIDTH + x)
    write_pgm16("depth/external_depth_16.pgm", high_precision_depth)

    definitions = [
        ("ramp_grid", ["color/ramp_grid.ppm", "depth/ramp_grid.pgm"], "XY color grid with an independent horizontal depth ramp."),
        ("hard_steps", ["color/hard_steps.ppm", "depth/hard_steps.pgm"], "Three known depth plateaus with marked boundaries."),
        ("luminance_trap", ["color/luminance_trap.ppm"], "Bright sky and dark foreground ridge; luminance is not semantic depth."),
        ("transparent_edge", ["color/transparent_edge.png"], "Subpixel diagonal with partial alpha and vivid hidden RGB."),
        ("hdr_highlight", ["color/hdr_highlight.pfm"], "Linear float RGB image with values up to 8.0."),
        ("external_depth", ["color/ramp_grid.ppm", "depth/external_depth.pgm"], "Color image paired with a separate radial depth map and crosshair."),
        ("external_depth_16", ["color/ramp_grid.ppm", "depth/external_depth_16.pgm"], "16-bit grayscale depth ramp with sub-8-bit increments."),
    ]
    for fixture_id, paths, purpose in definitions:
        entries = []
        for relative_path in paths:
            path = FIXTURES / relative_path
            data = path.read_bytes()
            is_depth = relative_path.startswith("depth/")
            is_hdr = path.suffix.lower() == ".pfm"
            is_alpha = path.name == "transparent_edge.png"
            entries.append({
                "path": f"fixtures/{relative_path}",
                "sha256": hashlib.sha256(data).hexdigest(),
                "bytes": len(data),
                "role": "depth-data" if is_depth else "color-image",
                "transfer": "normalized data" if is_depth else ("linear" if is_hdr else "sRGB"),
                "bits_per_channel": 16 if relative_path.endswith("_16.pgm") else (8 if is_depth or not is_hdr else 32),
                "alpha_mode": "straight" if is_alpha else "opaque",
            })
        assets.append({
            "id": fixture_id,
            "width_px": WIDTH,
            "height_px": HEIGHT,
            "seed": 0,
            "purpose": purpose,
            "source": "Deterministic synthetic pixels generated by this repository script.",
            "license": "CC0-1.0; original synthetic fixture authored for this lab.",
            "assets": entries,
        })
    return assets


def main() -> None:
    assets = build_assets()
    script_hash = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    manifest = {
        "schema_version": 1,
        "lab": "Depth Displacement",
        "generator": {
            "path": "generate_fixtures.py",
            "sha256": script_hash,
            "runtime": f"Python {sys.version.split()[0]}, standard library only",
            "command": "python generate_fixtures.py",
        },
        "defaults": {
            "dimensions_px": [WIDTH, HEIGHT],
            "seed": 0,
            "ppm_transfer": "sRGB display-referred bytes",
            "pfm_transfer": "linear floating point RGB",
            "depth_range": "8-bit grayscale [0, 255]",
            "depth_range_16bit": "16-bit grayscale [0, 65535]",
        },
        "fixtures": assets,
    }
    manifest_path = ROOT / "fixture_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"Generated {sum(len(item['assets']) for item in assets)} assets across {len(assets)} fixtures.")
    print(f"Manifest: {manifest_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
