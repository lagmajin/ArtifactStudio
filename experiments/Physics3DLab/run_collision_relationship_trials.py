#!/usr/bin/env python3
"""Repeat collision-layer and sensor-trigger behavior matrices."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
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


def write_json(path: Path, value: dict) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def run_case(binary: Path, output_dir: Path, scenario: str, hz: int,
             collision_steps: int, profile: dict, repetition: int,
             filter_pair: bool | None, recreate_count: int = 1) -> dict:
    suffix = ("" if filter_pair is None else
              f"_pair_{'on' if filter_pair else 'off'}")
    label = (f"{scenario}{suffix}_{hz}hz_cs{collision_steps}_"
             f"{profile['id']}_r{repetition}")
    csv_path = output_dir / f"{label}.csv"
    command = [
        str(binary), "--scenario", scenario,
        "--hz", str(hz), "--collision-steps", str(collision_steps),
        "--velocity-steps", str(profile["velocity_steps"]),
        "--position-steps", str(profile["position_steps"]),
        "--steps", str(hz), "--bodies", "2", "--recreate-count",
        str(recreate_count),
        "--friction", "0", "--restitution", "1", "--gravity-factor", "0",
        "--linear-damping", "0", "--angular-damping", "0",
        "--density", "1000", "--ccd", "off",
    ]
    if filter_pair is not None:
        command.extend(("--filter-pair", "on" if filter_pair else "off"))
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
    state = [report[key] for key in (
        "primary_x", "primary_y", "primary_z", "primary_vx", "primary_vy",
        "primary_vz", "contact_added", "contact_persisted",
        "sensor_contact_added", "sensor_contact_persisted", "contact_removed",
    )]
    if not all(math.isfinite(float(value)) for value in state):
        raise RuntimeError(f"{label} produced a non-finite report: {report}")
    if scenario == "collision_filter":
        second_x = float(report["secondary_x"])
        if filter_pair:
            passed = (report["primary_x"] < second_x and
                      report["primary_vx"] < -2.5 and
                      report["secondary_vx"] > 2.5 and
                      report["contact_added"] > 0)
        else:
            passed = (report["primary_x"] > second_x and
                      report["primary_vx"] > 2.5 and
                      report["secondary_vx"] < -2.5 and
                      report["contact_added"] == 0)
        if not passed:
            raise RuntimeError(f"{label} did not match filter mode: {report}")
    else:
        if not (report["primary_x"] > 3.5 and report["primary_vx"] > 7.5 and
                report["sensor_contact_added"] > 0 and
                report["contact_removed"] > 0):
            raise RuntimeError(f"{label} did not pass through its sensor: {report}")
    return {
        "label": label,
        "scenario": scenario,
        "filter_pair": filter_pair,
        "fixed_hz": hz,
        "collision_steps": collision_steps,
        "solver_quality": profile["id"],
        "repetition": repetition,
        "recreate_count": recreate_count,
        "state_csv": csv_path.relative_to(LAB_ROOT).as_posix(),
        "state_sha256": sha256(csv_path),
        "report": report,
        "allocator": allocator,
        "command": command,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--run-id", default=datetime.now(timezone.utc).strftime(
        "collision_relationships_%Y%m%dT%H%M%SZ"))
    args = parser.parse_args()
    binary = args.binary.resolve()
    if not binary.is_file():
        parser.error(f"runner executable does not exist: {binary}")
    plan = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
    matrix = plan["collision_relationship_trial_matrix"]
    profiles = plan["matrix"]["solver_quality"]
    output_dir = LAB_ROOT / "captures" / args.run_id
    output_dir.mkdir(parents=True, exist_ok=False)
    rows: list[dict] = []
    lifecycle_trial: dict | None = None
    result: dict = {
        "schema": 1,
        "run_id": args.run_id,
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "binary": str(binary),
        "matrix": matrix,
        "solver_quality": profiles,
    }
    try:
        for hz in matrix["fixed_hz"]:
            for collision_steps in matrix["collision_steps"]:
                for profile in profiles:
                    for filter_pair in matrix["filter_pair"]:
                        for repetition in range(1, matrix["repeat_count"] + 1):
                            rows.append(run_case(
                                binary, output_dir, "collision_filter", hz,
                                collision_steps, profile, repetition, filter_pair,
                            ))
                    for repetition in range(1, matrix["repeat_count"] + 1):
                        rows.append(run_case(
                            binary, output_dir, "sensor_trigger", hz,
                            collision_steps, profile, repetition, None,
                        ))

        lifecycle_trial = run_case(
            binary, output_dir, "sensor_trigger", 60, 2,
            next(item for item in profiles if item["id"] == "default"),
            1, None, recreate_count=5,
        )
        if lifecycle_trial["allocator"]["recreate_count"] != 5 or not \
                lifecycle_trial["allocator"]["leak_free"]:
            raise RuntimeError(
                f"sensor world lifecycle did not clean up: {lifecycle_trial}"
            )

        repeat_hashes: dict[tuple, set[str]] = defaultdict(set)
        event_signatures: dict[tuple, set[tuple]] = defaultdict(set)
        for row in rows:
            key = (row["scenario"], row["filter_pair"], row["fixed_hz"],
                   row["collision_steps"], row["solver_quality"])
            repeat_hashes[key].add(row["state_sha256"])
            report = row["report"]
            event_signatures[key].add((
                report["contact_added"], report["contact_persisted"],
                report["sensor_contact_added"],
                report["sensor_contact_persisted"], report["contact_removed"],
            ))
        repeatable = all(len(values) == 1 for values in repeat_hashes.values())
        events_repeatable = all(len(values) == 1 for values in event_signatures.values())
        if not repeatable or not events_repeatable:
            raise RuntimeError("state CSV or contact-event counts changed across repeats")

        selected = [
            ("collision_filter", False), ("collision_filter", True),
            ("sensor_trigger", None),
        ]
        captures = []
        for scenario, filter_pair in selected:
            row = next(item for item in rows
                       if item["scenario"] == scenario and
                       item["filter_pair"] is filter_pair and
                       item["fixed_hz"] == 60 and
                       item["collision_steps"] == 2 and
                       item["solver_quality"] == "default" and
                       item["repetition"] == 1)
            source = LAB_ROOT / row["state_csv"]
            png = output_dir / f"{scenario}_{'sensor' if filter_pair is None else str(filter_pair).lower()}_60hz_cs2.png"
            render_capture(source, png, scenario)
            captures.append({
                "file": png.relative_to(LAB_ROOT).as_posix(),
                "source_csv": row["state_csv"],
                "source_sha256": row["state_sha256"],
                "sha256": sha256(png),
                "scenario": scenario,
                "filter_pair": filter_pair,
                "fixed_hz": 60,
                "collision_steps": 2,
                "solver_quality": "default",
            })
        result.update({
            "trial_count": len(rows),
            "repeat_count_per_setting": matrix["repeat_count"],
            "repeatable": repeatable,
            "event_counts_repeatable": events_repeatable,
            "all_allocators_leak_free": all(
                row["allocator"]["leak_free"] for row in rows
            ),
            "sensor_world_recreate_count": lifecycle_trial["recreate_count"],
            "sensor_lifecycle_leak_free": lifecycle_trial["allocator"][
                "leak_free"],
            "collision_filter_settings": len([
                key for key in repeat_hashes if key[0] == "collision_filter"
            ]),
            "sensor_settings": len([
                key for key in repeat_hashes if key[0] == "sensor_trigger"
            ]),
            "maximum_step_allocation_calls": max(
                row["report"]["step_allocations"] for row in rows
            ),
            "maximum_step_allocated_bytes": max(
                row["report"]["step_allocated_bytes"] for row in rows
            ),
            "captures": captures,
            "sensor_lifecycle_trial": lifecycle_trial,
            "trials": rows,
            "completed_utc": datetime.now(timezone.utc).isoformat(),
        })
        write_json(output_dir / "collision_relationship_trial_results.json", result)
        update_manifest(result, output_dir, True)
        return 0
    except Exception as error:
        result.update({
            "trial_count": len(rows),
            "trials": rows,
            "failure": str(error),
            "completed_utc": datetime.now(timezone.utc).isoformat(),
        })
        write_json(output_dir / "collision_relationship_trial_results.json", result)
        update_manifest(result, output_dir, False, str(error))
        raise


def update_manifest(result: dict, output_dir: Path, passed: bool,
                    error: str | None = None) -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    paths = {
        "CMakeLists.txt": LAB_ROOT / "CMakeLists.txt",
        "README.md": LAB_ROOT / "README.md",
        "capture_png.py": LAB_ROOT / "capture_png.py",
        "src/Physics3DLab.cpp": LAB_ROOT / "src" / "Physics3DLab.cpp",
        "run_collision_relationship_trials.py": Path(__file__),
        "fixtures/trial_plan.json": PLAN_PATH,
    }
    source_hashes = {relative: sha256(path) for relative, path in paths.items()}
    manifest["last_updated"] = datetime.now(timezone.utc).date().isoformat()
    manifest["fixture_sha256"] = source_hashes["fixtures/trial_plan.json"]
    manifest.setdefault("lab_source_sha256", {}).update(source_hashes)
    record = {
        "status": "passed" if passed else "failed",
        "reviewed_date": datetime.now(timezone.utc).date().isoformat(),
        "fixture": "fixtures/trial_plan.json",
        "fixture_sha256": source_hashes["fixtures/trial_plan.json"],
        "run_id": output_dir.name,
        "results_file": (output_dir / "collision_relationship_trial_results.json")
                        .relative_to(LAB_ROOT).as_posix(),
        "results_sha256": sha256(
            output_dir / "collision_relationship_trial_results.json"),
        "trial_count": result.get("trial_count", 0),
        "repeat_count_per_setting": result.get("repeat_count_per_setting", 0),
        "repeatable": result.get("repeatable", False),
        "event_counts_repeatable": result.get("event_counts_repeatable", False),
        "all_allocators_leak_free": result.get("all_allocators_leak_free", False),
        "sensor_world_recreate_count": result.get(
            "sensor_world_recreate_count", 0),
        "sensor_lifecycle_leak_free": result.get(
            "sensor_lifecycle_leak_free", False),
        "maximum_step_allocation_calls": result.get(
            "maximum_step_allocation_calls", 0),
        "maximum_step_allocated_bytes": result.get(
            "maximum_step_allocated_bytes", 0),
        "captures": result.get("captures", []),
        "source_sha256": source_hashes,
        "notes": (
            "Jolt CPU trial of object-layer pair filtering and a static sensor. "
            "Sensor overlap callbacks must not change the passing body's path; "
            "filters must allow or suppress only the selected layer pair."
        ),
    }
    if error:
        record["failure"] = error
    manifest["collision_relationship_trial"] = record
    write_json(MANIFEST_PATH, manifest)


if __name__ == "__main__":
    raise SystemExit(main())
