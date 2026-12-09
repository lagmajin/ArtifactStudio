#!/usr/bin/env python3
"""Repeat the bounded friction and restitution response matrix."""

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


def rebound_peak(path: Path) -> float:
    with path.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    body_rows = [row for row in rows if row["id"] == "0"]
    first_rising_sample = next(
        (index for index, row in enumerate(body_rows)
         if int(row["step"]) > 0 and float(row["vy"]) > 0.01),
        None,
    )
    if first_rising_sample is not None:
        return max(float(row["y"]) for row in body_rows[first_rising_sample:])
    first_contact = next(
        (index for index, row in enumerate(body_rows)
         if int(row["step"]) > 0 and float(row["y"]) <= 0.55),
        None,
    )
    if first_contact is None:
        raise RuntimeError(f"no sampled floor contact or rebound in {path}")
    return max(float(row["y"]) for row in body_rows[first_contact:])


def run_case(binary: Path, output_dir: Path, scenario: str, label: str,
             hz: int, collision_steps: int, steps: int, parameter_name: str,
             parameter_value: float, quality_profile: dict) -> dict:
    friction = parameter_value if parameter_name == "friction" else 0.7
    restitution = parameter_value if parameter_name == "restitution" else 0.0
    csv_path = output_dir / f"{label}.csv"
    command = [
        str(binary), "--scenario", scenario,
        "--hz", str(hz), "--collision-steps", str(collision_steps),
        "--velocity-steps", str(quality_profile["velocity_steps"]),
        "--position-steps", str(quality_profile["position_steps"]),
        "--steps", str(steps), "--bodies", "1", "--recreate-count", "1",
        "--friction", str(friction), "--restitution", str(restitution),
        "--output", str(csv_path),
    ]
    completed = subprocess.run(command, check=False, capture_output=True,
                               text=True, timeout=120)
    if completed.returncode != 0:
        raise RuntimeError(
            f"{label} failed ({completed.returncode})\n"
            f"stdout:\n{completed.stdout}\nstderr:\n{completed.stderr}"
        )
    reports = [json.loads(line) for line in completed.stdout.strip().splitlines()]
    report = next(item for item in reports if item.get("scenario") == scenario)
    allocator = next(item["allocator"] for item in reports if "allocator" in item)
    if not allocator["leak_free"]:
        raise RuntimeError(f"{label} leaked Jolt allocations: {allocator}")
    numeric_state = [
        report[key] for key in (
            "primary_x", "primary_y", "primary_z",
            "primary_vx", "primary_vy", "primary_vz",
        )
    ]
    if not all(math.isfinite(value) for value in numeric_state):
        raise RuntimeError(f"{label} produced a non-finite state: {report}")
    metric = (
        report["primary_x"]
        if scenario == "material_slide"
        else rebound_peak(csv_path)
    )
    return {
        "label": label,
        "scenario": scenario,
        "parameter": parameter_name,
        "parameter_value": parameter_value,
        "solver_quality": quality_profile["id"],
        "velocity_steps": quality_profile["velocity_steps"],
        "position_steps": quality_profile["position_steps"],
        "fixed_hz": hz,
        "collision_steps": collision_steps,
        "steps": steps,
        "response_metric": "final_slide_x_m" if scenario == "material_slide"
                          else "sampled_first_rebound_peak_y_m",
        "response_value": metric,
        "state_csv": csv_path.relative_to(LAB_ROOT).as_posix(),
        "state_sha256": sha256(csv_path),
        "runtime_ms": report["elapsed_ms"],
        "report": report,
        "allocator": allocator,
        "command": command,
    }


def verify_invalid_values_rejected(binary: Path, output_dir: Path) -> list[dict]:
    rejected = []
    for index, (key, value) in enumerate((
            ("--friction", "-0.01"),
            ("--friction", "nan"),
            ("--restitution", "1.01")), start=1):
        output = output_dir / f"invalid_material_{index}.csv"
        command = [
            str(binary), "--scenario", "material_slide", "--hz", "60",
            "--collision-steps", "2", "--steps", "60", key, value,
            "--output", str(output),
        ]
        completed = subprocess.run(command, check=False, capture_output=True,
                                   text=True, timeout=30)
        if completed.returncode == 0 or output.exists():
            raise RuntimeError(
                f"invalid material value was accepted: {key} {value}; "
                f"stdout={completed.stdout!r}, stderr={completed.stderr!r}"
            )
        rejected.append({
            "option": key,
            "value": value,
            "exit_code": completed.returncode,
            "message": completed.stderr.strip(),
        })
    return rejected


