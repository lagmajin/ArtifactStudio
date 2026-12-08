"""Oracle-metadata diagnostic for extrapolating hidden surface RGB."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import time
from pathlib import Path

import numpy as np
from PIL import Image

import parallax_lab as lab


METHODS = ("median", "nearest", "affine_huber")
RUN_ID = "rd10_hidden_surface_color"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fit_predictor(observed_rgb: np.ndarray, observed_mask: np.ndarray,
                  query_xy: np.ndarray, method: str) -> np.ndarray:
    """Predict from visible RGB and coordinates only; no withheld values enter."""
    yy, xx = np.nonzero(observed_mask)
    if len(xx) == 0:
        return np.zeros((len(query_xy), 3), dtype=np.float64)
    values = observed_rgb[yy, xx].astype(np.float64)
    if method == "median":
        return np.broadcast_to(np.median(values, axis=0), (len(query_xy), 3)).copy()
    if method == "nearest":
        points = np.column_stack((xx, yy)).astype(np.float64)
        # Bounded fixture sizes make this deterministic and dependency-free.
        result = np.empty((len(query_xy), 3), dtype=np.float64)
        for start in range(0, len(query_xy), 2048):
            query = query_xy[start:start + 2048].astype(np.float64)
            distance2 = ((query[:, None, :] - points[None, :, :]) ** 2).sum(axis=2)
            nearest = np.argmin(distance2, axis=1)
            result[start:start + len(query)] = values[nearest]
        return result
    if method != "affine_huber":
        raise ValueError(f"unknown method: {method}")
    # Normalize coordinates to keep the fixed ridge term scale-independent.
    design = np.column_stack((np.ones(len(xx)),
                              (xx - (lab.WIDTH - 1) / 2) / lab.WIDTH,
                              (yy - (lab.HEIGHT - 1) / 2) / lab.HEIGHT))
    query_design = np.column_stack((np.ones(len(query_xy)),
                                    (query_xy[:, 0] - (lab.WIDTH - 1) / 2) / lab.WIDTH,
                                    (query_xy[:, 1] - (lab.HEIGHT - 1) / 2) / lab.HEIGHT))
    weights = np.ones(len(xx), dtype=np.float64)
    coefficients = np.zeros((3, 3), dtype=np.float64)
    for _ in range(3):
        lhs = design.T @ (weights[:, None] * design)
        lhs[1:, 1:] += np.eye(2) * 1e-8
        coefficients = np.linalg.solve(lhs, design.T @ (weights[:, None] * values))
        residual = np.abs(values - design @ coefficients).mean(axis=1)
        weights = np.minimum(1.0, 8.0 / np.maximum(residual, 1e-12))
    return query_design @ coefficients


def distance_bands(observed: np.ndarray, query_xy: np.ndarray) -> np.ndarray:
    yy, xx = np.nonzero(observed)
    known = np.column_stack((xx, yy)).astype(np.float64)
    result = np.empty(len(query_xy), dtype=np.float64)
    for start in range(0, len(query_xy), 1024):
        query = query_xy[start:start + 1024].astype(np.float64)
        dist2 = ((query[:, None, :] - known[None, :, :]) ** 2).sum(axis=2)
        result[start:start + len(query)] = np.sqrt(dist2.min(axis=1))
    return result


def error_summary(prediction: np.ndarray, truth: np.ndarray) -> dict:
    error = prediction.astype(np.float64) - truth.astype(np.float64)
    absolute = np.abs(error)
    return {
        "pixels": int(len(truth)),
        "rgb_mae": float(absolute.mean()) if len(truth) else None,
        "rgb_p95": float(np.percentile(absolute, 95)) if len(truth) else None,
        "signed_bias_rgb": [float(v) for v in error.mean(axis=0)] if len(truth) else None,
    }


def run(output_root: Path, run_id: str) -> Path:
    run_dir = output_root / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    rows: list[dict] = []
    provenance: dict[str, dict] = {}
    started_all = time.perf_counter()
    for scene in lab.SCENES:
        source, _, raw_layers, _ = lab.make_scene(scene)
        source_u8 = np.rint(np.clip(source, 0, 255)).astype(np.uint8)
        source_visible = np.full((lab.HEIGHT, lab.WIDTH), -1, dtype=np.int16)
        for index, layer in enumerate(raw_layers):
            # Any nonzero nearer-layer alpha contaminates the composite RGB,
            # even where its coverage is below the 0.5 visibility convention.
            source_visible[layer["alpha"] > 0.0] = index
        scene_dir = run_dir / scene
        scene_dir.mkdir()
        for layer_index, layer in enumerate(raw_layers):
            known = ((source_visible == layer_index) &
                     (layer["alpha"] >= 254.0 / 255.0))
            if not known.any():
                continue
            observed_rgb = source_u8.astype(np.float64)
            for disparity in lab.DISPARITIES:
                dx = int(round(disparity * layer["depth"]))
                target_alpha = lab.shift_plane(layer["alpha"], dx, 0.0)
                target = target_alpha >= 254.0 / 255.0
                yy, xx = np.nonzero(target & ~known)
                if len(xx) == 0:
                    continue
                query_xy = np.column_stack((xx, yy))
                # Evaluator-only access begins below the prediction call.
                exact_layer_rgb = layer["rgb"].astype(np.float64)
                truth = lab.shift_plane(exact_layer_rgb, dx, 0.0)[yy, xx]
                bands = distance_bands(known, query_xy)
                for method in METHODS:
                    tick = time.perf_counter()
                    predicted = fit_predictor(observed_rgb, known, query_xy, method)
                    elapsed = time.perf_counter() - tick
                    prediction = np.clip(np.rint(predicted), 0, 255).astype(np.uint8)
                    exact = np.clip(np.rint(truth), 0, 255).astype(np.uint8)
                    suffix = f"dx_{disparity:+03d}"
                    card_dir = scene_dir / layer["name"] / suffix / method
                    card_dir.mkdir(parents=True, exist_ok=True)
                    # Store spatially aligned images on the target-visible hidden
                    # region bbox. Outside the queried mask is neutral gray.
                    x0, x1 = int(xx.min()), int(xx.max()) + 1
                    y0, y1 = int(yy.min()), int(yy.max()) + 1
                    roi_shape = (y1 - y0, x1 - x0, 3)
                    pred_roi = np.full(roi_shape, 64, dtype=np.uint8)
                    target_roi = np.full(roi_shape, 64, dtype=np.uint8)
                    pred_roi[yy - y0, xx - x0] = prediction
                    target_roi[yy - y0, xx - x0] = exact
                    Image.fromarray(pred_roi, "RGB").save(card_dir / "prediction_roi.png")
                    Image.fromarray(target_roi, "RGB").save(card_dir / "withheld_target_roi.png")
                    summaries = {"all": error_summary(prediction, exact)}
                    for band_name, selected in (
                        ("0_to_2px", bands <= 2),
                        ("over_2_to_8px", (bands > 2) & (bands <= 8)),
                        ("over_8px", bands > 8),
                    ):
                        summaries[band_name] = error_summary(prediction[selected], exact[selected])
                    rows.append({
                        "scene": scene, "layer": layer["name"], "layer_index": layer_index,
                        "disparity_px": disparity, "method": method,
                        "fully_occluded_or_out_of_frame_pixels": int(len(xx)),
                        "elapsed_seconds": elapsed, "errors_by_distance": summaries,
                        "surface_color_variation": float(layer["rgb"].std()),
                        "hidden_region_bbox_xyxy": [x0, y0, x1, y1],
                    })
                    provenance[f"{scene}/{layer['name']}/{suffix}/{method}"] = {
                        "prediction_sha256": sha256(card_dir / "prediction_roi.png"),
                        "withheld_target_sha256": sha256(card_dir / "withheld_target_roi.png"),
                    }
    manifest = {
        "run_id": run_id, "diagnostic_only": True,
        "oracle_advantage": "exact per-surface matte, depth, source-visible layer identity, and evaluator-only hidden RGB",
        "predictor_input_contract": "quantized source composite RGB, source-visible opaque-known mask excluding every nonzero nearer-layer alpha, query pixel coordinates",
        "predictor_hidden_rgb_input": False,
        "methods": list(METHODS), "fixed_irls": {"iterations": 3, "huber_delta_code_values": 8.0},
        "seed": lab.SEED, "python": platform.python_version(), "numpy": np.__version__,
        "fixture_script_sha256": sha256(Path(lab.__file__).resolve()),
        "diagnostic_script_sha256": sha256(Path(__file__).resolve()),
        "elapsed_seconds": time.perf_counter() - started_all,
        "metrics": rows, "artifact_hashes": provenance,
    }
    (run_dir / "diagnostic_metrics.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    import csv

    flat_rows = []
    for row in rows:
        for band, stats in row["errors_by_distance"].items():
            flat_rows.append({k: row[k] for k in ("scene", "layer", "layer_index", "disparity_px", "method")}
                             | {"distance_band": band, **stats})
    with (run_dir / "metrics.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(flat_rows[0].keys()))
        writer.writeheader()
        writer.writerows(flat_rows)
    return run_dir


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path,
                        default=Path(__file__).resolve().parent / "captures")
    parser.add_argument("--run-id", default=RUN_ID)
    args = parser.parse_args()
    path = run(args.output.resolve(), args.run_id)
    print(path)
    print(path / "diagnostic_metrics.json")


if __name__ == "__main__":
    main()
