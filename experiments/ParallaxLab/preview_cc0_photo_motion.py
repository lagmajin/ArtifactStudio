"""P5a descriptive CC0 photo preview using fixed scalar-depth controls."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import random
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "DepthMapLab"))
import depth_map_lab as depth_lab

SEED = 20261117
RUN_ID = "rd16_cc0_photo_motion"
SOURCES = {
    "cc0-neon-streets-1536.jpg": {
        "sha256": "8791bd593b699be76dcfb181d72dd8655caaae2e88c235b89ed5d9097aa319d4",
        "rois": {"junction_building_boundary": (560, 360, 1120, 880)},
    },
    "cc0-street-light-night.jpg": {
        "sha256": "b01e663da4cada43f95b936d88ed377244680b56c41929d2d621d087d7224eb8",
        "rois": {
            "streetlight_head_pole_wire": (48, 240, 528, 840),
            "lower_scaffold": (0, 760, 576, 1280),
        },
    },
}
METHODS = ("constant", "luma", "vertical")
WIDTH_FRACTIONS = (0.0, -0.005, 0.005, -0.01, 0.01, -0.02, 0.02)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def depth_controls(rgb: np.ndarray) -> dict[str, np.ndarray]:
    height, width = rgb.shape[:2]
    bgr = np.ascontiguousarray(rgb[..., ::-1])
    luma = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    luma = cv2.GaussianBlur(luma, (0, 0), 2.0)
    luma = depth_lab.normalize_near(luma)
    vertical = depth_lab.baseline_vertical(bgr)
    constant = np.full((height, width), 0.5, dtype=np.float32)
    return {"constant": constant, "luma": luma, "vertical": vertical}


def forward_splat(rgb: np.ndarray, depth: np.ndarray, disparity: int):
    height, width = depth.shape
    yy, xx = np.mgrid[0:height, 0:width]
    dx = np.rint(disparity * depth).astype(np.int32)
    tx = xx + dx
    valid = (tx >= 0) & (tx < width)
    source_indices = np.flatnonzero(valid.ravel())
    target_indices = (yy * width + tx).ravel()[source_indices]
    z = depth.ravel()[source_indices]
    # For each target, sort near-to-far; source index fixes exact depth ties.
    order = np.lexsort((source_indices, -z, target_indices))
    ordered_targets = target_indices[order]
    first = np.r_[True, ordered_targets[1:] != ordered_targets[:-1]]
    winners = source_indices[order[first]]
    winner_targets = target_indices[order[first]]
    output = np.zeros((height * width, 3), dtype=np.uint8)
    output[winner_targets] = rgb.reshape(-1, 3)[winners]
    coverage = np.zeros(height * width, dtype=bool)
    coverage[winner_targets] = True
    hole = ~coverage.reshape(height, width)
    collision_samples = int(len(source_indices) - len(winner_targets))
    collision_targets = int(len(source_indices) - len(np.unique(target_indices)))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(
        hole.astype(np.uint8), connectivity=4)
    largest_hole = int(stats[1:, cv2.CC_STAT_AREA].max()) if count > 1 else 0
    return output.reshape(height, width, 3), hole, {
        "source_samples_in_frame": int(len(source_indices)),
        "covered_target_pixels": int(coverage.sum()),
        "hole_pixels": int(hole.sum()),
        "hole_fraction": float(hole.mean()),
        "hole_components_4_connected": int(count - 1),
        "largest_hole_component_pixels": largest_hole,
        "collision_excess_source_samples": collision_samples,
        "collision_target_pixels": collision_targets,
    }


def clip_roi(box, width, height):
    x0, y0, x1, y1 = box
    clipped = (max(0, x0), max(0, y0), min(width, x1), min(height, y1))
    if clipped[2] <= clipped[0] or clipped[3] <= clipped[1]:
        raise ValueError(f"ROI outside image: {box} vs {width}x{height}")
    return clipped


def make_card(source_crop: Image.Image, output_crop: Image.Image,
              hole_crop: Image.Image, trial: str) -> Image.Image:
    width, height = source_crop.size
    gutter, header = 12, 26
    card = Image.new("RGB", (width * 3 + gutter * 2, height + header), "#24272b")
    draw = ImageDraw.Draw(card)
    for index, tile in enumerate((source_crop, output_crop, hole_crop.convert("RGB"))):
        x = index * (width + gutter)
        draw.text((x + 2, 5), f"{trial} {'ABC'[index]}", fill="#f2f2f2")
        card.paste(tile, (x, header))
    return card


def build_overview(source_name: str, output_path: Path, rows: list[dict],
                   renders_root: Path) -> None:
    from PIL import ImageFont

    source_rows = [row for row in rows if row["source"] == source_name]
    cell_w, cell_h, left_w, top_h, row_label_h, gap = 250, 165, 96, 28, 22, 8
    sheet_w = left_w + gap + len(WIDTH_FRACTIONS) * (cell_w + gap)
    sheet_h = top_h + gap + len(METHODS) * (row_label_h + cell_h + gap)
    sheet = Image.new("RGB", (sheet_w, sheet_h), "#202328")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for col, fraction in enumerate(WIDTH_FRACTIONS):
        x = left_w + gap + col * (cell_w + gap)
        draw.text((x + 3, 7), f"{fraction:+.1%} width", fill="white", font=font)
    for row_index, method in enumerate(METHODS):
        y = top_h + gap + row_index * (row_label_h + cell_h + gap)
        draw.text((6, y + 5), method, fill="#f5d76e", font=font)
        for col, fraction in enumerate(WIDTH_FRACTIONS):
            item = next(r for r in source_rows
                        if r["method"] == method and r["width_fraction"] == fraction)
            image_path = (renders_root / Path(source_name).stem / method /
                          f"dx_{item['disparity_px']:+05d}.png")
            with Image.open(image_path) as image:
                tile = image.convert("RGB")
                tile.thumbnail((cell_w, cell_h), Image.Resampling.LANCZOS)
            x = left_w + gap + col * (cell_w + gap)
            y_img = y + row_label_h
            sheet.paste(tile, (x + (cell_w - tile.width) // 2,
                               y_img + (cell_h - tile.height) // 2))
    sheet.save(output_path)


def run(asset_dir: Path, output_root: Path, run_id: str) -> Path:
    output = output_root / run_id
    output.mkdir(parents=True, exist_ok=False)
    inputs_dir, render_dir, review_dir = (output / name for name in
                                          ("candidate_inputs", "renders", "review_cards"))
    inputs_dir.mkdir(); render_dir.mkdir(); review_dir.mkdir()
    rng = random.Random(SEED)
    rows, card_rows, manifests = [], [], {}
    for filename, config in SOURCES.items():
        source_path = asset_dir / filename
        original_hash = sha256_file(source_path)
        if original_hash != config["sha256"]:
            raise RuntimeError(f"CC0 source hash mismatch for {filename}: {original_hash}")
        with Image.open(source_path) as image:
            icc = image.info.get("icc_profile")
            oriented = ImageOps.exif_transpose(image).convert("RGB")
            rgb = np.asarray(oriented, dtype=np.uint8)
        height, width = rgb.shape[:2]
        source_png = inputs_dir / f"{Path(filename).stem}-source.png"
        Image.fromarray(rgb, "RGB").save(source_png)
        icc_hash = sha256_bytes(icc) if icc else None
        controls = depth_controls(rgb)
        method_rows = []
        for method in METHODS:
            depth = controls[method]
            depth_path = inputs_dir / f"{Path(filename).stem}-{method}-depth.png"
            Image.fromarray(np.rint(np.clip(depth, 0, 1) * 255).astype(np.uint8), "L").save(depth_path)
            method_dir = render_dir / Path(filename).stem / method
            method_dir.mkdir(parents=True)
            depth_record = {
                "min": float(depth.min()), "p2": float(np.percentile(depth, 2)),
                "p50": float(np.percentile(depth, 50)), "p98": float(np.percentile(depth, 98)),
                "max": float(depth.max()), "mean": float(depth.mean()),
            }
            for fraction in WIDTH_FRACTIONS:
                disparity = int(round(width * fraction))
                started = time.perf_counter()
                rendered, hole, metrics = forward_splat(rgb, depth, disparity)
                elapsed = time.perf_counter() - started
                suffix = f"dx_{disparity:+05d}"
                image_path = method_dir / f"{suffix}.png"
                hole_path = method_dir / f"{suffix}-holes.png"
                Image.fromarray(rendered, "RGB").save(image_path)
                Image.fromarray(hole.astype(np.uint8) * 255, "L").save(hole_path)
                row = {
                    "source": filename, "method": method, "width_fraction": fraction,
                    "disparity_px": disparity, "height": height, "width": width,
                    "depth": depth_record, **metrics, "elapsed_seconds": elapsed,
                    "render_sha256": sha256_file(image_path),
                    "hole_mask_sha256": sha256_file(hole_path),
                    "renderer": "nearest-depth opaque forward splat, no fill",
                    "no_ground_truth_after_motion": True,
                }
                rows.append(row); method_rows.append(row)
                for roi_name, requested_box in config["rois"].items():
                    x0, y0, x1, y1 = clip_roi(requested_box, width, height)
                    region = np.s_[y0:y1, x0:x1]
                    source_crop = Image.fromarray(rgb[region], "RGB")
                    output_crop = Image.fromarray(rendered[region], "RGB")
                    hole_crop = Image.fromarray(hole[region].astype(np.uint8) * 255, "L")
                    card_rows.append((filename, method, fraction, disparity, roi_name,
                                      requested_box, (x0, y0, x1, y1),
                                      source_crop, output_crop, hole_crop))
            manifests[f"{filename}/{method}"] = {
                "depth_png_sha256": sha256_file(depth_path), "depth_percentiles": depth_record,
                "render_count": len(method_rows),
            }
        manifests[filename] = {
            "original_sha256": original_hash, "decoded_rgb_sha256": sha256_file(source_png),
            "native_dimensions": [width, height], "exif_orientation_applied": True,
            "icc_profile_present": bool(icc), "icc_profile_sha256": icc_hash,
            "input_png_sha256": sha256_file(source_png), "source_record": "GlowLab/assets/SOURCES.md",
        }

    rng.shuffle(card_rows)
    key_rows = []
    for index, item in enumerate(card_rows, 1):
        filename, method, fraction, disparity, roi_name, requested, clipped, src, out, holes = item
        trial = f"P{index:04d}"
        make_card(src, out, holes, trial).save(review_dir / f"{trial}.png")
        key_rows.append((trial, filename, method, fraction, disparity, roi_name,
                         *requested, *clipped))
    key_path = review_dir / "answer_key.csv"
    with key_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("trial", "source", "method", "width_fraction", "disparity_px",
                         "roi", "requested_x0", "requested_y0", "requested_x1", "requested_y1",
                         "clipped_x0", "clipped_y0", "clipped_x1", "clipped_y1"))
        writer.writerows(key_rows)

    overview_dir = output / "full_frame_overviews"
    overview_dir.mkdir()
    overview_hashes = {}
    for filename in SOURCES:
        overview_path = overview_dir / f"{Path(filename).stem}-overview.png"
        build_overview(filename, overview_path, rows, render_dir)
        overview_hashes[filename] = sha256_file(overview_path)

    manifest = {
        "run_id": run_id, "diagnostic_only": True, "registered_seed": SEED,
        "python": platform.python_version(), "numpy": np.__version__, "opencv": cv2.__version__,
        "pillow": __import__("PIL").__version__,
        "source_ledger": "experiments/GlowLab/assets/SOURCES.md",
        "methods": list(METHODS), "width_fractions": list(WIDTH_FRACTIONS),
        "sources": manifests, "metrics": rows,
        "review_cards": len(card_rows), "review_card_seed": SEED,
        "full_frame_overview_sha256": overview_hashes,
        "review_card_answer_key_sha256": sha256_file(key_path),
        "diagnostic_script_sha256": sha256_file(Path(__file__).resolve()),
        "depth_lab_script_sha256": sha256_file(Path(depth_lab.__file__).resolve()),
        "limitations": [
            "Only two CC0 night photos; no depth or matte ground truth.",
            "No model inference; constant/luminance/vertical controls only.",
            "Opaque full-image splat and integer horizontal motion differ from product mesh rendering.",
            "No RGB error, acceptance gate, production selection, or natural-photo generalization claim.",
            "Visual review is assistant inspection; independent human review remains pending.",
        ],
    }
    manifest_path = output / "photo_motion_metrics.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(output); print(manifest_path); print(f"conditions={len(rows)} cards={len(card_rows)}")
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path,
                        default=Path(__file__).resolve().parents[1] / "GlowLab" / "assets")
    parser.add_argument("--output", type=Path,
                        default=Path(__file__).resolve().parent / "captures")
    parser.add_argument("--run-id", default=RUN_ID)
    args = parser.parse_args()
    run(args.assets.resolve(), args.output.resolve(), args.run_id)


if __name__ == "__main__":
    main()
