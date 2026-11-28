"""Compare a tightly packed top-down RGBA32F capture with an RGB PFM."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import struct


def compare(capture_path, reference_path):
    capture = capture_path.read_bytes()
    reference = reference_path.read_bytes()
    magic, size, scale, pixels = reference.split(b"\n", 3)
    width, height = map(int, size.split())
    if magic != b"PF" or float(scale) != -1 or min(width, height) < 1:
        raise ValueError("Expected a little-endian RGB PFM with unit scale")
    count = width * height
    if len(capture) != count * 16 or len(pixels) != count * 12:
        raise ValueError("Image byte counts do not match the reference dimensions")

    errors = []
    nonfinite_pixels = alpha_mismatches = hdr_pixels = 0
    rgb_max = None
    for index, rgba in enumerate(struct.iter_unpack("<4f", capture)):
        if not all(map(math.isfinite, rgba)):
            nonfinite_pixels += 1
            continue
        y, x = divmod(index, width)
        offset = ((height - 1 - y) * width + x) * 12
        expected = struct.unpack_from("<3f", pixels, offset)
        if not all(map(math.isfinite, expected)):
            raise ValueError("Reference contains non-finite RGB")
        peak = max(rgba[:3])
        rgb_max = peak if rgb_max is None else max(rgb_max, peak)
        hdr_pixels += peak > 1.0
        alpha_mismatches += rgba[3] != 1.0
        errors.extend(abs(actual - target) for actual, target in zip(rgba[:3], expected))

    errors.sort()
    return {
        "size": [width, height],
        "capture_sha256": hashlib.sha256(capture).hexdigest(),
        "reference_sha256": hashlib.sha256(reference).hexdigest(),
        "finite_pixel_count": count - nonfinite_pixels,
        "nonfinite_pixel_count": nonfinite_pixels,
        "alpha_mismatch_count_among_finite_pixels": alpha_mismatches,
        "hdr_pixel_fraction_among_finite_pixels": hdr_pixels / (count - nonfinite_pixels)
        if nonfinite_pixels < count else None,
        "rgb_max": rgb_max,
        "rgb_channel_mae": math.fsum(errors) / len(errors) if errors else None,
        "rgb_channel_error_p99": errors[math.ceil(len(errors) * 0.99) - 1] if errors else None,
        "rgb_channel_error_max": errors[-1] if errors else None,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("reference", type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(args.capture, args.reference), indent=2, allow_nan=False))
