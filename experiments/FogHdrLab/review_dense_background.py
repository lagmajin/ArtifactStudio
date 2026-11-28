"""Review the dense fog capture on a half-covered depth target."""

import argparse
import json
import math
from pathlib import Path
import struct
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from fog_height_camera_scene_rd import fog_reference
from fog_height_image_fixture_rd import HEIGHT, WIDTH, ray_for_pixel


def review(capture_dir, source_path, preview_path):
    def read(path):
        pixels = list(struct.iter_unpack("<4f", path.read_bytes()))
        if len(pixels) != WIDTH * HEIGHT or any(
                not all(map(math.isfinite, pixel)) for pixel in pixels):
            raise ValueError(f"Unexpected or non-finite data: {path}")
        return pixels

    source = read(source_path)
    geometry = read(capture_dir / "dense-geometry-only.rgba32f")
    background = read(capture_dir / "dense-with-background.rgba32f")
    geometry_changes = clear_changes = fogged_background_pixels = alpha_changes = 0
    reference_max_error = 0.0
    for i, (original, before, after) in enumerate(zip(source, geometry, background)):
        x, y = i % WIDTH, i // WIDTH
        alpha_changes += original[3] != before[3] or original[3] != after[3]
        if x < WIDTH // 2:
            geometry_changes += before != after
        else:
            clear_changes += original != before
            fogged_background_pixels += before != after
            ray = ray_for_pixel(x, y)
            expected = fog_reference(original[:3], 4.0, -ray[1], 120.0, density=0.008 * 0.7 * 50)
            reference_max_error = max(reference_max_error,
                                      *(abs(a - b) for a, b in zip(after[:3], expected)))

    sheet = Image.new("RGB", (3 * WIDTH * 2, HEIGHT * 2 + 24), "#171b22")
    draw = ImageDraw.Draw(sheet)
    panels = (("Fog off", source), ("Dense: geometry only", geometry),
              ("Dense: geometry and background", background))
    for column, (title, pixels) in enumerate(panels):
        x = column * WIDTH * 2
        draw.text((x + 8, 5), title, fill="white")
        rgb = bytes(round(255 * (c / (1 + c)) ** (1 / 2.2))
                    for pixel in pixels for c in map(lambda v: max(v, 0.0), pixel[:3]))
        panel = Image.frombytes("RGB", (WIDTH, HEIGHT), rgb)
        sheet.paste(panel.resize((WIDTH * 2, HEIGHT * 2), Image.Resampling.NEAREST), (x, 24))
    sheet.save(preview_path)
    return {
        "geometry_pixels_changed_by_background_option": geometry_changes,
        "background_pixels_changed_with_option_off": clear_changes,
        "fogged_background_pixels": fogged_background_pixels,
        "alpha_changes": alpha_changes,
        "background_reference_max_rgb_error": reference_max_error,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture_dir", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("preview", type=Path)
    args = parser.parse_args()
    print(json.dumps(review(args.capture_dir, args.source, args.preview), indent=2))
