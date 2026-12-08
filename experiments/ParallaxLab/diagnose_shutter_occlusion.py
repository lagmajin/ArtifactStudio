"""P4.6 controlled wide occlusion for patterned rear-surface prediction."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import time
from pathlib import Path

import numpy as np
from PIL import Image

import parallax_lab as lab
from diagnose_hidden_surface_color import distance_bands, error_summary
from diagnose_textured_hidden_surface import METHODS, patterned_layers, predict_sparse


DISPARITIES = (-64, -32, -16, -8, 8, 16, 32, 64)
RUN_ID = "rd14_shutter_occlusion"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fixture() -> tuple[np.ndarray, list[dict]]:
    _, patterned = patterned_layers()
    rear_rgb = patterned[0]["rgb"].copy()
    rear_alpha = np.ones((lab.HEIGHT, lab.WIDTH), dtype=np.float32)
    shutter_alpha = lab.antialiased_shape(lambda draw, s: draw.rounded_rectangle(
        (72 * s, 32 * s, 311 * s, 223 * s), radius=12 * s, fill=255))
    layers = [
        {"name": "patterned_rear", "depth": 0.05, "alpha": rear_alpha, "rgb": rear_rgb},
        {"name": "opaque_shutter", "depth": 1.0, "alpha": shutter_alpha,
         "rgb": np.broadcast_to(np.array([116, 116, 116], dtype=np.float32),
                                 (lab.HEIGHT, lab.WIDTH, 3)).copy()},
    ]
    background = np.rint(lab.background_for(3))
    source = np.rint(np.clip(lab.composite(background, layers), 0, 255)).astype(np.uint8)
    return source, layers


def run(output_root: Path, run_id: str) -> Path:
    run_dir = output_root / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    source, layers = fixture()
    source_top = np.full((lab.HEIGHT, lab.WIDTH), -1, dtype=np.int16)
    for index, layer in enumerate(layers):
        source_top[layer["alpha"] > 0] = index
    rear = layers[0]
    known = ((source_top == 0) & (rear["alpha"] >= 254.0 / 255.0))
    rows = []
    hashes = {}
    started_all = time.perf_counter()
    for disparity in DISPARITIES:
        target_top = np.full((lab.HEIGHT, lab.WIDTH), -1, dtype=np.int16)
        for index, layer in enumerate(layers):
            dx_layer = int(round(disparity * layer["depth"]))
            moved = lab.shift_plane(layer["alpha"], dx_layer, 0.0)
            target_top[moved > 0] = index
        dx = int(round(disparity * rear["depth"]))
        moved_rear = lab.shift_plane(rear["alpha"], dx, 0.0)
        target_mask = ((target_top == 0) & (moved_rear >= 254.0 / 255.0))
        yy, xx = np.nonzero(target_mask)
        query_xy = np.column_stack((xx - dx, yy))
        valid = ((query_xy[:, 0] >= 0) & (query_xy[:, 0] < lab.WIDTH) &
                 (query_xy[:, 1] >= 0) & (query_xy[:, 1] < lab.HEIGHT))
        oof_count = int((~valid).sum())
        yy, xx, query_xy = yy[valid], xx[valid], query_xy[valid]
        query_hidden = (~known[query_xy[:, 1], query_xy[:, 0]])
        yy, xx, query_xy = yy[query_hidden], xx[query_hidden], query_xy[query_hidden]
        if not len(xx):
            continue
        truth = np.clip(np.rint(lab.shift_plane(rear["rgb"], dx, 0.0)[yy, xx]),
                        0, 255).astype(np.uint8)
        bands = distance_bands(known, query_xy)
        for method in METHODS:
            tick = time.perf_counter()
            predicted = predict_sparse(source, known, query_xy, method)
            elapsed = time.perf_counter() - tick
            prediction = np.clip(np.rint(predicted), 0, 255).astype(np.uint8)
            x0, x1 = int(xx.min()), int(xx.max()) + 1
            y0, y1 = int(yy.min()), int(yy.max()) + 1
            shape = (y1 - y0, x1 - x0, 3)
            pred_roi = np.full(shape, 64, dtype=np.uint8)
            target_roi = np.full(shape, 64, dtype=np.uint8)
            pred_roi[yy - y0, xx - x0] = prediction
            target_roi[yy - y0, xx - x0] = truth
            out_dir = run_dir / rear["name"] / f"dx_{disparity:+03d}" / method
            out_dir.mkdir(parents=True, exist_ok=True)
            Image.fromarray(pred_roi).save(out_dir / "prediction_roi.png")
            Image.fromarray(target_roi).save(out_dir / "withheld_target_roi.png")
            errors = {"all": error_summary(prediction, truth)}
            for band, selected in (("0_to_2px", bands <= 2),
                                    ("over_2_to_8px", (bands > 2) & (bands <= 8)),
                                    ("over_8px", bands > 8)):
                errors[band] = error_summary(prediction[selected], truth[selected])
            rows.append({"scene": "wide_shutter", "layer": rear["name"], "layer_index": 0,
                         "disparity_px": disparity, "method": method,
                         "known_pixels": int(known.sum()), "hidden_target_pixels": int(len(xx)),
                         "source_coordinate_out_of_frame_pixels": oof_count,
                         "hidden_query_over_8px_fraction": float((bands > 8).mean()),
                         "elapsed_seconds": elapsed, "errors_by_distance": errors,
                         "hidden_region_bbox_xyxy": [x0, y0, x1, y1]})
            hashes[f"dx_{disparity:+03d}/{method}"] = {
                "prediction": sha256(out_dir / "prediction_roi.png"),
                "withheld_target": sha256(out_dir / "withheld_target_roi.png")}
    manifest = {
        "run_id": run_id, "diagnostic_only": True,
        "oracle_advantage": "exact rear matte, shutter matte, depths, layer identity, evaluator-only hidden texture",
        "predictor_input_contract": "quantized composite RGB plus pure-known rear samples/mask and source-coordinate queries",
        "hidden_rgb_passed_to_predictor": False, "seed": 20261117,
        "fixture": "full-frame patterned rear plus opaque rounded-rectangle shutter x=72..311 y=32..223",
        "depths": [0.05, 1.0], "disparities_px": list(DISPARITIES),
        "methods": list(METHODS), "numpy": np.__version__,
        "python": platform.python_version(), "opencv": __import__("cv2").__version__,
        "texture_generator_sha256": sha256(Path(__file__).with_name("diagnose_textured_hidden_surface.py")),
        "diagnostic_script_sha256": sha256(Path(__file__).resolve()),
        "elapsed_seconds": time.perf_counter() - started_all,
        "metrics": rows, "artifact_hashes": hashes,
    }
    (run_dir / "diagnostic_metrics.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    flat = []
    for row in rows:
        for band, stats in row["errors_by_distance"].items():
            flat.append({k: row[k] for k in ("scene", "layer", "layer_index", "disparity_px", "method")}
                        | {"distance_band": band, **stats})
    with (run_dir / "metrics.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(flat[0].keys()))
        writer.writeheader(); writer.writerows(flat)
    return run_dir


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path,
                        default=Path(__file__).resolve().parent / "captures")
    parser.add_argument("--run-id", default=RUN_ID)
    args = parser.parse_args()
    path = run(args.output.resolve(), args.run_id)
    print(path); print(path / "diagnostic_metrics.json")


if __name__ == "__main__":
    main()