def save_manifest(result: dict, output_dir: Path, passed: bool,
                  error: str | None = None) -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    previous_material_trial = manifest.get("material_trial", {})
    previous_fixture_sha = previous_material_trial.get(
        "previous_fixture_sha256", manifest.get("fixture_sha256")
    )
    fixture_path = PLAN_PATH
    source_paths = {
        "CMakeLists.txt": LAB_ROOT / "CMakeLists.txt",
        "README.md": LAB_ROOT / "README.md",
        "src/Physics3DLab.cpp": LAB_ROOT / "src" / "Physics3DLab.cpp",
        "run_material_trials.py": LAB_ROOT / "run_material_trials.py",
        "fixtures/trial_plan.json": fixture_path,
    }
    source_hashes = {
        relative: sha256(path) for relative, path in source_paths.items()
    }
    manifest["last_updated"] = datetime.now(timezone.utc).date().isoformat()
    manifest["fixture_sha256"] = source_hashes["fixtures/trial_plan.json"]
    manifest["lab_source_sha256"].update(source_hashes)
    material_record = {
        "status": "passed" if passed else "failed",
        "reviewed_date": datetime.now(timezone.utc).date().isoformat(),
        "previous_fixture_sha256": previous_fixture_sha,
        "fixture": "fixtures/trial_plan.json",
        "fixture_sha256": source_hashes["fixtures/trial_plan.json"],
        "run_id": output_dir.name,
        "results_file": (output_dir / "material_trial_results.json")
                        .relative_to(LAB_ROOT).as_posix(),
        "results_sha256": sha256(output_dir / "material_trial_results.json"),
        "trial_count": result["trial_count"],
        "repeat_count_per_setting": result["repeat_count_per_setting"],
        "repeatable": result["repeatable"],
        "invalid_values_rejected": result.get("invalid_values_rejected", []),
        "all_allocators_leak_free": result["all_allocators_leak_free"],
        "monotonic_response": result.get("monotonic_response", {}),
        "response_summary": result.get("response_summary", {}),
        "captures": result.get("captures", []),
        "source_sha256": source_hashes,
        "notes": (
            "Friction and restitution only; density, damping, gravity factor, "
            "collider shape choices, dimension/offset authoring, and rebuild "
            "behavior remain outside this trial."
        ),
    }
    if error:
        material_record["failure"] = error
    manifest["material_trial"] = material_record
    write_json_lf(MANIFEST_PATH, manifest)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--run-id", default=datetime.now(timezone.utc).strftime(
        "material_%Y%m%dT%H%M%SZ"))
    args = parser.parse_args()
    binary = args.binary.resolve()
    if not binary.is_file():
        parser.error(f"runner executable does not exist: {binary}")
    plan = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
    quality_profiles = plan["matrix"]["solver_quality"]
    matrix = {
        **plan["material_trial_matrix"],
        "solver_quality": quality_profiles,
    }
    output_dir = LAB_ROOT / "captures" / args.run_id
    output_dir.mkdir(parents=True, exist_ok=False)
    started_utc = datetime.now(timezone.utc).isoformat()
    rows: list[dict] = []
    captures: list[dict] = []
    result: dict = {
        "schema": 1,
        "run_id": args.run_id,
        "started_utc": started_utc,
        "binary": str(binary),
        "binary_sha256": sha256(binary),
        "matrix": matrix,
        "trial_rows": rows,
        "captures": captures,
    }
    try:
        result["invalid_values_rejected"] = verify_invalid_values_rejected(
            binary, output_dir
        )
        scenarios = (
            ("material_slide", "friction", matrix["friction"]),
            ("material_bounce", "restitution", matrix["restitution"]),
        )
        repeats = matrix["repeat_count"]
        for scenario, parameter, levels in scenarios:
            for quality_profile in quality_profiles:
                for hz, collision_steps in zip(
                        matrix["fixed_hz"], matrix["collision_steps"]):
                    steps = round(4.0 * hz)
                    for level in levels:
                        for repetition in range(1, repeats + 1):
                            label = (
                                f"{scenario}_{parameter}_{level:g}_"
                                f"{quality_profile['id']}_"
                                f"{hz}hz_cs{collision_steps}_rep{repetition}"
                            )
                            row = run_case(
                                binary, output_dir, scenario, label, hz,
                                collision_steps, steps, parameter, level,
                                quality_profile
                            )
                            row["repetition"] = repetition
                            rows.append(row)

        repeatability: dict[str, list[str]] = {}
        for scenario, parameter, levels in scenarios:
            for quality_profile in quality_profiles:
                for hz, collision_steps in zip(
                        matrix["fixed_hz"], matrix["collision_steps"]):
                    for level in levels:
                        key = (f"{scenario}:{parameter}={level:g}:"
                               f"{quality_profile['id']}:{hz}hz:cs{collision_steps}")
                        hashes = [
                            row["state_sha256"] for row in rows
                            if row["scenario"] == scenario
                            and row["parameter_value"] == level
                            and row["solver_quality"] == quality_profile["id"]
                            and row["fixed_hz"] == hz
                            and row["collision_steps"] == collision_steps
                        ]
                        if len(hashes) != repeats or len(set(hashes)) != 1:
                            raise RuntimeError(
                                f"five-run hash mismatch for {key}: {hashes}"
                            )
                        repeatability[key] = hashes

        response_summary: dict[str, dict] = {}
        for scenario, parameter, levels in scenarios:
            response_summary[scenario] = {}
            for level in levels:
                response_summary[scenario][str(level)] = {}
                for quality_profile in quality_profiles:
                    response_summary[scenario][str(level)][
                        quality_profile["id"]
                    ] = {}
                    for hz, collision_steps in zip(
                            matrix["fixed_hz"], matrix["collision_steps"]):
                        group = [
                            row for row in rows
                            if row["scenario"] == scenario
                            and row["parameter_value"] == level
                            and row["solver_quality"] == quality_profile["id"]
                            and row["fixed_hz"] == hz
                            and row["collision_steps"] == collision_steps
                        ]
                        values = [row["response_value"] for row in group]
                        response_summary[scenario][str(level)][
                            quality_profile["id"]
                        ][f"{hz}hz_cs{collision_steps}"] = {
                            "mean_response": sum(values) / len(values),
                            "repeat_range": max(values) - min(values),
                            "runtime_ms_average": sum(
                                row["runtime_ms"] for row in group
                            ) / len(group),
                        }

        metrics_by_setting: dict[str, dict[float, float]] = {}
        for scenario, parameter, levels in scenarios:
            rows_at_reference = [
                row for row in rows if row["scenario"] == scenario
                and row["fixed_hz"] == 60 and row["collision_steps"] == 2
                and row["solver_quality"] == "default"
            ]
            averages = {
                level: sum(row["response_value"] for row in rows_at_reference
                           if row["parameter_value"] == level) / repeats
                for level in levels
            }
            metrics_by_setting[scenario] = averages
            ordered = [averages[level] for level in levels]
            monotonic = all(
                first > second + 0.02
                if scenario == "material_slide"
                else second > first + 0.02
                for first, second in zip(ordered, ordered[1:])
            )
            if not monotonic:
                raise RuntimeError(
                    f"{scenario} response was not strictly decreasing across "
                    f"{parameter} settings at 60 Hz / 2 collision steps with "
                    f"the default solver profile: {averages}"
                )

        quality_comparison: dict[str, dict] = {}
        for scenario, _, levels in scenarios:
            quality_comparison[scenario] = {}
            for level in levels:
                reference = [
                    row for row in rows
                    if row["scenario"] == scenario
                    and row["parameter_value"] == level
                    and row["fixed_hz"] == 60
                    and row["collision_steps"] == 2
                    and row["solver_quality"] == "default"
                ]
                reference_value = sum(
                    row["response_value"] for row in reference
                ) / len(reference)
                quality_comparison[scenario][str(level)] = {}
                for profile in quality_profiles:
                    profile_rows = [
                        row for row in rows
                        if row["scenario"] == scenario
                        and row["parameter_value"] == level
                        and row["fixed_hz"] == 60
                        and row["collision_steps"] == 2
                        and row["solver_quality"] == profile["id"]
                    ]
                    profile_value = sum(
                        row["response_value"] for row in profile_rows
                    ) / len(profile_rows)
                    quality_comparison[scenario][str(level)][profile["id"]] = {
                        "mean_response": profile_value,
                        "absolute_response_error_vs_default": abs(
                            profile_value - reference_value
                        ),
                        "runtime_ms_average": sum(
                            row["runtime_ms"] for row in profile_rows
                        ) / len(profile_rows),
                    }

        selected = [
            rows_for_capture for rows_for_capture in (
                next(row for row in rows if row["scenario"] == "material_slide"
                     and row["parameter_value"] == 0.0
                     and row["fixed_hz"] == 60
                     and row["solver_quality"] == "default"
                     and row["repetition"] == 1),
                next(row for row in rows if row["scenario"] == "material_slide"
                     and row["parameter_value"] == 1.0
                     and row["fixed_hz"] == 60
                     and row["solver_quality"] == "default"
                     and row["repetition"] == 1),
                next(row for row in rows if row["scenario"] == "material_bounce"
                     and row["parameter_value"] == 0.0
                     and row["fixed_hz"] == 60
                     and row["solver_quality"] == "default"
                     and row["repetition"] == 1),
                next(row for row in rows if row["scenario"] == "material_bounce"
                     and row["parameter_value"] == 1.0
                     and row["fixed_hz"] == 60
                     and row["solver_quality"] == "default"
                     and row["repetition"] == 1),
            )
        ]
        for row in selected:
            source = LAB_ROOT / row["state_csv"]
            capture_path = output_dir / f"{row['label']}.png"
            render_capture(source, capture_path, row["scenario"])
            captures.append({
                "file": capture_path.relative_to(LAB_ROOT).as_posix(),
                "source_csv": row["state_csv"],
                "source_sha256": row["state_sha256"],
                "sha256": sha256(capture_path),
                "scenario": row["scenario"],
                "parameter": row["parameter"],
                "parameter_value": row["parameter_value"],
                "fixed_hz": row["fixed_hz"],
                "collision_steps": row["collision_steps"],
            })

        result.update({
            "completed_utc": datetime.now(timezone.utc).isoformat(),
            "trial_count": len(rows),
            "repeat_count_per_setting": repeats,
            "repeatable": True,
            "repeat_hashes": repeatability,
            "all_allocators_leak_free": all(
                row["allocator"]["leak_free"] for row in rows
            ),
            "monotonic_response": {
                "material_slide": "higher friction produces shorter final slide distance",
                "material_bounce": "higher restitution produces a higher sampled rebound peak under this drop fixture",
            },
            "response_summary": response_summary,
            "solver_quality_comparison": quality_comparison,
            "runtime_ms_average_by_scenario": {
                scenario: sum(row["runtime_ms"] for row in rows
                              if row["scenario"] == scenario) /
                          sum(1 for row in rows if row["scenario"] == scenario)
                for scenario, _, _ in scenarios
            },
            "step_allocation_bytes_max": max(
                row["report"]["step_allocated_bytes"] for row in rows
            ),
            "step_allocation_calls_max": max(
                row["report"]["step_allocations"] for row in rows
            ),
        })
        result_path = output_dir / "material_trial_results.json"
        write_json_lf(result_path, result)
        save_manifest(result, output_dir, passed=True)
        print(json.dumps({
            "status": "passed",
            "run_id": args.run_id,
            "trial_count": result["trial_count"],
            "repeat_count_per_setting": repeats,
            "captures": captures,
            "response_summary": metrics_by_setting,
            "solver_quality_comparison": quality_comparison,
            "results_file": str(result_path),
        }, indent=2))
        return 0
    except Exception as exc:
        result.update({
            "completed_utc": datetime.now(timezone.utc).isoformat(),
            "trial_count": len(rows),
            "repeat_count_per_setting": matrix["repeat_count"],
            "repeatable": False,
            "all_allocators_leak_free": all(
                row["allocator"]["leak_free"] for row in rows
            ),
            "failure": str(exc),
        })
        result_path = output_dir / "material_trial_results.json"
        write_json_lf(result_path, result)
        save_manifest(result, output_dir, passed=False, error=str(exc))
        print(f"material trial failed; partial evidence is in {output_dir}: {exc}",
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
