"""Create randomized 1:1 prediction/withheld-color diagnostic cards."""

from __future__ import annotations

import argparse
import csv
import random
from pathlib import Path

from PIL import Image, ImageDraw


SEED = 20261117


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    capture, output = args.capture.resolve(), args.output.resolve()
    metrics = __import__("json").loads(
        (capture / "diagnostic_metrics.json").read_text(encoding="utf-8"))["metrics"]
    output.mkdir(parents=True, exist_ok=False)
    trials = []
    rng = random.Random(SEED)
    for row in metrics:
        scene, layer, disparity = row.get("scene", "textured_stack"), row["layer"], row["disparity_px"]
        method = row["method"]
        suffix = f"dx_{disparity:+03d}"
        base = capture / scene / layer / suffix if "scene" in row else capture / layer / suffix
        if not base.exists():
            base = capture / layer / suffix
        prediction_path = base / method / "prediction_roi.png"
        target_path = base / method / "withheld_target_roi.png"
        prediction = Image.open(prediction_path).convert("RGB")
        target = Image.open(target_path).convert("RGB")
        # Cards keep the native ROI dimensions, so all comparisons remain 1:1.
        pair = [("prediction", prediction), ("withheld_target", target)]
        rng.shuffle(pair)
        trial = f"H{len(trials) + 1:04d}"
        width, height = prediction.size
        card = Image.new("RGB", (width * 2 + 12, height + 22), "#24272b")
        draw = ImageDraw.Draw(card)
        mapping = []
        for index, (name, tile) in enumerate(pair):
            label = "AB"[index]
            x = index * (width + 12)
            draw.text((x + 2, 2), f"{trial} {label}", fill="#f0f0f0")
            card.paste(tile, (x, 22))
            mapping.append(name)
        card.save(output / f"{len(trials) + 1:04d}.png")
        trials.append((trial, scene, layer, disparity, method, *mapping))
    with (output / "answer_key.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("trial", "scene", "layer", "disparity_px", "method", "panel_a", "panel_b"))
        writer.writerows(trials)
    (output / "README.txt").write_text(
        "Randomized 1:1 spatial ROI cards comparing hidden-color predictions with withheld exact synthetic color. "
        "Oracle metadata is used to identify layers and hidden pixels, so this is diagnostic only. "
        "Keep answer_key.csv closed until review. Seed: 20261117.\n", encoding="utf-8")
    print(output)
    print(f"trials={len(trials)}")


if __name__ == "__main__":
    main()
