"""Screen preregistered foreground/background surface-separation candidates."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import time
from pathlib import Path

import cv2
import numpy as np
import PIL
from PIL import Image

import parallax_lab as lab


METHODS = {
    "nearest_plate": ("nearest", 0),
    "telea_r16": ("telea", 16),
    "telea_r32": ("telea", 32),
    "ns_r16": ("ns", 16),
    "ns_r32": ("ns", 32),
}
BASELINE_ID = "rd4_8bit_contract_baseline"
RUN_ID = "rd7_surface_separation"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_rgb(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB"), dtype=np.uint8)


def read_l(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("L"), dtype=np.uint8)


def save_rgb(path: Path, image: np.ndarray) -> None:
    Image.fromarray(np.clip(np.rint(image), 0, 255).astype(np.uint8), "RGB").save(path)


def save_l(path: Path, image: np.ndarray) -> None:
    Image.fromarray(np.clip(np.rint(image), 0, 255).astype(np.uint8), "L").save(path)


def nearest_values(values: np.ndarray, known: np.ndarray, query: np.ndarray) -> np.ndarray:
    """Copy values from the nearest known pixel using OpenCV per-pixel labels."""
    source = (~known).astype(np.uint8) * 255
    _, labels = cv2.distanceTransformWithLabels(
        source, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    known_labels = labels[known]
    known_values = values[known]
    unique, first = np.unique(known_labels, return_index=True)
    lookup = np.zeros((int(labels.max()) + 1,) + values.shape[2:], dtype=values.dtype)
    lookup[unique] = known_values[first]
    return lookup[labels[query]]


def reconstruct_plate(source: np.ndarray, matte: np.ndarray,
                      method: str, radius: int) -> np.ndarray:
    hole = matte > 0
    if method == "nearest":
        fill = nearest_values(source, ~hole, hole)
        plate = source.copy()
        plate[hole] = fill
    else:
        flag = cv2.INPAINT_TELEA if method == "telea" else cv2.INPAINT_NS
        plate = cv2.inpaint(source, hole.astype(np.uint8) * 255,
                            float(radius), flag)
        plate[~hole] = source[~hole]
    return plate


def extend_depth(depth: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    known = alpha >= 128
    query = alpha > 0
    extended = depth.copy()
    extended[query] = nearest_values(depth[..., None], known, query).reshape(-1)
    return extended


def separate_and_render(source: np.ndarray, alpha_u8: np.ndarray,
                        depth_u8: np.ndarray, disparity: int,
                        method: str, radius: int) -> tuple[np.ndarray, dict]:
    if disparity == 0:
        return source.copy(), {
            "plate": source.copy(), "alpha": alpha_u8.copy(),
            "synthesized_mask": alpha_u8 > 0,
            "rendered_alpha": alpha_u8.copy(),
        }

    alpha = alpha_u8.astype(np.float32) / 255.0
    plate = reconstruct_plate(source, alpha_u8, method, radius)
    plate_f = plate.astype(np.float32)
    source_f = source.astype(np.float32)
    foreground = source_f.copy()
    visible_alpha = alpha > (1.0 / 255.0)
    denom = np.maximum(alpha[visible_alpha, None], 1.0 / 255.0)
    foreground[visible_alpha] = np.clip(
        (source_f[visible_alpha] - (1.0 - alpha[visible_alpha, None]) *
         plate_f[visible_alpha]) / denom, 0.0, 255.0)

    depth = extend_depth(depth_u8, alpha_u8).astype(np.float32) / 255.0
    yy, xx = np.mgrid[0:source.shape[0], 0:source.shape[1]]
    tx = xx + np.rint(disparity * depth).astype(np.int32)
    valid = (alpha_u8 > 0) & (tx >= 0) & (tx < source.shape[1])
    src_idx = np.flatnonzero(valid.ravel())
    targets = (yy * source.shape[1] + tx).ravel()[src_idx]
    z = depth.ravel()[src_idx]
    order = np.lexsort((-z, targets))
    ordered_targets = targets[order]
    first = np.r_[True, ordered_targets[1:] != ordered_targets[:-1]]
    chosen = src_idx[order[first]]
    chosen_targets = targets[order[first]]

    out = plate_f.reshape(-1, 3).copy()
    out_alpha = np.zeros(source.shape[:2], dtype=np.float32)
    fg_rgb = foreground.reshape(-1, 3)
    fg_alpha = alpha.ravel()
    out_flat = out.reshape(-1, 3)
    out_alpha_flat = out_alpha.ravel()
    a = fg_alpha[chosen]
    out_flat[chosen_targets] = fg_rgb[chosen] * a[:, None] + \
        out_flat[chosen_targets] * (1.0 - a[:, None])
    out_alpha_flat[chosen_targets] = a
    synthesized = alpha_u8 > 0
    return out.reshape(source.shape), {
        "plate": plate, "alpha": alpha_u8.copy(),
        "synthesized_mask": synthesized,
        "rendered_alpha": np.rint(out_alpha * 255).astype(np.uint8),
    }


def run(captures: Path, run_id: str) -> Path:
    script_path = Path(__file__).resolve()
    baseline = captures / BASELINE_ID
    run_dir = captures / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    manifest = {
        "run_id": run_id,
        "baseline_run_id": BASELINE_ID,
        "candidate_script_sha256": sha256(script_path),
        "baseline_script_sha256": json.loads(
            (baseline / "metrics.json").read_text(encoding="utf-8"))["script_sha256"],
        "python": platform.python_version(), "numpy": np.__version__,
        "opencv": cv2.__version__, "pillow": PIL.__version__,
        "candidates": {name: {"method": method, "radius_px": radius}
                       for name, (method, radius) in METHODS.items()},
        "candidate_input_contract": ["source.png", "source_foreground_alpha.png", "depth.png"],
        "forbidden_candidate_inputs": ["background.png", "layer_*.png", "oracle_*.png"],
        "metrics": [],
    }
    baseline_metrics = json.loads((baseline / "metrics.json").read_text(encoding="utf-8"))["metrics"]
    by_key = {(m["scene"], m["disparity_px"]): m for m in baseline_metrics}
    for scene in lab.SCENES:
        source_dir = baseline / scene
        source = read_rgb(source_dir / "source.png")
        alpha = read_l(source_dir / "source_foreground_alpha.png")
        depth = read_l(source_dir / "depth.png")
        for name, (method, radius) in METHODS.items():
            method_dir = run_dir / name / scene
            method_dir.mkdir(parents=True)
            for disparity in lab.DISPARITIES:
                started = time.perf_counter()
                output, layers = separate_and_render(
                    source, alpha, depth, disparity, method, radius)
                elapsed = time.perf_counter() - started
                suffix = f"dx_{disparity:+03d}"
                save_rgb(method_dir / f"surface_{suffix}.png", output)
                # Evaluator reads oracle artifacts only after candidate output is produced.
                oracle = read_rgb(source_dir / f"oracle_{suffix}.png").astype(np.float32)
                oracle_fg = read_l(source_dir / f"oracle_foreground_{suffix}.png") > 0
                disocc = read_l(source_dir / f"oracle_disocclusion_{suffix}.png") > 0
                nofill = by_key[(scene, disparity)]
                foreground = layers["rendered_alpha"] > 127
                item = lab.metrics(output.astype(np.float32), np.ones_like(foreground),
                                   oracle, disocc, oracle_fg, foreground, scene)
                error = np.abs(output.astype(np.float32) - oracle)
                fill_mask = layers["synthesized_mask"]
                item.update({
                    "candidate": name, "scene": scene,
                    "disparity_px": disparity, "elapsed_seconds": elapsed,
                    "identity_output_equal": bool(np.array_equal(output, source)) if disparity == 0 else None,
                    "all_rgb_mae_improved": (
                        item["rgb_error_all_visible"]["rgb_mae"] < nofill["rgb_error_all_visible"]["rgb_mae"]
                        if disparity else None),
                    "disocclusion_rgb_mae_improved": (
                        item["rgb_error_disocclusion"]["rgb_mae"] < nofill["rgb_error_disocclusion"]["rgb_mae"]
                        if disocc.any() else None),
                    "synthesized_plate_pixels": int(fill_mask.sum()),
                    "synthesized_plate_fraction": float(fill_mask.mean()),
                    "synthesized_plate_rgb_mae": float(error[fill_mask].mean()) if fill_mask.any() else None,
                })
                manifest["metrics"].append(item)
        # Save one diagnostic decomposition per scene/candidate at maximum positive shift.
        _, layers = separate_and_render(source, alpha, depth, 16, method, radius)
        save_rgb(method_dir / "estimated_background_plate.png", layers["plate"])
        save_l(method_dir / "synthesized_plate_mask.png",
               layers["synthesized_mask"].astype(np.uint8) * 255)

    for name in METHODS:
        rows = [m for m in manifest["metrics"] if m["candidate"] == name]
        nonzero = [m for m in rows if m["disparity_px"] != 0]
        checks = {
            "identity": all(m["identity_output_equal"] for m in rows if m["disparity_px"] == 0),
            "full_coverage_and_finite": all(
                m["coverage_pixels"] == lab.WIDTH * lab.HEIGHT and
                np.isfinite(m["rgb_error_all_visible"]["rgb_mae"]) for m in rows),
            "all_rgb_mae_improved": all(m["all_rgb_mae_improved"] for m in nonzero),
            "disocclusion_rgb_mae_improved": all(
                m["disocclusion_rgb_mae_improved"] for m in nonzero),
            "foreground_iou_no_worse_than_nofill": all(
                m["foreground_intersection_over_union"] >=
                by_key[(m["scene"], m["disparity_px"])] ["foreground_intersection_over_union"]
                for m in nonzero),
            "edge_precision_recall_no_worse_than_nofill": all(
                m["edge_match_within_1px_precision"] >= by_key[(m["scene"], m["disparity_px"])]
                ["edge_match_within_1px_precision"] and
                m["edge_match_within_1px_recall"] >= by_key[(m["scene"], m["disparity_px"])]
                ["edge_match_within_1px_recall"] for m in nonzero),
        }
        manifest.setdefault("hard_gates", {})[name] = {
            **checks, "hard_pass": all(checks.values()), "visual_review_required": True}
    manifest["elapsed_seconds"] = sum(m["elapsed_seconds"] for m in manifest["metrics"])
    (run_dir / "metrics.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return run_dir


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--captures", type=Path,
                        default=Path(__file__).resolve().parent / "captures")
    parser.add_argument("--run-id", default=RUN_ID)
    args = parser.parse_args()
    path = run(args.captures, args.run_id)
    print(path)
    print(path / "metrics.json")


if __name__ == "__main__":
    main()
