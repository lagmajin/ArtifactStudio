"""Validate and display the scene-light fog captures."""

import argparse
import json
import math
from pathlib import Path
import struct

from PIL import Image, ImageDraw

WIDTH, HEIGHT = 256, 144


def read_capture(path):
    pixels = list(struct.iter_unpack("<4f", path.read_bytes()))
    if len(pixels) != WIDTH * HEIGHT or any(
            not all(map(math.isfinite, pixel)) for pixel in pixels):
        raise ValueError(f"Unexpected or non-finite data: {path}")
    return pixels


def review(directory, preview):
    ambient, shadowed, clear, outside = [
        read_capture(directory / f"scene-light-{name}.rgba32f")
        for name in ("off", "shadowed", "clear", "outside")
    ]
    tolerance = 1e-6
    lit_count = shadow_count = ordering_errors = alpha_errors = 0
    shadow_delta = []
    outside_errors = sum(a != o for a, o in zip(ambient, outside))
    still_off = read_capture(directory / "scene-light-still-off.rgba32f")
    still_outside = read_capture(directory / "scene-light-still-outside.rgba32f")
    # The closed-form and sampled transmittance use different float operations.
    still_error = max(abs(a - b) for off, outside_pixel in zip(still_off, still_outside)
                      for a, b in zip(off, outside_pixel))
    rgba = read_capture(directory / "local-premultiplied-rgba.rgba32f")
    bgra = read_capture(directory / "local-straight-bgra.rgba32f")
    conversion_error = max(
        abs(premultiplied[component] - straight[2 - component] * straight[3])
        for premultiplied, straight in zip(rgba, bgra) for component in range(3))
    conversion_alpha_errors = sum(a[3] != b[3] for a, b in zip(rgba, bgra))
    hdr_values = sum(max(pixel[:3]) > 1.0 for pixel in bgra)
    for a, s, c in zip(ambient, shadowed, clear):
        removed = tuple(clear_rgb - shadow_rgb for clear_rgb, shadow_rgb
                        in zip(c[:3], s[:3]))
        shadow_delta.append(removed)
        lit_count += max(clear_rgb - ambient_rgb for clear_rgb, ambient_rgb
                         in zip(c[:3], a[:3])) > tolerance
        shadow_count += max(removed) > tolerance
        ordering_errors += min(removed) < -tolerance or any(
            shadow_rgb < ambient_rgb - tolerance
            for shadow_rgb, ambient_rgb in zip(s[:3], a[:3]))
        alpha_errors += not a[3] == s[3] == c[3]

    sheet = Image.new("RGB", (4 * WIDTH, HEIGHT + 24), "#171b22")
    draw = ImageDraw.Draw(sheet)
    panels = (
        ("Fog without scene light", ambient),
        ("Light without occluder", clear),
        ("Light with occluder", shadowed),
        ("Light removed by occluder (3x)", shadow_delta),
    )
    for column, (title, pixels) in enumerate(panels):
        x = column * WIDTH
        draw.text((x + 8, 5), title, fill="white")
        gain = 3.0 if column == 3 else 1.0
        values = (max(0.0, component * gain)
                  for pixel in pixels for component in pixel[:3])
        rgb = bytes(round(255 * (value / (1 + value)) ** (1 / 2.2))
                    for value in values)
        sheet.paste(Image.frombytes("RGB", (WIDTH, HEIGHT), rgb), (x, 24))
    sheet.save(preview)

    print(json.dumps({
        "illuminated_pixels": lit_count,
        "pixels_darkened_by_occluder": shadow_count,
        "ordering_errors": ordering_errors,
        "alpha_errors": alpha_errors,
        "pixels_changed_outside_light_projection": outside_errors,
        "max_error_outside_light_projection_with_still_fog": still_error,
        "max_premultiplied_rgb_roundtrip_error": conversion_error,
        "conversion_alpha_errors": conversion_alpha_errors,
        "hdr_pixels_after_conversion": hdr_values,
    }, indent=2))
    return (lit_count > 0 and shadow_count > 0 and
            not (ordering_errors or alpha_errors or outside_errors or conversion_alpha_errors) and
            still_error <= 5e-5 and conversion_error <= 5e-6 and hdr_values > 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture_dir", type=Path)
    parser.add_argument("preview", type=Path)
    args = parser.parse_args()
    raise SystemExit(0 if review(args.capture_dir, args.preview) else 1)
