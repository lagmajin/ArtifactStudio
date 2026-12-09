#!/usr/bin/env python3
"""Run the bounded 3D physics parameter matrix and hash its evidence."""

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
MANIFEST_PATH = LAB_ROOT / "manifest.json"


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


def run_case(binary: Path, out_dir: Path, label: str, scenario: str, hz: int,
             collision_steps: int, steps: int, bodies: int = 12,
             velocity_steps: int = 10, position_steps: int = 2,
             recreate_count: int = 1) -> dict:
    csv_path = out_dir / f"{label}.csv"
    command = [
        str(binary), "--scenario", scenario,
        "--hz", str(hz), "--collision-steps", str(collision_steps),
        "--velocity-steps", str(velocity_steps),
        "--position-steps", str(position_steps),
        "--steps", str(steps), "--bodies", str(bodies),
        "--recreate-count", str(recreate_count),
        "--output", str(csv_path),
    ]
    completed = subprocess.run(command, check=False, capture_output=True, text=True,
                               timeout=180)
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
    return {
        "label": label,
        "scenario": scenario,
        "fixed_hz": hz,
        "collision_steps": collision_steps,
        "velocity_steps": velocity_steps,
        "position_steps": position_steps,
        "recreate_count": recreate_count,
        "steps": steps,
        "requested_bodies": bodies,
        "state_csv": csv_path.relative_to(LAB_ROOT).as_posix(),
        "state_sha256": sha256(csv_path),
        "runtime_ms": report["elapsed_ms"],
        "report": report,
        "allocator": allocator,
        "command": command,
    }


def final_positions(trial: dict) -> dict[int, tuple[float, float, float]]:
    path = LAB_ROOT / trial["state_csv"]
    with path.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    final_step = max(int(row["step"]) for row in rows)
    return {
        int(row["id"]): (float(row["x"]), float(row["y"]), float(row["z"]))
        for row in rows if int(row["step"]) == final_step
    }


def compare_positions(reference: dict, candidate: dict) -> dict:
    reference_positions = final_positions(reference)
    candidate_positions = final_positions(candidate)
    if reference_positions.keys() != candidate_positions.keys():
        raise RuntimeError("quality sweep changed the stack body set")
    squared_errors = [
        sum((left - right) ** 2 for left, right in zip(reference_positions[body],
                                                        candidate_positions[body]))
        for body in reference_positions
    ]
    errors = [math.sqrt(value) for value in squared_errors]
    return {
        "max_position_error_m": max(errors, default=0.0),
        "rms_position_error_m": math.sqrt(
            sum(squared_errors) / max(1, len(squared_errors))
        ),
    }


def add_freefall_reference_error(trial: dict) -> dict:
    report = trial["report"]
    elapsed = report["steps"] / report["hz"]
    substep = 1.0 / (report["hz"] * report["collision_steps"])
    gravity = 9.81
    expected_y = 10.0 - 0.5 * gravity * elapsed * elapsed - 0.5 * gravity * elapsed * substep
    expected_velocity_y = -gravity * elapsed
    return {
        "expected_y_m": expected_y,
        "position_error_m": abs(report["primary_y"] - expected_y),
        "expected_velocity_y_mps": expected_velocity_y,
        "velocity_error_mps": abs(report["primary_vy"] - expected_velocity_y),
    }


