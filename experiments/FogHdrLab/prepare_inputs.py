"""Convert the manifest's PFM fixtures to top-down GPU upload buffers."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import struct


def read_fixture(root, name, digest, width, height):
    data = (root / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Fixture hash mismatch: {name}")
    magic, size, scale, payload = data.split(b"\n", 3)
    if (magic != b"PF" or tuple(map(int, size.split())) != (width, height)
            or float(scale) != -1 or len(payload) != width * height * 12):
        raise ValueError(f"Unexpected RGB PFM layout: {name}")
    row_bytes = width * 12
    for row in range(height - 1, -1, -1):
        yield from struct.iter_unpack("<3f", payload[row * row_bytes:(row + 1) * row_bytes])


def prepare(manifest_path, output, alpha_pair=False):
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    width, height = manifest["size"]
    if min(width, height) < 1:
        raise ValueError("Invalid fixture dimensions")
    color = manifest["candidates"]["f0_no_fog"]
    depth = manifest["depth"]
    root = manifest_path.parent
    rgba = bytearray()
    distance = bytearray()
    for rgb in read_fixture(root, color["pfm"], color["pfm_sha256"], width, height):
        if not all(map(math.isfinite, rgb)):
            raise ValueError("Non-finite input RGB")
        rgba.extend(struct.pack("<4f", *rgb, 1.0))
    for r, g, b in read_fixture(root, depth["file"], depth["sha256"], width, height):
        if r != g or r != b or not 0.0 <= r <= 1.0:
            raise ValueError("Expected replicated normalized ray distance")
        distance.extend(struct.pack("<f", r))
    output.mkdir(parents=True, exist_ok=True)
    (output / "source.rgba32f").write_bytes(rgba)
    (output / "depth.r32f").write_bytes(distance)
    if alpha_pair:
        with (output / "straight.rgba32f").open("wb") as straight, (
                output / "premultiplied.rgba32f").open("wb") as associated:
            for index, (r, g, b, _) in enumerate(struct.iter_unpack("<4f", rgba)):
                alpha = max(0, min(1, 2 * (index % width) / width - 0.5))
                straight.write(struct.pack("<4f", r, g, b, alpha))
                associated.write(struct.pack("<4f", r * alpha, g * alpha, b * alpha, alpha))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--alpha-pair", action="store_true")
    args = parser.parse_args()
    prepare(args.manifest, args.output, args.alpha_pair)
