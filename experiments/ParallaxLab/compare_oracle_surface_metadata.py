"""Diagnostic upper-bound with oracle per-surface mattes/depth, but no hidden RGB."""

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
from compare_surface_candidates import nearest_values, reconstruct_plate


METHODS = {"meta_nearest": ("nearest", 0), "meta_telea_r16": ("telea", 16)}
RUN_ID = "rd9_oracle_surface_metadata"
BASELINE_ID = "rd4_8bit_contract_baseline"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_rgb(path: Path, image: np.ndarray) -> None:
    Image.fromarray(np.clip(np.rint(image), 0, 255).astype(np.uint8), "RGB").save(path)


def read_rgb(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB"), dtype=np.uint8)


def read_l(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("L"), dtype=np.uint8)


def build_surface_textures(source: np.ndarray, surface_meta: list[dict], method: str,
                           radius: int) -> tuple[np.ndarray, list[dict]]:
    """Use exact mattes/depth metadata; infer all RGB only from visible source."""
    union = np.maximum.reduce([s["alpha"] for s in surface_meta])
    plate = reconstruct_plate(source, union, method, radius)
    source_f = source.astype(np.float32)
    plate_f = plate.astype(np.float32)
    source_visible = np.full(source.shape[:2], -1, dtype=np.int16)
    for index, surface in enumerate(surface_meta):
        source_visible[surface["alpha"] > 0.5] = index

    recovered = []
    for index, surface in enumerate(surface_meta):
        alpha = surface["alpha"].astype(np.float32)
        visible = source_visible == index
        known = visible & (alpha > 0)
        estimated_fg = np.zeros_like(source_f)
        if np.any(known):
            a = np.maximum(alpha[known, None], 1.0 / 255.0)
            estimated_fg[known] = np.clip(
                (source_f[known] - (1.0 - alpha[known, None]) * plate_f[known]) / a,
                0.0, 255.0)
        # Extend observed color across the canvas before either nearest fill or
        # Telea repair, keeping zero-filled pixels outside the matte out of the
        # inpainting neighborhood.
        seed = nearest_values(estimated_fg, known, np.ones_like(known, dtype=bool)).reshape(source.shape)
        hidden = (alpha > 0) & ~known
        if method == "nearest":
            texture = seed
        else:
            texture = seed.copy()
            texture = cv2.inpaint(texture.astype(np.uint8), hidden.astype(np.uint8) * 255,
                                  float(radius), cv2.INPAINT_TELEA)
            texture[known] = estimated_fg[known]
        recovered.append({
            "name": surface["name"], "alpha": alpha,
            "depth": float(surface["depth"]), "rgb": texture.astype(np.float32),
            "hidden_rgb_pixels": int(hidden.sum()),
        })
    return plate.astype(np.float32), recovered


def render_surface_diagnostic(source: np.ndarray, surface_meta: list[dict],
                              disparity: int, method: str, radius: int) -> tuple[np.ndarray, dict]:
    if disparity == 0:
        return source.copy(), {"plate": source.copy(), "surfaces": []}
    plate, surfaces = build_surface_textures(source, surface_meta, method, radius)
    out = plate.copy()
    target_alpha = np.zeros(source.shape[:2], dtype=np.float32)
    hidden_rgb_pixels = 0
    for surface in surfaces:  # fixture order is back-to-front
        dx = int(round(disparity * surface["depth"]))
        alpha = lab.shift_plane(surface["alpha"], dx, 0.0)
        rgb = lab.shift_plane(surface["rgb"], dx, 0.0)
        out = rgb * alpha[..., None] + out * (1.0 - alpha[..., None])
        target_alpha = alpha + target_alpha * (1.0 - alpha)
        hidden_rgb_pixels += surface["hidden_rgb_pixels"]
    return out, {"plate": plate, "surfaces": surfaces,
                 "target_alpha": target_alpha,
                 "hidden_rgb_pixels": hidden_rgb_pixels}


def run(captures: Path, run_id: str) -> Path:
    baseline = captures / BASELINE_ID
    run_dir = captures / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    script = Path(__file__).resolve()
    baseline_metrics = json.loads((baseline / "metrics.json").read_text(encoding="utf-8"))["metrics"]
    baseline_by_key = {(r["scene"], r["disparity_px"]): r for r in baseline_metrics}
    manifest = {
        "run_id": run_id, "diagnostic_only": True,
        "oracle_advantage": "exact per-surface alpha and depth including occluded extent",
        "candidate_renderer_hidden_rgb_input": False,
        "candidate_renderer_input_contract": "source RGB plus per-surface alpha/depth; no per-surface RGB",
        "script_sha256": sha256(script),
        "fixture_script_sha256": sha256(Path(lab.__file__).resolve()),
        "python": platform.python_version(), "numpy": np.__version__,
        "opencv": cv2.__version__, "pillow": PIL.__version__,
        "methods": {name: {"fill": method, "radius_px": radius}
                    for name, (method, radius) in METHODS.items()},
        "metrics": [],
    }
    for scene in lab.SCENES:
        source, _, raw_layers, _ = lab.make_scene(scene)
        source_u8 = np.rint(np.clip(source, 0, 255)).astype(np.uint8)
        # Deliberately strip the fixture RGB arrays before candidate rendering.
        surface_meta = [{"name": layer["name"], "depth": layer["depth"],
                         "alpha": layer["alpha"].copy()} for layer in raw_layers]
        for name, (method, radius) in METHODS.items():
            out_dir = run_dir / name / scene
            out_dir.mkdir(parents=True)
            for disparity in lab.DISPARITIES:
                started = time.perf_counter()
                output, diag = render_surface_diagnostic(
                    source_u8, surface_meta, disparity, method, radius)
                elapsed = time.perf_counter() - started
                suffix = f"dx_{disparity:+03d}"
                save_rgb(out_dir / f"surface_{suffix}.png", output)
                # Evaluator-only target assets are loaded after the renderer returns.
                scene_capture = baseline / scene
                oracle = read_rgb(scene_capture / f"oracle_{suffix}.png").astype(np.float32)
                oracle_fg = read_l(scene_capture / f"oracle_foreground_{suffix}.png") > 0
                disocc = read_l(scene_capture / f"oracle_disocclusion_{suffix}.png") > 0
                nofill = baseline_by_key[(scene, disparity)]
                pred_fg = diag.get("target_alpha", np.zeros(source.shape[:2])) > 0.5
                item = lab.metrics(output.astype(np.float32), np.ones_like(pred_fg), oracle,
                                   disocc, oracle_fg, pred_fg, scene)
                item.update({
                    "candidate": name, "scene": scene, "disparity_px": disparity,
                    "elapsed_seconds": elapsed,
                    "identity_output_equal": bool(np.array_equal(output, source_u8)) if disparity == 0 else None,
                    "all_rgb_mae_improved_over_nofill": (
                        item["rgb_error_all_visible"]["rgb_mae"] < nofill["rgb_error_all_visible"]["rgb_mae"]
                        if disparity else None),
                    "hidden_surface_rgb_pixels_estimated": diag.get("hidden_rgb_pixels", 0),
                })
                manifest["metrics"].append(item)
            # Save the recovered background plate and surface hidden-RGB masks for audit.
            if method == "telea":
                _, diag = render_surface_diagnostic(source_u8, surface_meta, 16, method, radius)
                save_rgb(out_dir / "estimated_background_plate.png", diag["plate"])
                for surface in diag["surfaces"]:
                    save_rgb(out_dir / f"estimated_{surface['name']}_rgb.png", surface["rgb"])

    manifest["summary"] = {}
    for name in METHODS:
        rows = [r for r in manifest["metrics"] if r["candidate"] == name]
        nonzero = [r for r in rows if r["disparity_px"] != 0]
        manifest["summary"][name] = {
            "identity_exact": all(r["identity_output_equal"] for r in rows if r["disparity_px"] == 0),
            "full_mae_improved_pairs": sum(bool(r["all_rgb_mae_improved_over_nofill"]) for r in nonzero),
            "foreground_iou_mean": float(np.mean([r["foreground_intersection_over_union"] for r in nonzero])),
            "disocclusion_mae_mean": float(np.mean([
                r["rgb_error_disocclusion"]["rgb_mae"] for r in nonzero
                if r["rgb_error_disocclusion"]["rgb_mae"] is not None])),
            "mean_hidden_surface_rgb_pixels_estimated": float(np.mean([
                r["hidden_surface_rgb_pixels_estimated"] for r in nonzero])),
            "render_elapsed_seconds": sum(r["elapsed_seconds"] for r in rows),
        }
    (run_dir / "diagnostic_metrics.json").write_text(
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
    print(path / "diagnostic_metrics.json")


if __name__ == "__main__":
    main()