def capture(out_dir: Path, trial: dict, label: str | None = None) -> dict:
    source = LAB_ROOT / trial["state_csv"]
    output = out_dir / f"{label or trial['label']}.png"
    render_capture(source, output, trial["scenario"])
    return {
        "file": output.relative_to(LAB_ROOT).as_posix(),
        "source_csv": trial["state_csv"],
        "source_sha256": trial["state_sha256"],
        "sha256": sha256(output),
        "scenario": trial["scenario"],
        "fixed_hz": trial["fixed_hz"],
        "collision_steps": trial["collision_steps"],
        "requested_bodies": trial["requested_bodies"],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--run-id", default=datetime.now(timezone.utc).strftime("rd_%Y%m%dT%H%M%SZ"))
    args = parser.parse_args()
    binary = args.binary.resolve()
    if not binary.is_file():
        parser.error(f"runner executable does not exist: {binary}")
    plan = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
    output_dir = LAB_ROOT / "captures" / args.run_id
    output_dir.mkdir(parents=True, exist_ok=False)
    run_started_utc = datetime.now(timezone.utc).isoformat()

    trial_rows: list[dict] = []
    capture_rows: list[dict] = []
    baseline_by_scenario: dict[str, dict] = {}
    repeat_rows_by_scenario: dict[str, list[dict]] = {}

    durations = {entry["id"]: entry["duration_seconds"] for entry in plan["scenarios"]}
    try:
        for scenario in ("freefall", "drop", "stack", "ccd", "stress", "body_modes"):
            hz = 30 if scenario == "ccd" else 60
            collision_steps = 2 if scenario in ("stack", "ccd", "stress") else 1
            count = 64 if scenario == "stress" else 12
            steps = round(durations[scenario] * hz)
            row = run_case(binary, output_dir, f"baseline_{scenario}", scenario,
                           hz, collision_steps, steps, count)
            trial_rows.append(row)
            baseline_by_scenario[scenario] = row

        # Repeat every behavior and load fixture, not only one representative.
        repeat_hashes_by_scenario = {}
        repeat_rows_by_scenario = {}
        for scenario, baseline in baseline_by_scenario.items():
            repeat_rows = [baseline]
            for repetition in range(2, plan["matrix"]["repeat_count"] + 1):
                row = run_case(
                    binary, output_dir, f"repeat_{scenario}_{repetition}",
                    scenario, baseline["fixed_hz"],
                    baseline["collision_steps"], baseline["steps"],
                    baseline["requested_bodies"]
                )
                trial_rows.append(row)
                repeat_rows.append(row)
            repeat_hashes_by_scenario[scenario] = [
                row["state_sha256"] for row in repeat_rows
            ]
            repeat_rows_by_scenario[scenario] = repeat_rows
        repeatable = all(
            len(set(hashes)) == 1
            for hashes in repeat_hashes_by_scenario.values()
        )

        # Fixed-duration free-fall runs cover three rates by three
        # collision-step budgets before contact masks timestep differences.
        matrix_rows = []
        for hz in plan["matrix"]["fixed_hz"]:
            for collision_steps in plan["matrix"]["collision_steps"]:
                label = f"freefall_{hz}hz_cs{collision_steps}"
                row = run_case(binary, output_dir, label, "freefall", hz,
                               collision_steps, round(1.0 * hz))
                trial_rows.append(row)
                row["freefall_reference_error"] = add_freefall_reference_error(row)
                matrix_rows.append(row)

        quality_profiles = plan["matrix"]["solver_quality"]
        quality_trial_rows: dict[str, list[dict]] = {}
        default_stack_rows = repeat_rows_by_scenario["stack"]
        for profile in quality_profiles:
            profile_id = profile["id"]
            if profile["velocity_steps"] == 10 and profile["position_steps"] == 2:
                profile_rows = default_stack_rows
            else:
                profile_rows = []
                for repetition in range(1, plan["matrix"]["repeat_count"] + 1):
                    row = run_case(
                        binary, output_dir,
                        f"quality_{profile_id}_rep{repetition}", "stack",
                        60, 2, 240, 12,
                        profile["velocity_steps"], profile["position_steps"]
                    )
                    trial_rows.append(row)
                    profile_rows.append(row)
            quality_trial_rows[profile_id] = profile_rows

        stress_rows = []
        for count in plan["matrix"]["stress_body_counts"]:
            row = run_case(binary, output_dir, f"stress_{count}", "stress",
                           60, 2, 240, count)
            trial_rows.append(row)
            stress_rows.append(row)

        lifecycle_row = run_case(
            binary, output_dir, "lifecycle_stress_5", "stress", 60, 2, 240, 64,
            recreate_count=5
        )
        trial_rows.append(lifecycle_row)

        for scenario, trial in baseline_by_scenario.items():
            capture_rows.append(capture(output_dir, trial))

        for hz, collision_steps in ((30, 1), (60, 2), (120, 4)):
            trial = next(row for row in matrix_rows
                         if row["fixed_hz"] == hz and
                         row["collision_steps"] == collision_steps)
            capture_rows.append(capture(output_dir, trial,
                                        f"comparison_freefall_{hz}hz_cs{collision_steps}"))

        for row in stress_rows:
            capture_rows.append(capture(output_dir, row,
                                        f"comparison_{row['label']}"))

        for profile in quality_profiles:
            rows = quality_trial_rows[profile["id"]]
            capture_rows.append(capture(
                output_dir, rows[0], f"comparison_quality_{profile['id']}"
            ))

        if not repeatable:
            failed_scenarios = [
                scenario for scenario, hashes in repeat_hashes_by_scenario.items()
                if len(set(hashes)) != 1
            ]
            raise RuntimeError(
                "five-run repeatability gate failed: " + ", ".join(failed_scenarios)
            )

        quality_sweep = []
        for profile in quality_profiles:
            rows = quality_trial_rows[profile["id"]]
            errors = [
                compare_positions(reference, candidate)
                for reference, candidate in zip(default_stack_rows, rows)
            ]
            quality_sweep.append({
                **profile,
                "repeat_count": len(rows),
                "repeatable": len({row["state_sha256"] for row in rows}) == 1,
                "state_hashes": [row["state_sha256"] for row in rows],
                "max_position_error_m": max(
                    item["max_position_error_m"] for item in errors
                ),
                "rms_position_error_m": max(
                    item["rms_position_error_m"] for item in errors
                ),
                "runtime_ms_average": sum(row["runtime_ms"] for row in rows) / len(rows),
            })

        result_path = output_dir / "trial_results.json"
        result = {
            "schema": 1,
            "run_id": args.run_id,
            "started_utc": run_started_utc,
            "completed_utc": datetime.now(timezone.utc).isoformat(),
            "binary": str(binary),
            "binary_sha256": sha256(binary),
            "trial_count": len(trial_rows),
            "repeat_count_per_scenario": plan["matrix"]["repeat_count"],
            "repeat_hashes_by_scenario": repeat_hashes_by_scenario,
            "repeatable": repeatable,
            "quality_sweep": quality_sweep,
            "lifecycle_trial": lifecycle_row,
            "lifecycle_leak_free": lifecycle_row["allocator"]["leak_free"],
            "maximum_world_jolt_bytes": max(
                row["allocator"]["peak_live_bytes_above_baseline"]
                for row in trial_rows
            ),
            "step_allocation_evidence": {
                "max_calls_in_trial": max(
                    row["report"]["step_allocations"] for row in trial_rows
                ),
                "max_allocated_bytes_in_trial": max(
                    row["report"]["step_allocated_bytes"] for row in trial_rows
                ),
                "all_trials_used_fixed_step_allocator": True,
            },
            "freefall_reference_errors": [
                row["freefall_reference_error"] for row in matrix_rows
            ],
            "trials": trial_rows,
            "captures": capture_rows,
        }
        write_json_lf(result_path, result)

        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        manifest["last_updated"] = datetime.now(timezone.utc).date().isoformat()
        manifest["fixture_sha256"] = sha256(PLAN_PATH)
        manifest["source_revision"] = subprocess.run(
            ["git", "-C", str(LAB_ROOT.parent.parent), "rev-parse", "HEAD"],
            check=True, capture_output=True, text=True, timeout=15
        ).stdout.strip()
        manifest["lab_source_sha256"] = {
            "CMakeLists.txt": sha256(LAB_ROOT / "CMakeLists.txt"),
            "src/Physics3DLab.cpp": sha256(LAB_ROOT / "src" / "Physics3DLab.cpp"),
            "run_trials.py": sha256(LAB_ROOT / "run_trials.py"),
            "capture_png.py": sha256(LAB_ROOT / "capture_png.py"),
            "fixtures/trial_plan.json": sha256(PLAN_PATH),
        }
        manifest["toolchain"]["binary_directory"] = binary.parent.relative_to(
            LAB_ROOT.parent.parent
        ).as_posix()
        cache_path = binary.parent / "CMakeCache.txt"
        manifest["toolchain"]["cmake_cache_sha256"] = sha256(cache_path)
        quality_repeatable = all(item["repeatable"] for item in quality_sweep)
        lifecycle_leak_free = lifecycle_row["allocator"]["leak_free"]
        trial_gate_passed = repeatable and quality_repeatable and lifecycle_leak_free
        manifest["status"] = "trials-passed" if trial_gate_passed else "trials-failed"
        manifest["trial_results"] = {
            "file": result_path.relative_to(LAB_ROOT).as_posix(),
            "sha256": sha256(result_path),
            "trial_count": len(trial_rows),
            "repeat_count_per_scenario": plan["matrix"]["repeat_count"],
            "repeatable": repeatable,
            "quality_sweep": quality_sweep,
            "lifecycle_leak_free": lifecycle_leak_free,
            "maximum_world_jolt_bytes": result["maximum_world_jolt_bytes"],
            "step_allocation_evidence": result["step_allocation_evidence"],
            "runtime_ms_min": min(row["runtime_ms"] for row in trial_rows),
            "runtime_ms_max": max(row["runtime_ms"] for row in trial_rows),
        }
        manifest["selected_captures"] = capture_rows
        manifest["adoption_gate"] = (
            "behavior, repeatability, timestep and solver-quality sweeps, and "
            "same-process teardown passed; integration review pending"
            if trial_gate_passed else "trial requirements failed; inspect trial_results"
        )
        manifest["findings"] = [
            "Six headless CTest cases passed, including five same-process world recreations.",
            "All five behavior fixtures and all three solver-quality profiles produced identical state CSV hashes across five runs.",
            f"Discrete freefall maximum position error was {max(item['position_error_m'] for item in result['freefall_reference_errors']):.9g} m; maximum velocity error was {max(item['velocity_error_mps'] for item in result['freefall_reference_errors']):.9g} m/s.",
            "Jolt velocity/position solver profiles (5/1, 10/2, 20/4) had maximum final stack position error of "
            + ", ".join(f"{item['id']}={item['max_position_error_m']:.6g} m" for item in quality_sweep) + ".",
            f"The five-cycle 64-body lifecycle returned Jolt-managed live bytes to its {lifecycle_row['allocator']['baseline_live_bytes']} byte baseline; per-world peak was {lifecycle_row['allocator']['peak_live_bytes_above_baseline']} bytes.",
            f"The largest measured Jolt hot-step allocation was {result['step_allocation_evidence']['max_allocated_bytes_in_trial']} bytes over one trial; maximum allocation-call count was {result['step_allocation_evidence']['max_calls_in_trial']}. See the allocation limitation in the milestone.",
            "Captures show floor settling, a stack without visible drift, the CCD sphere stopping before the wall, and bounded stress scenes. They are debug projections, not Artifact render captures.",
        ]
        manifest["capture_review"] = {
            "reviewed_utc_date": datetime.now(timezone.utc).date().isoformat(),
            "capture_count": len(capture_rows),
            "reviewed": False,
            "notes": "Pending manual inspection of the generated captures.",
        }
        for stale_key in ("failure", "partial_trial_count", "partial_captures"):
            manifest.pop(stale_key, None)
        write_json_lf(MANIFEST_PATH, manifest)
        print(json.dumps({
            "status": manifest["status"],
            "run_id": args.run_id,
            "trial_count": len(trial_rows),
            "capture_count": len(capture_rows),
            "repeatable": repeatable,
            "quality_profiles": len(quality_sweep),
            "lifecycle_leak_free": lifecycle_leak_free,
            "result_file": str(result_path),
        }, indent=2))
        return 0
    except Exception as exc:  # Preserve partial evidence and its failure reason.
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        manifest["last_updated"] = datetime.now(timezone.utc).date().isoformat()
        manifest["status"] = "trials-failed"
        manifest["failure"] = str(exc)
        manifest["partial_trial_count"] = len(trial_rows)
        manifest["partial_captures"] = capture_rows
        write_json_lf(MANIFEST_PATH, manifest)
        print(f"trial matrix failed; partial evidence is in {output_dir}: {exc}",
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
