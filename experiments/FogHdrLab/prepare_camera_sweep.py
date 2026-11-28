"""Generate reprojected HDR color, depth and analytic references for a level camera lift."""

import json
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from fog_height_camera_scene_rd import fog_reference, scene_sample
from fog_height_image_fixture_rd import WIDTH, HEIGHT, RAY_LIMIT, ray_for_pixel


def prepare(root):
    root.mkdir(parents=True, exist_ok=True)
    rays = [ray_for_pixel(x, y) for y in range(HEIGHT) for x in range(WIDTH)]
    frames = []
    for index in range(9):
        height = 2 + index * 0.25
        name = f"frame-{index:02}"
        folder = root / name
        folder.mkdir(exist_ok=True)
        source = bytearray()
        depth = bytearray()
        rows = [bytearray() for _ in range(HEIGHT)]
        for i, ray in enumerate(rays):
            rgb, distance, _ = scene_sample((0., height, 0.), ray)
            source.extend(struct.pack("<4f", *rgb, 1.0))
            depth.extend(struct.pack("<f", distance / RAY_LIMIT))
            reference = fog_reference(rgb, height, ray[1], distance, density=0.008 * 0.7)
            rows[i // WIDTH].extend(struct.pack("<3f", *reference))
        (folder / "source.rgba32f").write_bytes(source)
        (folder / "depth.r32f").write_bytes(depth)
        header = f"PF\n{WIDTH} {HEIGHT}\n-1.0\n".encode("ascii")
        (folder / "reference.pfm").write_bytes(header + b"".join(reversed(rows)))
        frames.append({"folder": name, "camera_height": height})
    (root / "frames.json").write_text(json.dumps(frames, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
