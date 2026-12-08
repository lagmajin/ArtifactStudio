"""Build randomized blind, one-to-one comparisons for fixed fill candidates."""

from __future__ import annotations

import argparse
import csv
import json
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("candidates", type=Path)
    parser.add_argument("baseline_review_key", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    capture = args.capture.resolve()
    candidates = args.candidates.resolve()
    key_path = args.baseline_review_key.resolve()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)

    manifest = json.loads((capture / "metrics.json").read_text(encoding="utf-8"))
    rng = random.Random(20261117)
    with key_path.open(newline="", encoding="utf-8") as stream:
        roi_rows = list(csv.DictReader(stream))
    candidate_names = ("telea_r3", "telea_r8", "ns_r3", "ns_r8", "nearest_valid")
    rows = []
    panel_records = []
    for roi in roi_rows:
        scene = roi["scene"]
        disparity = int(roi["disparity_px"])
        x0, y0, x1, y1 = (int(roi[k]) for k in ("x0", "y0", "x1", "y1"))
        suffix = f"dx_{disparity:+03d}"
        scene_dir = capture / scene
        image_paths = {
            "oracle": scene_dir / f"oracle_{suffix}.png",
            "no_fill": scene_dir / f"rgbd_no_fill_{suffix}.png",
        }
        for name in candidate_names:
            image_paths[name] = candidates / name / scene / f"{suffix}.png"
        contents = list(image_paths.items())
        rng.shuffle(contents)
        trial_id = f"Q{len(rows) + 1:03d}"
        tile_w, tile_h = x1 - x0, y1 - y0
        gutter, header = 4, 22
        column_count = 3
        row_count = (len(contents) + column_count - 1) // column_count
        card = Image.new("RGB", (tile_w * column_count + gutter * (column_count - 1),
                                 (tile_h + header) * row_count + gutter * (row_count - 1)),
                         "#24272b")
        draw = ImageDraw.Draw(card)
        mapping = []
        for index, (content_name, path) in enumerate(contents):
            label = chr(ord("A") + index)
            tile = Image.open(path).convert("RGB").crop((x0, y0, x1, y1))
            col, row = index % 3, index // 3
            left = col * (tile_w + gutter)
            top = row * (tile_h + header + gutter)
            draw.text((left + 2, top + 2), f"{trial_id} {label}", fill="#f0f0f0")
            card.paste(tile, (left, top + header))
            mapping.append(f"{label}={content_name}")
        card.save(output / f"{trial_id}.png")
        rows.append((trial_id, scene, disparity, x0, y0, x1, y1, *mapping))
    rng.shuffle(rows)
    for order, row in enumerate(rows, 1):
        (output / f"{row[0]}.png").rename(output / f"{order:03d}.png")
        panel_records.append((order, *row))
    with (output / "answer_key.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        panel_headers = tuple(f"panel_{chr(ord('a') + index)}"
                              for index in range(len(candidate_names) + 2))
        writer.writerow(("order", "trial", "scene", "disparity_px", "x0", "y0", "x1", "y1",
                         *panel_headers))
        writer.writerows(panel_records)
    (output / "README.txt").write_text(
        "Blind six-way comparison: A-F are a randomized mix of oracle, no-fill, "
        "and four fixed OpenCV fill candidates. Images are cropped at 1:1; "
        "trial order and panel roles are in answer_key.csv. Keep the key closed "
        "until visual observations are recorded. Seed: 20261117.\n",
        encoding="utf-8",
    )
    print(output)
    print(f"trials={len(panel_records)}")


if __name__ == "__main__":
    main()
