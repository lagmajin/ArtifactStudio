"""P4.7 source-only identifiability audit for the stacked-shapes fixture."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
from pathlib import Path

import numpy as np
from PIL import Image

import parallax_lab as lab

RUN_ID = "rd15_surface_identifiability"
DISPARITIES = (-16, -8, 8, 16)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_l(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("L"), dtype=np.uint8)


def save_l(path: Path, array: np.ndarray) -> None:
    Image.fromarray(array.astype(np.uint8), "L").save(path)


def exact_stack(depths: tuple[float, ...], disparity: int,
                layers: list[dict]) -> tuple[np.ndarray, np.ndarray]:
    rgb = np.rint(np.clip(lab.background_for(3), 0, 255)).astype(np.float32)
    owner = np.full((lab.HEIGHT, lab.WIDTH), -1, dtype=np.int16)
    # Layer list order is back-to-front; depth is supplied per surface.
    moved = []
    for surface_id, (layer, depth) in enumerate(zip(layers, depths)):
        dx = int(round(disparity * depth))
        moved.append((surface_id, depth,
                      lab.shift_plane(layer["alpha"], dx, 0.0),
                      lab.shift_plane(layer["rgb"], dx, 0.0)))
    moved.sort(key=lambda item: item[1])
    for surface_id, _depth, alpha, color in moved:
        rgb = color * alpha[..., None] + rgb * (1.0 - alpha[..., None])
        owner[alpha > 0.5] = surface_id
    return np.rint(np.clip(rgb, 0, 255)).astype(np.uint8), owner


def visible_depth_map(layers: list[dict]) -> np.ndarray:
    depth = np.full((lab.HEIGHT, lab.WIDTH), 0.12, dtype=np.float32)
    for layer in layers:
        depth[layer["alpha"] > 0.5] = layer["depth"]
    return np.rint(np.clip(depth, 0, 1) * 255).astype(np.uint8)


def run(output_root: Path, run_id: str) -> Path:
    output = output_root / run_id
    output.mkdir(parents=True, exist_ok=False)
    source_dir = output / "candidate_inputs"
    eval_dir = output / "evaluator_only"
    source_dir.mkdir(); eval_dir.mkdir()

    generated_source, _generated_depth, layers, _background = lab.make_scene("stacked_shapes")
    baseline_dir = Path(__file__).resolve().parent / "captures" / "rd4_8bit_contract_baseline" / "stacked_shapes"
    source_path = baseline_dir / "source.png"
    alpha_path = baseline_dir / "source_foreground_alpha.png"
    depth_path = baseline_dir / "depth.png"
    source = np.asarray(Image.open(source_path).convert("RGB"), dtype=np.uint8)
    alpha_u8 = load_l(alpha_path)
    depth_u8 = load_l(depth_path)
    if not np.array_equal(source, np.rint(generated_source).astype(np.uint8)):
        raise RuntimeError("baseline source does not match fixed fixture")

    # These are the only observation artifacts: no surface IDs or hidden layer data.
    Image.fromarray(source, "RGB").save(source_dir / "source.png")
    save_l(source_dir / "source_foreground_alpha.png", alpha_u8)
    save_l(source_dir / "depth.png", depth_u8)

    source_top = np.full((lab.HEIGHT, lab.WIDTH), -1, dtype=np.int16)
    source_top_coverage = np.zeros((lab.HEIGHT, lab.WIDTH), dtype=np.float32)
    for index, layer in enumerate(layers):
        source_top[layer["alpha"] > 0.0] = index
        source_top_coverage[layer["alpha"] > 0.0] = layer["alpha"][layer["alpha"] > 0.0]
    opaque_support = [((source_top == index) & (layer["alpha"] >= 254.0 / 255.0))
                      for index, layer in enumerate(layers)]
    depth_levels = np.rint(np.asarray([layer["depth"] for layer in layers]) * 255).astype(int)
    interior = alpha_u8 >= 254
    alpha_mixed = (alpha_u8 > 0) & (alpha_u8 < 254)
    source_top_visible = source_top >= 0
    depth_code_matches_top_surface = np.zeros_like(source_top_visible)
    for index, layer in enumerate(layers):
        code = int(round(layer["depth"] * 255))
        depth_code_matches_top_surface |= (source_top == index) & (depth_u8 == code)
    # A same-depth identity boundary occurs between adjacent opaque source pixels
    # assigned to different exact surfaces but sharing the stored depth code.
    same_depth_identity_edges = 0
    total_identity_edges = 0
    both_half_or_greater_edges = 0
    both_half_or_greater_same_depth_edges = 0
    either_below_half_edges = 0
    either_below_half_same_depth_edges = 0
    for dy, dx in ((0, 1), (1, 0)):
        a = source_top[:lab.HEIGHT-dy or None, :lab.WIDTH-dx or None]
        b = source_top[dy:, dx:]
        valid = (a >= 0) & (b >= 0) & (a != b)
        total_identity_edges += int(valid.sum())
        d_a = depth_u8[:lab.HEIGHT-dy or None, :lab.WIDTH-dx or None]
        d_b = depth_u8[dy:, dx:]
        same_depth = valid & (d_a == d_b)
        same_depth_identity_edges += int(same_depth.sum())
        c_a = source_top_coverage[:lab.HEIGHT-dy or None, :lab.WIDTH-dx or None]
        c_b = source_top_coverage[dy:, dx:]
        both_half = valid & (c_a >= 0.5) & (c_b >= 0.5)
        either_low = valid & ~((c_a >= 0.5) & (c_b >= 0.5))
        both_half_or_greater_edges += int(both_half.sum())
        both_half_or_greater_same_depth_edges += int((both_half & (d_a == d_b)).sum())
        either_below_half_edges += int(either_low.sum())
        either_below_half_same_depth_edges += int((either_low & (d_a == d_b)).sum())

    # Fully occluded opaque support is absent from source-visible opaque pixels.
    fully_hidden_support = []
    for index, layer in enumerate(layers):
        nearer_visible = source_top > index
        fully_hidden_support.append((layer["alpha"] >= 254.0 / 255.0) & nearer_visible)

    source_only_hashes = {p.name: sha256(p) for p in sorted(source_dir.iterdir())}
    if len(set(source_only_hashes.values())) != 3:
        raise RuntimeError("unexpected duplicate source-input artifacts")

    pair_metrics = []
    counterfactual_viable = False
    counterfactual_reason = "not attempted"
    if fully_hidden_support[0].any() and fully_hidden_support[1].any():
        # Evaluator-only counterfactual attempt: keep each surface's RGB, alpha,
        # and geometry fixed, but swap the two rear depth labels. The saved
        # candidate depth map is regenerated from visible top-surface depth and
        # the required byte-identity check decides whether it is scoreable.
        truth_depth = tuple(float(layer["depth"]) for layer in layers)
        cf_depths_by_surface = (truth_depth[1], truth_depth[0], truth_depth[2])
        _cf_source_f, _cf_depth_f, cf_layers_render, _ = lab.make_scene("stacked_shapes")
        # Apply the changed depth labels only to the evaluator's per-surface
        # records. Source RGB is depth independent, so the composite stays fixed.
        for index, layer in enumerate(cf_layers_render):
            layer["depth"] = cf_depths_by_surface[index]
        cf_source_u8 = np.rint(np.clip(lab.composite(
            np.rint(lab.background_for(3)), cf_layers_render), 0, 255)).astype(np.uint8)
        cf_depth_map = visible_depth_map(cf_layers_render)
        hidden_union = fully_hidden_support[0] | fully_hidden_support[1]
        source_rgb_equal = np.array_equal(source, cf_source_u8)
        source_alpha_equal = np.array_equal(alpha_u8, load_l(source_dir / "source_foreground_alpha.png"))
        source_depth_equal = np.array_equal(depth_u8, cf_depth_map)
        counterfactual_viable = source_rgb_equal and source_alpha_equal and source_depth_equal
        counterfactual_reason = ("all allowed input images are byte-identical" if counterfactual_viable
                                 else f"input mismatch: rgb={source_rgb_equal}, alpha={source_alpha_equal}, depth={source_depth_equal}")
        # Replay source composite and verify counterfactual is exact source-identical.
        source_replay = np.rint(np.clip(lab.composite(
            np.rint(lab.background_for(3)), layers), 0, 255)).astype(np.uint8)
        if not np.array_equal(source, source_replay):
            raise RuntimeError("source composite replay mismatch")
        save_l(eval_dir / "fully_hidden_rear_support.png",
               hidden_union.astype(np.uint8) * 255)
        if counterfactual_viable:
            for disparity in DISPARITIES:
                rgb_a, owner_a = exact_stack(truth_depth, disparity, layers)
                # The geometry/texture alpha arrays remain with their original
                # surfaces; only their evaluator-assigned depth values changed.
                rgb_b, owner_b = exact_stack(cf_depths_by_surface, disparity, cf_layers_render)
                compare = (owner_a >= 0) | (owner_b >= 0)
                disagree = compare & (owner_a != owner_b)
                count = int(compare.sum())
                pair_metrics.append({
                    "disparity_px": disparity,
                    "candidate_inputs_byte_identical": True,
                    "source_only_input_sha256": source_only_hashes,
                    "target_visible_pixels_union": count,
                    "target_owner_disagreement_pixels": int(disagree.sum()),
                    "target_owner_disagreement_fraction": float(disagree.sum() / count) if count else 0.0,
                    "target_rgb_mae_between_counterfactuals": float(np.abs(
                        rgb_a.astype(np.int16) - rgb_b.astype(np.int16)).mean()),
                    "counterfactual_depth_assignment": "rear per-surface depth labels swapped in evaluator; source-visible depth bytes held fixed",
                })
                save_l(eval_dir / f"owner_truth_dx_{disparity:+03d}.png",
                       np.where(owner_a < 0, 0, owner_a + 1).astype(np.uint8))
                save_l(eval_dir / f"owner_counterfactual_dx_{disparity:+03d}.png",
                       np.where(owner_b < 0, 0, owner_b + 1).astype(np.uint8))
                Image.fromarray(rgb_a, "RGB").save(eval_dir / f"rgb_truth_dx_{disparity:+03d}.png")
                Image.fromarray(rgb_b, "RGB").save(eval_dir / f"rgb_counterfactual_dx_{disparity:+03d}.png")

    manifest = {
        "run_id": run_id,
        "diagnostic_only": True,
        "seed": lab.SEED,
        "scene": "stacked_shapes",
        "python": platform.python_version(),
        "numpy": np.__version__,
        "diagnostic_script_sha256": sha256(Path(__file__).resolve()),
        "fixture_script_sha256": sha256(Path(lab.__file__).resolve()),
        "candidate_input_contract": ["source.png", "source_foreground_alpha.png", "depth.png"],
        "candidate_input_hashes": source_only_hashes,
        "candidate_input_files_copied_without_modification": True,
        "source_composite_matches_fixed_fixture": True,
        "counterfactual_attempted": bool(fully_hidden_support[0].any() and fully_hidden_support[1].any()),
        "counterfactual_viable": counterfactual_viable,
        "counterfactual_viability_reason": counterfactual_reason,
        "counterfactual_source_rgb_byte_identical": bool(np.array_equal(source, cf_source_u8)) if fully_hidden_support[0].any() and fully_hidden_support[1].any() else None,
        "source_rgb_pixels": int(source.shape[0] * source.shape[1]),
        "saved_union_alpha_opaque_pixels": int(interior.sum()),
        "stored_depth_values": [int(value) for value in np.unique(depth_u8)],
        "exact_layer_depth_codes": [int(v) for v in depth_levels],
        "opaque_foreground_depth_code_matches_any_exact_layer_fraction": float(
            np.isin(depth_u8[interior], depth_levels).mean()) if interior.any() else None,
        "source_visible_top_surface_depth_code_match_fraction": float(
            depth_code_matches_top_surface[source_top_visible].mean()) if source_top_visible.any() else None,
        "mixed_alpha_pixels": int(alpha_mixed.sum()),
        "mixed_alpha_depth_code_matches_exact_layer_fraction": float(
            np.isin(depth_u8[alpha_mixed], depth_levels).mean()) if alpha_mixed.any() else None,
        "source_identity_boundary_count": total_identity_edges,
        "same_stored_depth_identity_boundary_count": same_depth_identity_edges,
        "same_stored_depth_identity_boundary_fraction": float(
            same_depth_identity_edges / total_identity_edges) if total_identity_edges else None,
        "identity_boundaries_both_surface_coverages_at_least_half": both_half_or_greater_edges,
        "both_half_or_greater_boundaries_with_same_depth_code": both_half_or_greater_same_depth_edges,
        "identity_boundaries_with_either_surface_coverage_below_half": either_below_half_edges,
        "below_half_boundaries_with_same_depth_code": either_below_half_same_depth_edges,
        "surfaces": [{
            "surface_id": i,
            "name": layer["name"],
            "source_visible_opaque_support_pixels": int(opaque_support[i].sum()),
            "fully_hidden_opaque_support_pixels": int(fully_hidden_support[i].sum()),
        } for i, layer in enumerate(layers)],
        "counterfactual_target_ownership": pair_metrics,
        "evaluator_artifacts_sha256": {p.name: sha256(p) for p in sorted(eval_dir.iterdir())},
        "limitations": [
            "Constructed synthetic counterfactual only; not a real-photo frequency estimate.",
            "Layer identities and hidden supports are evaluator-only and never copied into candidate_inputs.",
            "The depth-swap counterfactual is scored only when all allowed inputs are byte-identical; this fixture may fail that condition.",
        ],
    }
    (output / "identifiability.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path,
                        default=Path(__file__).resolve().parent / "captures")
    parser.add_argument("--run-id", default=RUN_ID)
    args = parser.parse_args()
    path = run(args.output.resolve(), args.run_id)
    print(path)
    print(path / "identifiability.json")


if __name__ == "__main__":
    main()
