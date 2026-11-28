"""Compare the two fog alpha encodings over dark and HDR backgrounds."""

import argparse
import json
import math
from pathlib import Path
import struct


def compare(source_path, straight_path, premultiplied_path, preview=None):
    buffers = [path.read_bytes() for path in (source_path, straight_path, premultiplied_path)]
    size = len(buffers[0])
    if not size or size % 16 or any(len(buffer) != size for buffer in buffers):
        raise ValueError("Expected three equally sized RGBA32F buffers")

    backgrounds = {"dark": (0.02, 0.02, 0.02), "hdr": (2.0, 0.5, 0.25)}
    panels = {name: (bytearray(), bytearray()) for name in backgrounds} if preview else None
    counts = {"transparent": 0, "partial": 0, "opaque": 0}
    peak = {name: {region: 0.0 for region in counts} for name in backgrounds}
    alpha_mismatches = transparent_rgb_leaks = 0
    for source, straight, associated in zip(*(struct.iter_unpack("<4f", buf) for buf in buffers)):
        if any(not all(map(math.isfinite, pixel)) for pixel in (source, straight, associated)):
            raise ValueError("Non-finite input or capture")
        alpha = source[3]
        if not 0.0 <= alpha <= 1.0:
            raise ValueError("Fixture alpha outside [0, 1]")
        region = "transparent" if alpha == 0 else "opaque" if alpha == 1 else "partial"
        counts[region] += 1
        alpha_mismatches += straight[3] != alpha or associated[3] != alpha
        transparent_rgb_leaks += alpha == 0 and any(associated[:3])
        for name, bg in backgrounds.items():
            straight_over = tuple(straight[c] * straight[3] + bg[c] * (1 - straight[3]) for c in range(3))
            premult_over = tuple(associated[c] + bg[c] * (1 - associated[3]) for c in range(3))
            error = max(abs(a - b) for a, b in zip(straight_over, premult_over))
            peak[name][region] = max(peak[name][region], error)
            if panels is not None:
                for panel, rgb in zip(panels[name], (straight_over, premult_over)):
                    for channel in rgb:
                        value = max(channel, 0.0)
                        panel.append(round(255 * (value / (1 + value)) ** (1 / 2.2)))
    if panels is not None:
        from PIL import Image, ImageDraw

        width, height = 256, 144
        if size != width * height * 16:
            raise ValueError("Preview requires the 256×144 Fog HDR Lab fixture")
        sheet = Image.new("RGB", (width * 4, (height * 2 + 24) * 2), "#171b22")
        draw = ImageDraw.Draw(sheet)
        for row, (name, pair) in enumerate(panels.items()):
            y = row * (height * 2 + 24)
            for column, (encoding, panel) in enumerate(zip(("straight", "premultiplied"), pair)):
                x = column * width * 2
                draw.text((x + 8, y + 4), f"{name} background / {encoding}", fill="white")
                rgb = Image.frombytes("RGB", (width, height), bytes(panel))
                sheet.paste(rgb.resize((width * 2, height * 2), Image.Resampling.NEAREST), (x, y + 24))
        sheet.save(preview)
    return {
        "pixel_counts": counts,
        "alpha_mismatches": alpha_mismatches,
        "transparent_rgb_leaks": transparent_rgb_leaks,
        "max_rgb_error_over_background": peak,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Straight RGBA32F fixture before fog")
    parser.add_argument("straight", type=Path, help="Straight capture")
    parser.add_argument("premultiplied", type=Path, help="Premultiplied capture")
    parser.add_argument("--preview", type=Path, help="Optional PNG contact sheet")
    args = parser.parse_args()
    print(json.dumps(compare(args.source, args.straight, args.premultiplied, args.preview), indent=2))
