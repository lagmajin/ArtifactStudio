"""Create a randomized 1:1 blind review pack for surface candidates."""

from __future__ import annotations

import argparse
import csv
import random
from pathlib import Path

from PIL import Image, ImageDraw


METHODS = ("nearest_plate", "telea_r16", "telea_r32", "ns_r16", "ns_r32")
SEED = 20261117


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("candidates", type=Path)
    parser.add_argument("baseline_review_key", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    capture, candidates = args.capture.resolve(), args.candidates.resolve()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    with args.baseline_review_key.resolve().open(newline="", encoding="utf-8") as stream:
        roi_rows = list(csv.DictReader(stream))

    rng = random.Random(SEED)
    rows = []
    for index, roi in enumerate(roi_rows, 1):
        scene = roi["scene"]
        disparity = int(roi["disparity_px"])
        x0, y0, x1, y1 = (int(roi[k]) for k in ("x0", "y0", "x1", "y1"))
        suffix = f"dx_{disparity:+03d}"
        source_dir = capture / scene
        contents = [
            ("oracle", source_dir / f"oracle_{suffix}.png"),
            ("no_fill", source_dir / f"rgbd_no_fill_{suffix}.png"),
        ]
        contents.extend((name, candidates / name / scene / f"surface_{suffix}.png")
                        for name in METHODS)
        rng.shuffle(contents)
        trial = f"Q{index:03d}"
        tile_w, tile_h, gutter, header = x1 - x0, y1 - y0, 4, 22
        cols, rows_count = 3, (len(contents) + 2) // 3
        card = Image.new("RGB", (tile_w * cols + gutter * (cols - 1),
                                 (tile_h + header) * rows_count + gutter * (rows_count - 1)),
                         "#24272b")
        draw = ImageDraw.Draw(card)
        mapping = []
        for panel, (name, path) in enumerate(contents):
            label = chr(ord("A") + panel)
            tile = Image.open(path).convert("RGB").crop((x0, y0, x1, y1))
            col, row = panel % cols, panel // cols
            left, top = col * (tile_w + gutter), row * (tile_h + header + gutter)
            draw.text((left + 2, top + 2), f"{trial} {label}", fill="#f0f0f0")
            card.paste(tile, (left, top + header))
            mapping.append(f"{label}={name}")
        card.save(output / f"{index:03d}.png")
        rows.append((index, trial, scene, disparity, x0, y0, x1, y1, *mapping))

    with (output / "answer_key.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("order", "trial", "scene", "disparity_px", "x0", "y0", "x1", "y1",
                         "panel_a", "panel_b", "panel_c", "panel_d", "panel_e", "panel_f", "panel_g"))
        writer.writerows(rows)
    (output / "README.txt").write_text(
        "Blind seven-way comparison: A-G mix oracle, no-fill, and five fixed surface-separation candidates. "
        "All crops are 1:1. Keep answer_key.csv closed until visual observations are recorded. "
        f"Seed: {SEED}.\n", encoding="utf-8")
    print(output)
    print(f"trials={len(rows)}")


if __name__ == "__main__":
    main()
