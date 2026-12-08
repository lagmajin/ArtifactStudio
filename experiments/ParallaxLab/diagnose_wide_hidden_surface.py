"""P4.4 wide-occlusion stress for oracle-metadata patterned RGB completion."""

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


DISPARITIES = (-32, -16, -8, 8, 16, 32)
DEPTHS = (0.05, 0.50, 1.00)
RUN_ID = "rd12_wide_hidden_surface"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(output_root: Path, run_id: str, disparities: tuple[int, ...] = DISPARITIES) -> Path:
    run_dir = output_root / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    source, layers = patterned_layers()
    for layer, depth in zip(layers, DEPTHS):
        layer["depth"] = depth
    source_top = np.full((lab.HEIGHT, lab.WIDTH), -1, dtype=np.int16)
    for index, layer in enumerate(layers):
        source_top[layer["alpha"] > 0] = index
    rows = []
    hashes = {}
    started_all = time.perf_counter()
    for layer_index, layer in enumerate(layers):
        known = ((source_top == layer_index) & (layer["alpha"] >= 254.0 / 255.0))
        for disparity in disparities:
            target_top = np.full((lab.HEIGHT, lab.WIDTH), -1, dtype=np.int16)
            for target_index, target_layer in enumerate(layers):
                dx_target = int(round(disparity * target_layer["depth"]))
                moved = lab.shift_plane(target_layer["alpha"], dx_target, 0.0)
                target_top[moved > 0] = target_index
            dx = int(round(disparity * layer["depth"]))
            target_alpha = lab.shift_plane(layer["alpha"], dx, 0.0)
            target_mask = ((target_top == layer_index) &
                           (target_alpha >= 254.0 / 255.0))
            yy, xx = np.nonzero(target_mask)
            if not len(xx):
                continue
            query_xy = np.column_stack((xx - dx, yy))
            source_in_frame = ((query_xy[:, 0] >= 0) &
                               (query_xy[:, 0] < lab.WIDTH) &
                               (query_xy[:, 1] >= 0) &
                               (query_xy[:, 1] < lab.HEIGHT))
            out_of_frame_pixels = int((~source_in_frame).sum())
            yy = yy[source_in_frame]
            xx = xx[source_in_frame]
            query_xy = query_xy[source_in_frame]
            if not len(xx):
                continue
            exact = np.clip(np.rint(lab.shift_plane(layer["rgb"], dx, 0.0)[yy, xx]),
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
                target_roi[yy - y0, xx - x0] = exact
                out_dir = run_dir / layer["name"] / f"dx_{disparity:+03d}" / method
                out_dir.mkdir(parents=True, exist_ok=True)
                Image.fromarray(pred_roi).save(out_dir / "prediction_roi.png")
                Image.fromarray(target_roi).save(out_dir / "withheld_target_roi.png")
                errors = {"all": error_summary(prediction, exact)}
                for band, selected in (("0_to_2px", bands <= 2),
                                        ("over_2_to_8px", (bands > 2) & (bands <= 8)),
                                        ("over_8px", bands > 8)):
                    errors[band] = error_summary(prediction[selected], exact[selected])
                rows.append({"scene": "textured_stack_wide", "layer": layer["name"],
                             "layer_index": layer_index, "disparity_px": disparity,
                             "method": method, "known_pixels": int(known.sum()),
                             "hidden_target_pixels": int(len(xx)),
                             "source_coordinate_out_of_frame_pixels": out_of_frame_pixels,
                             "hidden_query_over_8px_fraction": float((bands > 8).mean()),
                             "elapsed_seconds": elapsed, "errors_by_distance": errors,
                             "hidden_region_bbox_xyxy": [x0, y0, x1, y1]})
                hashes[f"{layer['name']}/dx_{disparity:+03d}/{method}"] = {
                    "prediction": sha256(out_dir / "prediction_roi.png"),
                    "withheld_target": sha256(out_dir / "withheld_target_roi.png")}
    manifest = {
        "run_id": run_id, "diagnostic_only": True,
        "oracle_advantage": "exact surface matte, depth, identity, and evaluator-only hidden texture",
        "predictor_input_contract": "quantized composite RGB plus pure source-visible surface samples/mask and source-coordinate queries",
        "hidden_rgb_passed_to_predictor": False, "seed": 20261117,
        "depths": list(DEPTHS), "disparities_px": list(disparities),
        "out_of_frame_mapping_pixels_excluded_from_color_error": True,
        "methods": list(METHODS), "numpy": np.__version__,
        "python": platform.python_version(), "opencv": __import__("cv2").__version__,
        "diagnostic_script_sha256": sha256(Path(__file__).resolve()),
        "texture_generator_sha256": sha256(Path(__file__).with_name("diagnose_textured_hidden_surface.py")),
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
    parser.add_argument("--disparities", type=int, nargs="+", default=list(DISPARITIES))
    args = parser.parse_args()
    path = run(args.output.resolve(), args.run_id, tuple(args.disparities))
    print(path); print(path / "diagnostic_metrics.json")


if __name__ == "__main__":
    main()
