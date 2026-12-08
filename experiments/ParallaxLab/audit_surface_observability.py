"""Measure source observability of surfaces revealed by the fixed shifts."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
from pathlib import Path

import numpy as np
from PIL import Image

import parallax_lab as lab


CLASS_COLORS = {
    "direct_opaque": np.array([55, 190, 95], dtype=np.uint8),
    "visible_mixed_alpha": np.array([240, 190, 45], dtype=np.uint8),
    "unobserved": np.array([225, 60, 65], dtype=np.uint8),
}


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit_scene(scene_name: str, disparity: int, layers: list[dict]) -> tuple[dict, np.ndarray]:
    source_visible = np.full((lab.HEIGHT, lab.WIDTH), -1, dtype=np.int16)
    for index, layer in enumerate(layers):
        source_visible[layer["alpha"] > 0.5] = index

    target_visible = np.full_like(source_visible, -1)
    offsets = []
    for index, layer in enumerate(layers):
        dx = int(round(disparity * layer["depth"]))
        alpha = lab.shift_plane(layer["alpha"], dx, 0.0)
        offsets.append(dx)
        target_visible[alpha > 0.5] = index

    class_mask = np.zeros((lab.HEIGHT, lab.WIDTH), dtype=np.uint8)
    rows = []
    for index, layer in enumerate(layers):
        target = target_visible == index
        yy, xx = np.nonzero(target)
        source_x = xx - offsets[index]
        in_frame = (source_x >= 0) & (source_x < lab.WIDTH)
        known_visible = np.zeros(yy.shape, dtype=bool)
        known_opaque = np.zeros(yy.shape, dtype=bool)
        known_partial = np.zeros(yy.shape, dtype=bool)
        valid_indices = np.flatnonzero(in_frame)
        sx = source_x[valid_indices]
        sy = yy[valid_indices]
        visible = source_visible[sy, sx] == index
        known_visible[valid_indices] = visible
        source_alpha = layer["alpha"][sy, sx]
        known_opaque[valid_indices] = visible & (source_alpha >= 254.0 / 255.0)
        known_partial[valid_indices] = visible & (source_alpha >= 1.0 / 255.0) & \
            (source_alpha <= 253.0 / 255.0)
        unobserved = ~(known_opaque | known_partial)

        class_mask[yy[known_opaque], xx[known_opaque]] = 1
        class_mask[yy[known_partial], xx[known_partial]] = 2
        class_mask[yy[unobserved], xx[unobserved]] = 3
        total = int(target.sum())
        rows.append({
            "scene": scene_name,
            "disparity_px": disparity,
            "layer_index": index,
            "layer_name": layer["name"],
            "target_visible_pixels": total,
            "direct_opaque_pixels": int(known_opaque.sum()),
            "visible_mixed_alpha_pixels": int(known_partial.sum()),
            "unobserved_pixels": int(unobserved.sum()),
            "direct_opaque_fraction": float(known_opaque.sum() / total) if total else None,
            "visible_mixed_alpha_fraction": float(known_partial.sum() / total) if total else None,
            "unobserved_fraction": float(unobserved.sum() / total) if total else None,
        })

    target_fg = target_visible >= 0
    counts = {
        "scene": scene_name,
        "disparity_px": disparity,
        "target_visible_foreground_pixels": int(target_fg.sum()),
        "direct_opaque_pixels": int((class_mask == 1).sum()),
        "visible_mixed_alpha_pixels": int((class_mask == 2).sum()),
        "unobserved_pixels": int((class_mask == 3).sum()),
    }
    total = counts["target_visible_foreground_pixels"]
    counts.update({
        "direct_opaque_fraction": float(counts["direct_opaque_pixels"] / total) if total else None,
        "visible_mixed_alpha_fraction": float(counts["visible_mixed_alpha_pixels"] / total) if total else None,
        "unobserved_fraction": float(counts["unobserved_pixels"] / total) if total else None,
    })
    rgb = np.zeros((lab.HEIGHT, lab.WIDTH, 3), dtype=np.uint8)
    for class_id, key in ((1, "direct_opaque"), (2, "visible_mixed_alpha"), (3, "unobserved")):
        rgb[class_mask == class_id] = CLASS_COLORS[key]
    return {"summary": counts, "layers": rows}, rgb


def run(output: Path) -> Path:
    script = Path(__file__).resolve()
    output.mkdir(parents=True, exist_ok=False)
    results = []
    layer_rows = []
    for scene_name in lab.SCENES:
        _, _, layers, _ = lab.make_scene(scene_name)
        for disparity in lab.DISPARITIES:
            result, mask = audit_scene(scene_name, disparity, layers)
            results.append(result["summary"])
            layer_rows.extend(result["layers"])
            suffix = f"dx_{disparity:+03d}"
            Image.fromarray(mask, "RGB").save(output / f"{scene_name}_{suffix}_observability.png")

    manifest = {
        "run_id": output.name,
        "script_sha256": file_hash(script),
        "fixture_script_sha256": file_hash(Path(lab.__file__).resolve()),
        "seed": lab.SEED,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "resolution": [lab.WIDTH, lab.HEIGHT],
        "disparities_px": list(lab.DISPARITIES),
        "scenes": list(lab.SCENES),
        "classification": {
            "direct_opaque": "target-visible layer sample maps to source-visible same layer and source alpha >= 254/255",
            "visible_mixed_alpha": "target-visible layer sample maps to source-visible same layer and source alpha 1/255..253/255",
            "unobserved": "target-visible sample is outside source frame or hidden by a different source-visible layer",
            "mask_colors_rgb": {key: value.tolist() for key, value in CLASS_COLORS.items()},
        },
        "candidate_rendering_performed": False,
        "per_shift": results,
        "per_layer": layer_rows,
    }
    (output / "observability.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    with (output / "observability.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)
    with (output / "per_layer.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(layer_rows[0].keys()))
        writer.writeheader()
        writer.writerows(layer_rows)
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path,
                        default=Path(__file__).resolve().parent / "captures" /
                        "rd8_surface_observability")
    args = parser.parse_args()
    print(run(args.output.resolve()))


if __name__ == "__main__":
    main()
