"""P4.3 oracle-metadata diagnostic for patterned hidden surface RGB."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

import parallax_lab as lab
from diagnose_hidden_surface_color import distance_bands, error_summary, fit_predictor


METHODS = ("median", "nearest", "affine_huber", "telea_r16", "ns_r16")
RUN_ID = "rd11_textured_hidden_surface"
SEED = 20261117


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def patterned_layers() -> tuple[np.ndarray, list[dict]]:
    _, _, source_layers, _ = lab.make_scene("stacked_shapes")
    yy, xx = np.mgrid[0:lab.HEIGHT, 0:lab.WIDTH]
    bases = ((218.0, 86.0, 68.0), (78.0, 179.0, 144.0), (82.0, 111.0, 220.0))
    layers = []
    for index, layer in enumerate(source_layers):
        phase = index * 0.83
        u = xx * (0.91 if index % 2 == 0 else 0.62) + yy * (0.42 if index % 2 == 0 else -0.79)
        wave_low = 24.0 * np.sin(2.0 * np.pi * u / 37.0 + phase)
        wave_high = 12.0 * np.sin(2.0 * np.pi * (xx + 0.37 * yy) / 9.0 - phase * 0.7)
        rng = np.random.default_rng(SEED + 101 * index)
        grain = rng.normal(0.0, 4.0, (lab.HEIGHT, lab.WIDTH, 3))
        texture = np.asarray(bases[index], dtype=np.float64)[None, None, :] + \
            (wave_low + wave_high)[..., None] + grain
        layer_copy = {"name": layer["name"], "depth": layer["depth"],
                      "alpha": layer["alpha"].copy(),
                      "rgb": np.rint(np.clip(texture, 0, 255)).astype(np.float32)}
        layers.append(layer_copy)
    source = np.rint(np.clip(lab.composite(np.rint(lab.background_for(3)), layers), 0, 255)).astype(np.uint8)
    return source, layers


def predict_sparse(source: np.ndarray, known: np.ndarray, query_xy: np.ndarray,
                   method: str) -> np.ndarray:
    if method in ("median", "nearest", "affine_huber"):
        return fit_predictor(source.astype(np.float64), known, query_xy, method)
    inpaint_method = cv2.INPAINT_TELEA if method == "telea_r16" else cv2.INPAINT_NS
    masked = np.zeros_like(source, dtype=np.uint8)
    masked[known] = source[known]
    unknown = (~known).astype(np.uint8) * 255
    filled = cv2.inpaint(masked, unknown, 16.0, inpaint_method)
    x, y = query_xy[:, 0], query_xy[:, 1]
    valid = (x >= 0) & (x < lab.WIDTH) & (y >= 0) & (y < lab.HEIGHT)
    output = np.zeros((len(query_xy), 3), dtype=np.float64)
    output[valid] = filled[y[valid], x[valid]].astype(np.float64)
    return output


def run(output_root: Path, run_id: str) -> Path:
    run_dir = output_root / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    source, layers = patterned_layers()
    # Any nonzero alpha on a later layer contaminates the source composite.
    source_top = np.full((lab.HEIGHT, lab.WIDTH), -1, dtype=np.int16)
    for index, layer in enumerate(layers):
        source_top[layer["alpha"] > 0] = index
    rows = []
    hashes = {}
    for layer_index, layer in enumerate(layers):
        known = ((source_top == layer_index) &
                 (layer["alpha"] >= 254.0 / 255.0))
        for disparity in lab.DISPARITIES:
            if disparity == 0:
                continue
            dx = int(round(disparity * layer["depth"]))
            target_alpha = lab.shift_plane(layer["alpha"], dx, 0.0)
            target_top = np.full((lab.HEIGHT, lab.WIDTH), -1, dtype=np.int16)
            for target_index, target_layer in enumerate(layers):
                target_dx = int(round(disparity * target_layer["depth"]))
                moved_alpha = lab.shift_plane(target_layer["alpha"], target_dx, 0.0)
                target_top[moved_alpha > 0.0] = target_index
            target_mask = ((target_top == layer_index) &
                           (target_alpha >= 254.0 / 255.0))
            yy, xx = np.nonzero(target_mask & ~known)
            if not len(xx):
                continue
            # A target pixel at x came from source-surface coordinate x - dx.
            query_xy = np.column_stack((xx - dx, yy))
            truth = lab.shift_plane(layer["rgb"], dx, 0.0)[yy, xx]
            bands = distance_bands(known, query_xy)
            for method in METHODS:
                started = time.perf_counter()
                pred = predict_sparse(source, known, query_xy, method)
                elapsed = time.perf_counter() - started
                prediction = np.clip(np.rint(pred), 0, 255).astype(np.uint8)
                exact = np.clip(np.rint(truth), 0, 255).astype(np.uint8)
                x0, x1 = int(xx.min()), int(xx.max()) + 1
                y0, y1 = int(yy.min()), int(yy.max()) + 1
                roi_shape = (y1 - y0, x1 - x0, 3)
                pred_roi = np.full(roi_shape, 64, dtype=np.uint8)
                truth_roi = np.full(roi_shape, 64, dtype=np.uint8)
                pred_roi[yy - y0, xx - x0] = prediction
                truth_roi[yy - y0, xx - x0] = exact
                key = f"{layer['name']}/dx_{disparity:+03d}/{method}"
                out_dir = run_dir / layer["name"] / f"dx_{disparity:+03d}" / method
                out_dir.mkdir(parents=True, exist_ok=True)
                Image.fromarray(pred_roi).save(out_dir / "prediction_roi.png")
                Image.fromarray(truth_roi).save(out_dir / "withheld_target_roi.png")
                summaries = {"all": error_summary(prediction, exact)}
                for band_name, selected in (("0_to_2px", bands <= 2),
                                            ("over_2_to_8px", (bands > 2) & (bands <= 8)),
                                            ("over_8px", bands > 8)):
                    summaries[band_name] = error_summary(prediction[selected], exact[selected])
                rows.append({"layer": layer["name"], "layer_index": layer_index,
                             "disparity_px": disparity, "method": method,
                             "known_pixels": int(known.sum()), "hidden_target_pixels": int(len(xx)),
                             "elapsed_seconds": elapsed, "errors_by_distance": summaries,
                             "hidden_region_bbox_xyxy": [x0, y0, x1, y1]})
                hashes[key] = {"prediction": sha256(out_dir / "prediction_roi.png"),
                               "withheld_target": sha256(out_dir / "withheld_target_roi.png")}
    manifest = {
        "run_id": run_id, "diagnostic_only": True,
        "oracle_advantage": "exact surface matte, depth, identity, and evaluator-only hidden texture",
        "predictor_input_contract": "quantized composite RGB plus pure source-visible surface samples/mask and query coordinates",
        "hidden_rgb_passed_to_predictor": False, "seed": SEED,
        "texture_definition": "layer-specific sinusoidal periods 37 and 9 px plus seeded RGB grain sigma 4; 8-bit quantized",
        "methods": list(METHODS), "opencv": cv2.__version__, "numpy": np.__version__,
        "python": platform.python_version(), "fixture_script_sha256": sha256(Path(lab.__file__).resolve()),
        "diagnostic_script_sha256": sha256(Path(__file__).resolve()), "metrics": rows,
        "artifact_hashes": hashes,
    }
    (run_dir / "diagnostic_metrics.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    flat = []
    for row in rows:
        for band, stats in row["errors_by_distance"].items():
            flat.append({k: row[k] for k in ("layer", "layer_index", "disparity_px", "method")}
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
    output = run(args.output.resolve(), args.run_id)
    print(output); print(output / "diagnostic_metrics.json")


if __name__ == "__main__":
    main()
