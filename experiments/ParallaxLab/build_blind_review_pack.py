"""Build randomized, one-to-one oracle/no-fill ROI comparisons from a capture."""

from __future__ import annotations

import argparse
import csv
import json
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


def bbox(mask: np.ndarray) -> tuple[int, int, int, int] | None:
    ys, xs = np.nonzero(mask)
    if xs.size == 0:
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def crop_rect(box: tuple[int, int, int, int] | None) -> tuple[int, int, int, int]:
    if box is None:
        box = (WIDTH // 2 - 32, HEIGHT // 2 - 32,
               WIDTH // 2 + 32, HEIGHT // 2 + 32)
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    width = min(WIDTH, max(128, x1 - x0 + 64))
    height = min(HEIGHT, max(128, y1 - y0 + 64))
    left = min(WIDTH - width, max(0, cx - width // 2))
    top = min(HEIGHT - height, max(0, cy - height // 2))
    return left, top, left + width, top + height


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    capture = args.capture.resolve()
    output = (args.output or capture.parent.parent / "reviews" /
              f"{capture.name}_blind_review").resolve()
    output.mkdir(parents=True, exist_ok=False)

    manifest = json.loads((capture / "metrics.json").read_text(encoding="utf-8"))
    global WIDTH, HEIGHT
    WIDTH, HEIGHT = manifest["resolution"]
    trials = []
    rng = random.Random(20261117)
    for scene in manifest["scenes"]:
        scene_path = capture / scene
        for disparity in manifest["disparities_px"]:
            suffix = f"dx_{disparity:+03d}"
            oracle = Image.open(scene_path / f"oracle_{suffix}.png").convert("RGB")
            prediction = Image.open(scene_path / f"rgbd_no_fill_{suffix}.png").convert("RGB")
            holes = np.asarray(Image.open(scene_path / f"holes_{suffix}.png").convert("L")) > 0
            disocclusion = np.asarray(
                Image.open(scene_path / f"oracle_disocclusion_{suffix}.png").convert("L")
            ) > 0
            if disparity == 0:
                roi_mask = np.asarray(
                    Image.open(scene_path / "source_foreground_alpha.png").convert("L")
                ) > 0
            else:
                roi_mask = holes | disocclusion
            rect = crop_rect(bbox(roi_mask))
            a_is_oracle = bool(rng.getrandbits(1))
            left, right = ((oracle, prediction) if a_is_oracle
                           else (prediction, oracle))
            panels = [left.crop(rect), right.crop(rect),
                      Image.open(scene_path / f"holes_{suffix}.png").convert("RGB").crop(rect)]
            w, h = panels[0].size
            card = Image.new("RGB", (w * 3 + 16, h + 24), "#24272b")
            draw = ImageDraw.Draw(card)
            code = f"T{len(trials) + 1:03d}"
            for index, (label, panel) in enumerate(zip(("A", "B", "H"), panels)):
                x = index * (w + 8)
                draw.text((x + 2, 3), f"{code}  {label}", fill="#f0f0f0")
                card.paste(panel, (x, 24))
            card.save(output / f"{code}.png")
            trials.append((code, scene, disparity, "A" if a_is_oracle else "B", *rect))

    rng.shuffle(trials)
    # Reorder files to the blinded trial order; IDs and side labels stay neutral.
    for order, row in enumerate(trials, 1):
        (output / f"{row[0]}.png").rename(output / f"{order:03d}.png")

    with (output / "answer_key.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("order", "trial", "scene", "disparity_px", "oracle_side",
                         "x0", "y0", "x1", "y1"))
        for order, row in enumerate(trials, 1):
            writer.writerow((order, *row))
    (output / "README.txt").write_text(
        "Blind review pack. Each PNG is a pair (A/B) plus hole mask (H). "
        "Image pixels are shown 1:1; card labels reveal no scene or offset. "
        "Order and A/B sides use deterministic seed 20261117. "
        "Keep answer_key.csv closed until observations are recorded.\n",
        encoding="utf-8",
    )
    print(output)
    print(f"trials={len(trials)}")


if __name__ == "__main__":
    main()
