"""Build blinded 1:1 cards for the oracle-surface metadata diagnostic."""

from __future__ import annotations

import argparse
import csv
import random
from pathlib import Path

from PIL import Image, ImageDraw


METHODS = ("meta_nearest", "meta_telea_r16")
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
        scene, disparity = roi["scene"], int(roi["disparity_px"])
        x0, y0, x1, y1 = (int(roi[k]) for k in ("x0", "y0", "x1", "y1"))
        suffix = f"dx_{disparity:+03d}"
        scene_dir = capture / scene
        contents = [
            ("oracle", scene_dir / f"oracle_{suffix}.png"),
            ("no_fill", scene_dir / f"rgbd_no_fill_{suffix}.png"),
        ] + [(name, candidates / name / scene / f"surface_{suffix}.png") for name in METHODS]
        rng.shuffle(contents)
        trial = f"Q{index:03d}"
        tw, th, gutter, header = x1 - x0, y1 - y0, 4, 22
        cols = 2
        rows_count = (len(contents) + cols - 1) // cols
        card = Image.new("RGB", (tw * cols + gutter * (cols - 1),
                                 (th + header) * rows_count + gutter * (rows_count - 1)),
                         "#24272b")
        draw = ImageDraw.Draw(card)
        mapping = []
        for panel, (name, path) in enumerate(contents):
            label = chr(ord("A") + panel)
            tile = Image.open(path).convert("RGB").crop((x0, y0, x1, y1))
            col, row = panel % cols, panel // cols
            left, top = col * (tw + gutter), row * (th + header + gutter)
            draw.text((left + 2, top + 2), f"{trial} {label}", fill="#f0f0f0")
            card.paste(tile, (left, top + header))
            mapping.append(f"{label}={name}")
        card.save(output / f"{index:03d}.png")
        rows.append((index, trial, scene, disparity, x0, y0, x1, y1, *mapping))
    with (output / "answer_key.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("order", "trial", "scene", "disparity_px", "x0", "y0", "x1", "y1",
                         "panel_a", "panel_b", "panel_c", "panel_d"))
        writer.writerows(rows)
    (output / "README.txt").write_text(
        "Blind four-way diagnostic: randomized oracle, no-fill, and two oracle-surface metadata "
        "reconstructions. These reconstructions receive exact per-surface alpha/depth, so they are "
        "diagnostics, not source-only candidates. Keep answer_key.csv closed until review. "
        f"Seed: {SEED}.\n", encoding="utf-8")
    print(output)
    print(f"trials={len(rows)}")


if __name__ == "__main__":
    main()
