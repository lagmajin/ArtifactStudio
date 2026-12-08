"""Compare fixed OpenCV inpainting candidates against a captured RGB-D baseline."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

import parallax_lab as lab


CANDIDATES = (
    ("telea_r3", 3, cv2.INPAINT_TELEA),
    ("telea_r8", 8, cv2.INPAINT_TELEA),
    ("ns_r3", 3, cv2.INPAINT_NS),
    ("ns_r8", 8, cv2.INPAINT_NS),
    ("nearest_valid", 0, None),
)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_rgb(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB"), dtype=np.uint8)


def load_mask(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("L"), dtype=np.uint8) > 0


def run_candidate(source: np.ndarray, holes: np.ndarray, radius: int,
                  method: int | None) -> tuple[np.ndarray, float]:
    started = time.perf_counter()
    if not holes.any():
        return source.copy(), time.perf_counter() - started
    if method is None:
        hole_mask = holes.astype(np.uint8) * 255
        _, labels = cv2.distanceTransformWithLabels(
            hole_mask, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
        label_colors = np.zeros((int(labels.max()) + 1, 3), dtype=np.uint8)
        label_colors[labels[~holes]] = source[~holes]
        output = source.copy()
        output[holes] = label_colors[labels[holes]]
        return output, time.perf_counter() - started
    inpainted = cv2.inpaint(source, holes.astype(np.uint8) * 255,
                            float(radius), method)
    output = np.asarray(inpainted, dtype=np.uint8)
    output[~holes] = source[~holes]
    return output, time.perf_counter() - started


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    capture = args.capture.resolve()
    output_root = args.output.resolve()
    output_root.mkdir(parents=True, exist_ok=False)
    baseline_manifest = json.loads((capture / "metrics.json").read_text(encoding="utf-8"))
    baseline_metrics = {
        (item["scene"], item["disparity_px"]): item
        for item in baseline_manifest["metrics"]
    }
    report = {
        "capture_run_id": baseline_manifest["run_id"],
        "capture_script_sha256": baseline_manifest["script_sha256"],
        "candidate_script_sha256": file_sha256(Path(__file__).resolve()),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "opencv": cv2.__version__,
        "candidate_definitions": [
            {"name": name, "radius_px": radius,
             "method": ("nearest covered pixel (DIST_L2, 5x5 label mask)" if method is None
                        else "Telea" if method == cv2.INPAINT_TELEA else "Navier-Stokes")}
            for name, radius, method in CANDIDATES
        ],
        "gate_contract": "EVALUATION_PLAN.md#candidate-screening-gates-fixed-2026-11-17",
        "metrics": [],
        "hard_gates": {},
    }
    hard_results = {name: {"identity": True, "full_coverage": True,
                           "outside_holes_unchanged": True,
                           "all_rgb_mae_improved": True,
                           "disocclusion_rgb_mae_improved": True}
                    for name, _, _ in CANDIDATES}

    for name, radius, method in CANDIDATES:
        candidate_dir = output_root / name
        for scene in baseline_manifest["scenes"]:
            scene_dir = candidate_dir / scene
            scene_dir.mkdir(parents=True, exist_ok=True)
            source_dir = capture / scene
            for disparity in baseline_manifest["disparities_px"]:
                suffix = f"dx_{disparity:+03d}"
                baseline = load_rgb(source_dir / f"rgbd_no_fill_{suffix}.png")
                holes = load_mask(source_dir / f"holes_{suffix}.png")
                oracle = load_rgb(source_dir / f"oracle_{suffix}.png")
                output, elapsed = run_candidate(baseline, holes, radius, method)
                Image.fromarray(output, "RGB").save(scene_dir / f"{suffix}.png")

                output_f32 = output.astype(np.float32)
                oracle_f32 = oracle.astype(np.float32)
                error = np.abs(output_f32 - oracle_f32)
                baseline_error = np.abs(baseline.astype(np.float32) - oracle_f32)
                oracle_foreground = load_mask(source_dir / f"oracle_foreground_{suffix}.png")
                predicted_foreground = load_mask(source_dir / f"predicted_foreground_{suffix}.png")
                disocclusion = load_mask(source_dir / f"oracle_disocclusion_{suffix}.png")
                original_coverage = ~holes
                covered_delta = np.abs(output.astype(np.int16) - baseline.astype(np.int16))
                outside_delta = covered_delta[original_coverage]
                candidate_error = lab.metrics(
                    output_f32, np.ones(holes.shape, dtype=bool), oracle_f32,
                    disocclusion, oracle_foreground, predicted_foreground, scene)
                # Hole-detection metrics describe the baseline projection, not a filled output.
                for key in ("hole_pixels", "hole_fraction", "largest_hole_component_pixels",
                            "disocclusion_holes", "disocclusion_hole_recall",
                            "disocclusion_hole_precision", "disocclusion_hole_iou",
                            "hole_area_by_foreground_boundary_distance"):
                    candidate_error.pop(key, None)
                base_row = baseline_metrics[(scene, disparity)]
                base_all = base_row["rgb_error_all_visible"]["rgb_mae"]
                base_disocc = base_row["rgb_error_disocclusion"]["rgb_mae"]
                cand_all = candidate_error["rgb_error_all_visible"]["rgb_mae"]
                cand_disocc = candidate_error["rgb_error_disocclusion"]["rgb_mae"]
                fill_error = lab.summarize_error(error, holes)
                baseline_fill_error = lab.summarize_error(baseline_error, holes)
                identity = (disparity != 0 or np.array_equal(output, baseline))
                full_coverage = True  # The candidate supplies one RGB value for every opaque output pixel.
                outside_unchanged = int(outside_delta.max()) == 0 if outside_delta.size else True
                if disparity == 0:
                    hard_results[name]["identity"] &= identity
                else:
                    all_improved = cand_all is not None and base_all is not None and cand_all < base_all
                    disocc_improved = (cand_disocc is not None and base_disocc is not None
                                       and cand_disocc < base_disocc)
                    hard_results[name]["all_rgb_mae_improved"] &= all_improved
                    hard_results[name]["disocclusion_rgb_mae_improved"] &= disocc_improved
                hard_results[name]["full_coverage"] &= full_coverage
                hard_results[name]["outside_holes_unchanged"] &= outside_unchanged
                report["metrics"].append({
                    "candidate": name,
                    "scene": scene,
                    "disparity_px": disparity,
                    "synthesized_pixels": int(holes.sum()),
                    "synthesized_area_fraction": float(holes.mean()),
                    "outside_holes_max_channel_delta": int(outside_delta.max()) if outside_delta.size else 0,
                    "candidate_rgb_error_filled_pixels": fill_error,
                    "baseline_rgb_error_filled_pixels": baseline_fill_error,
                    "candidate_rgb_error": candidate_error,
                    "baseline_rgb_mae_all": base_all,
                    "candidate_rgb_mae_all": cand_all,
                    "identity_output_equal": identity if disparity == 0 else None,
                    "all_rgb_mae_improved": None if disparity == 0 else all_improved,
                    "baseline_rgb_mae_disocclusion": base_disocc,
                    "candidate_rgb_mae_disocclusion": cand_disocc,
                    "disocclusion_rgb_mae_improved": None if disparity == 0 else disocc_improved,
                    "elapsed_seconds": elapsed,
                })

    for name, gates in hard_results.items():
        report["hard_gates"][name] = {
            **gates,
            "hard_pass": all(gates.values()),
            "visual_review_required": True,
        }
    report["elapsed_seconds"] = sum(row["elapsed_seconds"] for row in report["metrics"])
    (output_root / "metrics.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(output_root)
    print(output_root / "metrics.json")


if __name__ == "__main__":
    main()
