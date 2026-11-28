"""Generate the CPU reference for the Qt-camera DSV capture."""

import argparse
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from fog_height_camera_scene_rd import fog_reference
from fog_height_image_fixture_rd import HEIGHT, WIDTH, pack_pfm, ray_for_pixel


def prepare(source_path, reference_path, height):
    source = source_path.read_bytes()
    if len(source) != WIDTH * HEIGHT * 16:
        raise ValueError("Unexpected source size")
    reference = []
    for index, (*rgb, _) in enumerate(struct.iter_unpack("<4f", source)):
        x, y = index % WIDTH, index // WIDTH
        if x < WIDTH // 2:
            ray = ray_for_pixel(x, y)
            # ArtifactCameraLayer applies a Y flip to the Qt projection.
            rgb = fog_reference(rgb, height, -ray[1], 12 / ray[2], density=0.008 * 0.7)
        reference.append(rgb)
    pack_pfm(reference_path, reference)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("--camera-height", type=float, default=4.0)
    args = parser.parse_args()
    prepare(args.source, args.reference, args.camera_height)
