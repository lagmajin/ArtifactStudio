#!/usr/bin/env python3
"""Run the bounded 3D fracture trial matrix and hash its evidence.

Covers adoption-gate criteria 1-5 for the fracture slice: seeded repeats,
drop/burst behavior, fixed-rate and solver-quality sweeps, stress fragment
counts, same-process lifecycle, volume conservation, and debug captures.
This runner intentionally does not rewrite manifest.json; the manifest is
updated after manual capture inspection, as with prior lab checkpoints.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from capture_png import render_capture


LAB_ROOT = Path(__file__).resolve().parent
PLAN_PATH = LAB_ROOT / "fixtures" / "trial_plan.json"

PROFILES = (
    {"id": "low", "velocity_steps": 5, "position_steps": 1},
    {"id": "default", "velocity_steps": 10, "position_steps": 2},
    {"id": "high", "velocity_steps": 20, "position_steps": 4},
)
RATE_PAIRS = ((30, 1), (60, 2), (120, 4))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json_lf(path: Path, value: dict) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def run_case(binary: Path, out_dir: Path, label: str, scenario: str,
             hz: int, collision_steps: int, steps: int, fragments: int,
             seed: int, burst_speed: float, profile: dict,
             recreate_count: int = 1) -> dict:
    csv_path = out_dir / f"{label}.csv"
    command = [
        str(binary), "--scenario", scenario,
        "--hz", str(hz), "--collision-steps", str(collision_steps),
        "--velocity-steps", str(profile["velocity_steps"]),
        "--position-steps", str(profile["position_steps"]),
        "--steps", str(steps),
        "--fracture-seed", str(seed), "--fragments", str(fragments),
        "--burst-speed", repr(burst_speed),
        "--recreate-count", str(recreate_count),
        "--output", str(csv_path),
    ]
    completed = subprocess.run(command, check=False, capture_output=True,
                               text=True, timeout=300)
    if completed.returncode != 0:
        raise RuntimeError(
            f"{label} failed ({completed.returncode})\n"
            f"stdout:\n{completed.stdout}\nstderr:\n{completed.stderr}"
        )
    reports = [json.loads(line) for line in completed.stdout.strip().splitlines()]
    report = next(item for item in reports if item.get("scenario") == scenario)
    allocator = next(item["allocator"] for item in reports if "allocator" in item)
    if not allocator["leak_free"]:
        raise RuntimeError(f"{label} left Jolt allocations after teardown: {allocator}")
    expected = report["expected_volume"]
    volume_error = abs(report["fragment_volume"] - expected) / expected if expected else 1.0
    if report["fragments_dropped"] != 0 or report["fragments_created"] != fragments:
        raise RuntimeError(f"{label} fragment accounting failed: {report}")
    if volume_error > 0.02:
        raise RuntimeError(f"{label} volume error {volume_error} exceeds 0.02: {report}")
    final_positions(csv_path)  # raises on non-finite or missing samples
    return {
        "label": label,
        "scenario": scenario,
        "fixed_hz": hz,
        "collision_steps": collision_steps,
        "velocity_steps": profile["velocity_steps"],
        "position_steps": profile["position_steps"],
        "profile": profile["id"],
        "steps": steps,
        "requested_fragments": fragments,
        "fracture_seed": seed,
        "burst_speed_mps": burst_speed,
        "volume_relative_error": volume_error,
        "state_csv": csv_path.relative_to(LAB_ROOT).as_posix(),
        "state_sha256": sha256(csv_path),
        "runtime_ms": report["elapsed_ms"],
        "report": report,
        "allocator": allocator,
        "command": command,
    }


def final_positions(path: Path) -> dict[int, tuple[float, float, float]]:
    with path.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    if not rows:
        raise RuntimeError(f"no samples in {path}")
    final_step = max(int(row["step"]) for row in rows)
    positions = {}
    for row in rows:
        if int(row["step"]) == final_step:
            point = (float(row["x"]), float(row["y"]), float(row["z"]))
            if not all(math.isfinite(value) for value in point):
                raise RuntimeError(f"non-finite final position in {path}")
            positions[int(row["id"])] = point
    return positions


def max_position_error(reference: Path, candidate: Path) -> float:
    left = final_positions(reference)
    right = final_positions(candidate)
    if left.keys() != right.keys():
        raise RuntimeError("quality sweep changed the fragment body set")
    return max(
        (math.sqrt(sum((a - b) ** 2 for a, b in zip(left[key], right[key])))
         for key in left),
        default=0.0,
    )


def capture(out_dir: Path, trial: dict, label: str) -> dict:
    source = LAB_ROOT / trial["state_csv"]
    output = out_dir / f"{label}.png"
    render_capture(source, output, trial["scenario"])
    return {
        "file": output.relative_to(LAB_ROOT).as_posix(),
        "source_csv": trial["state_csv"],
        "source_sha256": trial["state_sha256"],
        "sha256": sha256(output),
        "scenario": trial["scenario"],
        "fixed_hz": trial["fixed_hz"],
        "collision_steps": trial["collision_steps"],
        "requested_fragments": trial["requested_fragments"],
        "profile": trial["profile"],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--run-id",
                        default=datetime.now(timezone.utc).strftime("fracture_%Y%m%dT%H%M%SZ"))
    args = parser.parse_args()
    binary = args.binary.resolve()
    if not binary.is_file():
        parser.error(f"runner executable does not exist: {binary}")
    plan = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
    matrix = plan["fracture_trial_matrix"]
    repeats = int(matrix["repeat_count"])
    duration = float(matrix["duration_seconds"])
    seed = int(matrix["fracture_seed"])
    burst_speed = float(matrix["burst_speed_mps"])
    output_dir = LAB_ROOT / "captures" / args.run_id
    output_dir.mkdir(parents=True, exist_ok=False)
    run_started_utc = datetime.now(timezone.utc).isoformat()
    default_profile = next(p for p in PROFILES if p["id"] == "default")

    trial_rows: list[dict] = []
    groups: dict[str, list[dict]] = {}
    selected: dict[str, dict] = {}
    try:
        for scenario, burst in (("fracture_drop", 0.0), ("fracture_burst", burst_speed)):
            for fragments in matrix["fragment_counts"]:
                for hz, collision_steps in RATE_PAIRS:
                    for profile in PROFILES:
                        key = (f"{scenario}_f{fragments}_{hz}hz_cs{collision_steps}"
                               f"_{profile['id']}")
                        rows = []
                        for repetition in range(1, repeats + 1):
                            row = run_case(
                                binary, output_dir, f"{key}_rep{repetition}",
                                scenario, hz, collision_steps,
                                round(duration * hz), int(fragments), seed,
                                burst, profile,
                            )
                            trial_rows.append(row)
                            rows.append(row)
                        groups[key] = rows
                        if (scenario == "fracture_burst" and fragments == 27
                                and hz == 60 and profile["id"] == "default"):
                            selected["burst27"] = rows[0]
                        if (scenario == "fracture_drop" and fragments == 27
                                and hz == 60 and profile["id"] == "default"):
                            selected["drop27"] = rows[0]

        stress_rows = []
        for repetition in range(1, repeats + 1):
            row = run_case(
                binary, output_dir, f"stress_f125_rep{repetition}",
                "fracture_drop", 60, 2, round(duration * 60),
                int(matrix["stress_fragment_count"]), 7, 0.0, default_profile,
            )
            trial_rows.append(row)
            stress_rows.append(row)
        groups["stress_f125"] = stress_rows
        selected["stress125"] = stress_rows[0]

        lifecycle_row = run_case(
            binary, output_dir, "lifecycle_f64_5", "fracture_drop", 60, 2,
            round(duration * 60), 64, seed, 0.0, default_profile,
            recreate_count=5,
        )
        trial_rows.append(lifecycle_row)

        repeatable = all(
            len({row["state_sha256"] for row in rows}) == 1
            for rows in groups.values()
        )
        if not repeatable:
            failed = [key for key, rows in groups.items()
                      if len({row["state_sha256"] for row in rows}) != 1]
            raise RuntimeError("repeatability gate failed: " + ", ".join(failed))

        quality_errors = {}
        for profile in PROFILES:
            if profile["id"] == "default":
                continue
            reference = groups["fracture_drop_f27_60hz_cs2_default"][0]
            candidate = groups[f"fracture_drop_f27_60hz_cs2_{profile['id']}"][0]
            quality_errors[profile["id"]] = max_position_error(
                LAB_ROOT / reference["state_csv"],
                LAB_ROOT / candidate["state_csv"],
            )

        capture_rows = [
            capture(output_dir, selected["drop27"], "fracture_drop_27"),
            capture(output_dir, selected["burst27"], "fracture_burst_27"),
            capture(output_dir, selected["stress125"], "fracture_stress_125"),
        ]

        result = {
            "schema": 1,
            "run_id": args.run_id,
            "started_utc": run_started_utc,
            "completed_utc": datetime.now(timezone.utc).isoformat(),
            "binary": str(binary),
            "binary_sha256": sha256(binary),
            "trial_count": len(trial_rows),
            "repeat_count": repeats,
            "repeatable": repeatable,
            "quality_max_position_error_m_vs_default": quality_errors,
            "max_volume_relative_error": max(
                row["volume_relative_error"] for row in trial_rows),
            "lifecycle_leak_free": lifecycle_row["allocator"]["leak_free"],
            "maximum_step_allocated_bytes": max(
                row["report"]["step_allocated_bytes"] for row in trial_rows),
            "trials": trial_rows,
            "captures": capture_rows,
        }
        result_path = output_dir / "trial_results.json"
        write_json_lf(result_path, result)
        print(json.dumps({
            "status": "trials-passed" if repeatable else "trials-failed",
            "run_id": args.run_id,
            "trial_count": len(trial_rows),
            "repeatable": repeatable,
            "quality_errors": quality_errors,
            "max_volume_relative_error": result["max_volume_relative_error"],
            "result_file": str(result_path),
        }, indent=2))
        return 0 if repeatable else 1
    except Exception as exc:
        print(f"fracture trial matrix failed; partial evidence is in {output_dir}: {exc}",
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
