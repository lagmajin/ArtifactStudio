#!/usr/bin/env python3
"""Repeat bounded mass, damping, gravity, and CCD response matrices."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import sys
from collections import defaultdict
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


def run_case(binary: Path, output_dir: Path, control: dict, value,
             hz: int, collision_steps: int, profile: dict,
             repetition: int) -> dict:
    scenario = control["scenario"]
    label = (f"{control['id']}_{str(value).replace('.', 'p')}_"
             f"{hz}hz_cs{collision_steps}_{profile['id']}_r{repetition}")
    csv_path = output_dir / f"{label}.csv"
    steps = hz  # Keep one simulated second across the fixed-rate matrix.
    command = [
        str(binary), "--scenario", scenario,
        "--hz", str(hz), "--collision-steps", str(collision_steps),
        "--velocity-steps", str(profile["velocity_steps"]),
        "--position-steps", str(profile["position_steps"]),
        "--steps", str(steps), "--bodies", "1", "--recreate-count", "1",
        "--friction", "0", "--restitution", "1", "--gravity-factor", "0",
        "--linear-damping", "0", "--angular-damping", "0",
        "--density", "1000", "--ccd", "off",
    ]
    if control["parameter"] == "density":
        command.extend(("--density", str(value)))
    elif control["parameter"] == "linear_damping":
        command.extend(("--linear-damping", str(value)))
    elif control["parameter"] == "angular_damping":
        command.extend(("--angular-damping", str(value)))
    elif control["parameter"] == "gravity_factor":
        command.extend(("--gravity-factor", str(value)))
    elif control["parameter"] == "ccd":
        command.extend(("--ccd", "on" if value else "off"))
    command.extend(("--output", str(csv_path)))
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
    numeric_state = [report[key] for key in (
        "primary_x", "primary_y", "primary_z", "primary_vx", "primary_vy",
        "primary_vz", "primary_omega_y",
    )]
    if not all(math.isfinite(value) for value in numeric_state):
        raise RuntimeError(f"{label} produced a non-finite state: {report}")
    if control["metric"] == "primary_abs_omega_y":
        response = abs(report["primary_omega_y"])
    elif control["metric"] == "primary_abs_vy":
        response = abs(report["primary_vy"])
    elif control["metric"] == "primary_x":
        response = report["primary_x"]
    else:
        response = report["primary_vx"]
    return {
        "label": label,
        "control": control["id"],
        "scenario": scenario,
        "parameter": control["parameter"],
        "parameter_value": value,
        "solver_quality": profile["id"],
        "velocity_steps": profile["velocity_steps"],
        "position_steps": profile["position_steps"],
        "fixed_hz": hz,
        "collision_steps": collision_steps,
        "steps": steps,
        "response_metric": control["metric"],
        "response_value": response,
        "state_csv": csv_path.relative_to(LAB_ROOT).as_posix(),
        "state_sha256": sha256(csv_path),
        "runtime_ms": report["elapsed_ms"],
        "report": report,
        "allocator": allocator,
        "command": command,
    }


def verify_invalid_values_rejected(binary: Path, output_dir: Path) -> list[dict]:
    rejected = []
    invalid_cases = (
        ("--density", "0"),
        ("--density", "100001"),
        ("--linear-damping", "-0.01"),
        ("--angular-damping", "nan"),
        ("--gravity-factor", "10.1"),
        ("--ccd", "sometimes"),
    )
    for index, (key, value) in enumerate(invalid_cases, start=1):
        output = output_dir / f"invalid_body_control_{index}.csv"
        command = [
            str(binary), "--scenario", "damping", "--hz", "60",
            "--collision-steps", "2", "--steps", "60", key, value,
            "--output", str(output),
        ]
        completed = subprocess.run(command, check=False, capture_output=True,
                                   text=True, timeout=30)
        if completed.returncode == 0 or output.exists():
            raise RuntimeError(
                f"invalid body-control value accepted: {key} {value}; "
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
    previous = manifest.get("body_control_trial", {})
    paths = {
        "CMakeLists.txt": LAB_ROOT / "CMakeLists.txt",
        "README.md": LAB_ROOT / "README.md",
        "capture_png.py": LAB_ROOT / "capture_png.py",
        "src/Physics3DLab.cpp": LAB_ROOT / "src" / "Physics3DLab.cpp",
        "run_body_control_trials.py": LAB_ROOT / "run_body_control_trials.py",
        "fixtures/trial_plan.json": PLAN_PATH,
    }
    source_hashes = {relative: sha256(path) for relative, path in paths.items()}
    manifest["last_updated"] = datetime.now(timezone.utc).date().isoformat()
    manifest["fixture_sha256"] = source_hashes["fixtures/trial_plan.json"]
    manifest.setdefault("lab_source_sha256", {}).update(source_hashes)
    record = {
        "status": "passed" if passed else "failed",
        "reviewed_date": datetime.now(timezone.utc).date().isoformat(),
        "previous_fixture_sha256": previous.get(
            "previous_fixture_sha256", manifest.get("fixture_sha256")
        ),
        "fixture": "fixtures/trial_plan.json",
        "fixture_sha256": source_hashes["fixtures/trial_plan.json"],
        "run_id": output_dir.name,
        "results_file": (output_dir / "body_control_trial_results.json")
                        .relative_to(LAB_ROOT).as_posix(),
        "results_sha256": sha256(output_dir / "body_control_trial_results.json"),
        "trial_count": result["trial_count"],
        "repeat_count_per_setting": result["repeat_count_per_setting"],
        "repeatable": result["repeatable"],
        "invalid_values_rejected": result.get("invalid_values_rejected", []),
        "all_allocators_leak_free": result["all_allocators_leak_free"],
        "maximum_step_allocation_calls": result.get(
            "maximum_step_allocation_calls", 0
        ),
        "maximum_step_allocated_bytes": result.get(
            "maximum_step_allocated_bytes", 0
        ),
        "response_summary": result.get("response_summary", {}),
        "ccd_tunneling_control": result.get("ccd_tunneling_control", {}),
        "captures": result.get("captures", []),
        "source_sha256": source_hashes,
        "notes": (
            "Isolated Jolt CPU trials cover uniform convex-shape density, linear "
            "and angular damping, per-body gravity factor, and linear-cast CCD. "
            "Density is tested as kg/m^3 against a fixed-density impact partner; "
            "this does not yet authorize editor exposure or shape rebuild rules."
        ),
    }
    if error:
        record["failure"] = error
    manifest["body_control_trial"] = record
    write_json_lf(MANIFEST_PATH, manifest)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--run-id", default=datetime.now(timezone.utc).strftime(
        "body_controls_%Y%m%dT%H%M%SZ"))
    args = parser.parse_args()
    binary = args.binary.resolve()
    if not binary.is_file():
        parser.error(f"runner executable does not exist: {binary}")
    plan = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
    matrix = plan["body_control_trial_matrix"]
    profiles = plan["matrix"]["solver_quality"]
    controls = (
        {"id": "density", "scenario": "density_impact", "parameter": "density",
         "values": matrix["density_kg_m3"], "metric": "primary_vx",
         "increasing": True},
        {"id": "linear_damping", "scenario": "damping",
         "parameter": "linear_damping", "values": matrix["linear_damping"],
         "metric": "primary_vx", "increasing": False},
        {"id": "angular_damping", "scenario": "damping",
         "parameter": "angular_damping", "values": matrix["angular_damping"],
         "metric": "primary_abs_omega_y", "increasing": False},
        {"id": "gravity_factor", "scenario": "freefall",
         "parameter": "gravity_factor", "values": matrix["gravity_factor"],
         "metric": "primary_abs_vy", "increasing": True},
        {"id": "ccd", "scenario": "ccd", "parameter": "ccd",
         "values": matrix["ccd"], "metric": "primary_x", "increasing": None},
    )
    output_dir = LAB_ROOT / "captures" / args.run_id
    output_dir.mkdir(parents=True, exist_ok=False)
    rows: list[dict] = []
    captures: list[dict] = []
    result: dict = {
        "schema": 1,
        "run_id": args.run_id,
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "binary": str(binary),
        "matrix": matrix,
        "solver_quality": profiles,
    }
    try:
        for control in controls:
            for value in control["values"]:
                for hz in matrix["fixed_hz"]:
                    for collision_steps in matrix["collision_steps"]:
                        for profile in profiles:
                            for repetition in range(1, matrix["repeat_count"] + 1):
                                rows.append(run_case(
                                    binary, output_dir, control, value, hz,
                                    collision_steps, profile, repetition,
                                ))

        hashes: dict[tuple, set[str]] = defaultdict(set)
        for row in rows:
            key = (row["control"], row["parameter_value"], row["fixed_hz"],
                   row["collision_steps"], row["solver_quality"])
            hashes[key].add(row["state_sha256"])
        repeatability = {
            "group_count": len(hashes),
            "all_groups_identical": all(len(values) == 1
                                         for values in hashes.values()),
            "hashes_per_group": {
                "|".join(map(str, key)): sorted(values)
                for key, values in hashes.items()
            },
        }
        if not repeatability["all_groups_identical"]:
            raise RuntimeError("state CSV hashes differ within a repeated setting")

        reference_summary = {}
        for control in controls:
            reference_values = {}
            for value in control["values"]:
                selected = [row for row in rows
                            if row["control"] == control["id"]
                            and row["parameter_value"] == value
                            and row["fixed_hz"] == 60
                            and row["collision_steps"] == 2
                            and row["solver_quality"] == "default"]
                reference_values[str(value)] = sum(
                    row["response_value"] for row in selected
                ) / len(selected)
            if control["increasing"] is not None:
                ordered = [reference_values[str(value)]
                           for value in control["values"]]
                comparisons = zip(ordered, ordered[1:])
                monotonic = all(
                    second > first + 0.01 if control["increasing"]
                    else second < first - 0.01
                    for first, second in comparisons
                )
                if not monotonic:
                    raise RuntimeError(
                        f"{control['id']} response is not monotonic at the "
                        f"reference fixed-step setting: {reference_values}"
                    )
            reference_summary[control["id"]] = {
                "metric": control["metric"],
                "mean_at_60hz_cs2_default": reference_values,
            }

        ccd_rows = [row for row in rows if row["control"] == "ccd"]
        ccd_on = [row for row in ccd_rows if row["parameter_value"]]
        ccd_off_coarse = [
            row for row in ccd_rows if not row["parameter_value"]
            and row["fixed_hz"] == 30 and row["collision_steps"] == 1
        ]
        if not ccd_on or any(row["report"]["primary_x"] >= -0.2 for row in ccd_on):
            raise RuntimeError("CCD enabled body crossed the thin wall")
        if not ccd_off_coarse or any(
                row["report"]["primary_x"] <= 1.0 for row in ccd_off_coarse):
            raise RuntimeError("discrete control did not reproduce 30Hz/1-step tunneling")

        selected = []
        reference_filters = (
            ("density", 1.0, 60, 2, "default"),
            ("density", 10000.0, 60, 2, "default"),
            ("linear_damping", 0.0, 60, 2, "default"),
            ("linear_damping", 1.0, 60, 2, "default"),
            ("angular_damping", 0.0, 60, 2, "default"),
            ("angular_damping", 1.0, 60, 2, "default"),
            ("gravity_factor", 0.0, 60, 2, "default"),
            ("gravity_factor", 2.0, 60, 2, "default"),
            ("ccd", True, 30, 1, "default"),
            ("ccd", False, 30, 1, "default"),
        )
        for control_id, value, hz, collision_steps, profile_id in reference_filters:
            selected.append(next(row for row in rows
                                 if row["control"] == control_id
                                 and row["parameter_value"] == value
                                 and row["fixed_hz"] == hz
                                 and row["collision_steps"] == collision_steps
                                 and row["solver_quality"] == profile_id
                                 and row["label"].endswith("_r1")))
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
                "control": row["control"],
                "parameter_value": row["parameter_value"],
                "fixed_hz": row["fixed_hz"],
                "collision_steps": row["collision_steps"],
            })

        rejected = verify_invalid_values_rejected(binary, output_dir)
        result.update({
            "completed_utc": datetime.now(timezone.utc).isoformat(),
            "trial_count": len(rows),
            "repeat_count_per_setting": matrix["repeat_count"],
            "repeatable": repeatability["all_groups_identical"],
            "repeat_hashes": repeatability,
            "all_allocators_leak_free": all(
                row["allocator"]["leak_free"] for row in rows
            ),
            "invalid_values_rejected": rejected,
            "response_summary": reference_summary,
            "ccd_tunneling_control": {
                "ccd_on_all_trials_stopped_before_wall": all(
                    row["report"]["primary_x"] < -0.2 for row in ccd_on
                ),
                "ccd_off_30hz_cs1_tunneled": all(
                    row["report"]["primary_x"] > 1.0 for row in ccd_off_coarse
                ),
                "off_outcome_by_step_pair": {
                    f"{hz}hz_cs{collision_steps}": sum(
                        1 for row in ccd_rows if not row["parameter_value"]
                        and row["fixed_hz"] == hz
                        and row["collision_steps"] == collision_steps
                        and row["report"]["primary_x"] > 1.0
                    )
                    for hz in matrix["fixed_hz"]
                    for collision_steps in matrix["collision_steps"]
                },
            },
            "maximum_step_allocation_calls": max(
                row["report"]["step_allocations"] for row in rows
            ),
            "maximum_step_allocated_bytes": max(
                row["report"]["step_allocated_bytes"] for row in rows
            ),
            "runtime_ms_average_by_control": {
                control["id"]: sum(row["runtime_ms"] for row in rows
                                   if row["control"] == control["id"]) /
                sum(1 for row in rows if row["control"] == control["id"])
                for control in controls
            },
            "captures": captures,
            "trials": rows,
        })
        result_path = output_dir / "body_control_trial_results.json"
        write_json_lf(result_path, result)
        save_manifest(result, output_dir, passed=True)
        print(json.dumps({
            "status": "passed",
            "run_id": args.run_id,
            "trial_count": len(rows),
            "repeat_count_per_setting": matrix["repeat_count"],
            "response_summary": reference_summary,
            "ccd_tunneling_control": result["ccd_tunneling_control"],
            "maximum_step_allocation_calls": result[
                "maximum_step_allocation_calls"
            ],
            "maximum_step_allocated_bytes": result[
                "maximum_step_allocated_bytes"
            ],
            "captures": captures,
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
            "trials": rows,
        })
        result_path = output_dir / "body_control_trial_results.json"
        write_json_lf(result_path, result)
        save_manifest(result, output_dir, passed=False, error=str(exc))
        print(f"body-control trial failed; partial evidence is in {output_dir}: {exc}",
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
