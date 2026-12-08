"""P5b no-ground-truth motion proxy using pinned monocular depth outputs."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import random
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
import preview_cc0_photo_motion as controls


MODEL_REVISION = "4472b7362082ad9968fee890ca0f1e5aca36b93d"
MODEL_SHA256 = "01aa7a23de3f4a0ee1a2bb9997e6918104c85a9f95dea46d27b9b3fb0c6b9001"
MODEL_LICENSE = "Apache-2.0"
RUN_ID = "rd18_model_cc0_photo_motion"
METHODS = ("constant", "luma", "vertical", "da2s")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_model_records(values: list[str]) -> dict[str, tuple[Path, Path]]:
    records: dict[str, tuple[Path, Path]] = {}
    for value in values:
        try:
            name, map_value, metadata_value = value.split("=", 2)
        except ValueError as error:
            raise ValueError("--model-output must be IMAGE=DEPTH_PNG=METADATA_JSON") from error
        if name not in controls.SOURCES or name in records:
            raise ValueError(f"unexpected or duplicate source image in --model-output: {name}")
        records[name] = (Path(map_value).resolve(), Path(metadata_value).resolve())
    if set(records) != set(controls.SOURCES):
        raise ValueError("provide exactly one verified model output for each registered CC0 image")
    return records


def load_model_map(source_name: str, map_path: Path, metadata_path: Path,
                   rgb: np.ndarray) -> tuple[np.ndarray, dict]:
    report = json.loads(metadata_path.read_text(encoding="utf-8"))
    raw_depth_path = metadata_path.parent / "depth-relative.npy"
    expected_source = (Path(__file__).resolve().parents[1] / "GlowLab" /
                       "assets" / source_name).resolve()
    checks = {
        "depth map matches metadata output": map_path.resolve() ==
            (metadata_path.parent / "depth-near-bright.png").resolve(),
        "model_revision": report.get("model_revision") == MODEL_REVISION,
        "model_file_sha256": report.get("model_file_sha256") == MODEL_SHA256,
        "model_license": report.get("model_license") == MODEL_LICENSE,
        "runtime": report.get("runtime") == "onnxruntime 1.31.1",
        "execution_provider": report.get("execution_provider") == "CPUExecutionProvider",
        "depth_direction": report.get("depth_direction") == "higher=near",
        "normalization_percentiles": report.get("normalization_percentiles") == [2.0, 98.0],
        "input_image": Path(report.get("input_image", "")).resolve() == expected_source,
        "source dimensions": report.get("input_dimensions") == {
            "width": int(rgb.shape[1]), "height": int(rgb.shape[0])},
        "raw depth output declared": "depth-relative.npy" in report.get("outputs", []),
        "raw depth output exists": raw_depth_path.is_file(),
    }
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        raise ValueError(f"{source_name}: model metadata contract mismatch: {failed}")
    raw_map = cv2.imread(str(map_path), cv2.IMREAD_GRAYSCALE)
    if raw_map is None or raw_map.shape != rgb.shape[:2]:
        raise ValueError(f"{source_name}: depth map is unreadable or not source resolution")
    return raw_map.astype(np.float32) / 255.0, {
        "depth_map_sha256": sha256_file(map_path),
        "metadata_sha256": sha256_file(metadata_path),
        "raw_depth_sha256": sha256_file(raw_depth_path),
        "raw_depth_source": raw_depth_path,
        "model_revision": MODEL_REVISION,
        "model_sha256": MODEL_SHA256,
        "model_license": MODEL_LICENSE,
        "normalization_percentiles": [2.0, 98.0],
        "depth_direction": "higher=near",
        "inference_seconds": report.get("inference_seconds"),
        "model_input_dimensions": report.get("model_input_dimensions"),
    }


def save_overview(source_name: str, rows: list[dict], renders: Path,
                  target: Path) -> None:
    width, height, label_width, header, gutter = 260, 174, 92, 25, 8
    sheet = Image.new("RGB", (label_width + gutter + 7 * (width + gutter),
                               header + gutter + len(METHODS) * (height + gutter)),
                      "#24272b")
    draw = ImageDraw.Draw(sheet)
    for offset_index, fraction in enumerate(controls.WIDTH_FRACTIONS):
        draw.text((label_width + gutter + offset_index * (width + gutter), 6),
                  f"{fraction:+.1%}", fill="white")
    source_stem = Path(source_name).stem
    for method_index, method in enumerate(METHODS):
        y = header + gutter + method_index * (height + gutter)
        draw.text((4, y + height // 2), method, fill="white")
        for offset_index, fraction in enumerate(controls.WIDTH_FRACTIONS):
            row = next(row for row in rows if row["source"] == source_name and
                       row["method"] == method and row["width_fraction"] == fraction)
            image_path = renders / source_stem / method / f"dx_{row['disparity_px']:+05d}.png"
            with Image.open(image_path) as image:
                image = image.convert("RGB")
                image.thumbnail((width, height))
                x = label_width + gutter + offset_index * (width + gutter)
                sheet.paste(image, (x, y))
    sheet.save(target)


def run(assets: Path, output_root: Path, run_id: str,
        model_records: dict[str, tuple[Path, Path]]) -> Path:
    output = output_root / run_id
    if output.exists():
        raise FileExistsError(f"refusing to overwrite capture directory: {output}")
    preflight = {}
    for source_name, config in controls.SOURCES.items():
        source_path = assets / source_name
        source_hash = sha256_file(source_path)
        if source_hash != config["sha256"]:
            raise ValueError(f"source checksum mismatch for {source_name}: {source_hash}")
        with Image.open(source_path) as image:
            icc = image.info.get("icc_profile")
            rgb = np.asarray(ImageOps.exif_transpose(image).convert("RGB"), dtype=np.uint8)
        model_map_path, metadata_path = model_records[source_name]
        model_depth, model_record = load_model_map(source_name, model_map_path,
                                                   metadata_path, rgb)
        preflight[source_name] = (source_hash, rgb, icc, model_map_path,
                                  metadata_path, model_depth, model_record)

    inputs = output / "candidate_inputs"
    renders = output / "renders"
    review = output / "blind_review"
    overviews = output / "full_frame_overviews"
    for directory in (inputs, renders, review, overviews):
        directory.mkdir(parents=True, exist_ok=False)

    rng = random.Random(20261117)
    rows: list[dict] = []
    card_queue = []
    source_records = {}
    for source_name, config in controls.SOURCES.items():
        (source_hash, rgb, icc, da2_map_path, da2_metadata_path,
         da2_depth, da2_record) = preflight[source_name]
        height, width = rgb.shape[:2]
        source_copy = inputs / f"{Path(source_name).stem}-source.png"
        Image.fromarray(rgb, "RGB").save(source_copy)
        methods = controls.depth_controls(rgb)
        methods["da2s"] = da2_depth
        source_stem = Path(source_name).stem
        captured_model_inputs = {
            "depth_map": inputs / f"{source_stem}-da2s-near-bright.png",
            "metadata": inputs / f"{source_stem}-da2s-metadata.json",
            "raw_depth": inputs / f"{source_stem}-da2s-raw.npy",
        }
        shutil.copyfile(da2_map_path, captured_model_inputs["depth_map"])
        shutil.copyfile(da2_metadata_path, captured_model_inputs["metadata"])
        shutil.copyfile(da2_record["raw_depth_source"], captured_model_inputs["raw_depth"])
        da2_record["captured_inputs"] = {
            key: path.relative_to(output).as_posix()
            for key, path in captured_model_inputs.items()}
        da2_record.pop("raw_depth_source")
        source_method_records = {}
        for method in METHODS:
            depth = methods[method]
            depth_path = inputs / f"{Path(source_name).stem}-{method}-depth.png"
            Image.fromarray(np.rint(np.clip(depth, 0, 1) * 255).astype(np.uint8), "L").save(depth_path)
            method_records = []
            method_dir = renders / Path(source_name).stem / method
            method_dir.mkdir(parents=True)
            for fraction in controls.WIDTH_FRACTIONS:
                disparity = int(round(width * fraction))
                rendered, holes, metrics = controls.forward_splat(rgb, depth, disparity)
                image_path = method_dir / f"dx_{disparity:+05d}.png"
                holes_path = method_dir / f"dx_{disparity:+05d}-holes.png"
                Image.fromarray(rendered, "RGB").save(image_path)
                Image.fromarray(holes.astype(np.uint8) * 255, "L").save(holes_path)
                row = {
                    "source": source_name, "method": method,
                    "width_fraction": fraction, "disparity_px": disparity,
                    "width": width, "height": height, **metrics,
                    "render_sha256": sha256_file(image_path),
                    "hole_mask_sha256": sha256_file(holes_path),
                    "renderer": "nearest-depth opaque forward splat, no fill",
                    "no_ground_truth_after_motion": True,
                }
                rows.append(row)
                method_records.append(row)
                for roi_name, requested_roi in config["rois"].items():
                    x0, y0, x1, y1 = controls.clip_roi(requested_roi, width, height)
                    region = np.s_[y0:y1, x0:x1]
                    card_queue.append((source_name, method, fraction, disparity,
                                       roi_name, requested_roi, (x0, y0, x1, y1),
                                       Image.fromarray(rgb[region], "RGB"),
                                       Image.fromarray(rendered[region], "RGB"),
                                       Image.fromarray(holes[region].astype(np.uint8) * 255, "L")))
            source_method_records[method] = {
                "depth_map_sha256": sha256_file(depth_path),
                "depth_percentiles": {
                    str(p): float(np.percentile(depth, p)) for p in (0, 2, 50, 98, 100)},
                "conditions": len(method_records),
            }
        source_records[source_name] = {
            "source_sha256": source_hash,
            "source_png_sha256": sha256_file(source_copy),
            "source_record": "experiments/GlowLab/assets/SOURCES.md",
            "dimensions": [width, height],
            "icc_profile_sha256": hashlib.sha256(icc).hexdigest() if icc else None,
            "methods": source_method_records,
            "model_output": da2_record,
        }

    rng.shuffle(card_queue)
    answer_rows = []
    review_card_hashes = {}
    for index, item in enumerate(card_queue, 1):
        (source_name, method, fraction, disparity, roi_name, requested, clipped,
         source_crop, render_crop, holes_crop) = item
        trial = f"P{index:04d}"
        card_path = review / f"{trial}.png"
        controls.make_card(source_crop, render_crop, holes_crop, trial).save(card_path)
        review_card_hashes[trial] = sha256_file(card_path)
        answer_rows.append((trial, source_name, method, fraction, disparity,
                            roi_name, *requested, *clipped))
    key_path = review / "answer_key.csv"
    with key_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("trial", "source", "method", "width_fraction", "disparity_px",
                         "roi", "requested_x0", "requested_y0", "requested_x1", "requested_y1",
                         "clipped_x0", "clipped_y0", "clipped_x1", "clipped_y1"))
        writer.writerows(answer_rows)

    overview_hashes = {}
    for source_name in controls.SOURCES:
        overview_path = overviews / f"{Path(source_name).stem}-overview.png"
        save_overview(source_name, rows, renders, overview_path)
        overview_hashes[source_name] = sha256_file(overview_path)
    manifest = {
        "run_id": run_id, "diagnostic_only": True, "registered_seed": 20261117,
        "python": platform.python_version(), "numpy": np.__version__,
        "opencv": cv2.__version__, "pillow": __import__("PIL").__version__,
        "source_ledger": "experiments/GlowLab/assets/SOURCES.md",
        "methods": list(METHODS), "width_fractions": list(controls.WIDTH_FRACTIONS),
        "sources": source_records, "conditions": rows,
        "review_card_count": len(card_queue),
        "review_card_sha256": review_card_hashes,
        "blind_review_status": "pending; inspect all cards before opening answer_key.csv",
        "review_card_key_sha256": sha256_file(key_path),
        "full_frame_overview_sha256": overview_hashes,
        "model_contract": {"repository": "onnx-community/depth-anything-v2-small",
                           "revision": MODEL_REVISION, "sha256": MODEL_SHA256,
                           "license": MODEL_LICENSE, "preset": "da2_small",
                           "provider": "CPUExecutionProvider"},
        "diagnostic_script_sha256": sha256_file(Path(__file__).resolve()),
        "control_script_sha256": sha256_file(Path(controls.__file__).resolve()),
        "limitations": [
            "Only two CC0 night photographs; no depth or matte ground truth.",
            "Monocular model output is not scored as depth accuracy.",
            "Opaque full-image integer horizontal forward splat is not product mesh rendering.",
            "Metrics describe coverage/collision only; no threshold, adoption, or generalization claim.",
            "Every blind review card must be inspected before opening answer_key.csv.",
        ],
    }
    manifest_path = output / "model_photo_motion_metrics.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                             encoding="utf-8", newline="\n")
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path,
                        default=Path(__file__).resolve().parents[1] / "GlowLab" / "assets")
    parser.add_argument("--output", type=Path,
                        default=Path(__file__).resolve().parent / "captures")
    parser.add_argument("--run-id", default=RUN_ID)
    parser.add_argument("--model-output", action="append", required=True,
                        metavar="IMAGE=DEPTH_PNG=METADATA_JSON",
                        help="one output from flash_depth_estimate.py for each registered CC0 photo")
    args = parser.parse_args()
    records = load_model_records(args.model_output)
    destination = run(args.assets.resolve(), args.output.resolve(), args.run_id, records)
    print(destination)


if __name__ == "__main__":
    main()
