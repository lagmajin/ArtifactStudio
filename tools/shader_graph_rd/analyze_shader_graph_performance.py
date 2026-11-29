#!/usr/bin/env python3
"""Validate and summarize Shader Graph performance measurement records."""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys
from typing import Any


SCHEMA_VERSION = 1
REQUIRED_RECORD_FIELDS = {
    "schemaVersion", "metric", "measurementKind", "phase", "unit",
    "conditionId", "context", "instrumentation", "samples"
}
REQUIRED_CONTEXT_FIELDS = {
    "appRevision", "buildIdentity", "shaderCompilerIdentity", "backend",
    "gpuAdapter", "deviceType", "driverVersion", "routeId", "resolution",
    "renderQuality", "fixtureSemanticId", "sceneSetupId", "displayTransformId",
    "alphaPolicyId", "measurementSetupId",
}
REQUIRED_SAMPLE_FIELDS = {
    "sampleIndex", "value", "capturedAtUtc", "runId", "pairId"
}
OPTIONAL_SAMPLE_FIELDS = {"frameIndex"}
OUTPUT_REQUIRED_FIELDS = {
    "schemaVersion", "metric", "measurementKind", "phase", "unit",
    "conditionId", "context", "sampleCount", "samples", "summary", "instrumentation",
    "runIds", "runSummaries", "pairSummaries",
}
CAPTURE_EVIDENCE_FIELDS = {
    "reportPath", "reportSha256", "status", "backend", "gpuAdapter",
    "deviceType", "buildIdentity", "shaderCompilerIdentity",
}
CAPTURE_CONTEXT_FIELDS = {
    "backend": "backend",
    "gpuAdapter": "gpuAdapter",
    "deviceType": "deviceType",
    "buildIdentity": "buildIdentity",
    "shaderCompilerIdentity": "shaderCompilerIdentity",
}
CAPTURE_CONTEXT_UNAVAILABLE_VALUES = {
    "buildIdentity": "not exposed by this acceptance-test harness",
    "shaderCompilerIdentity": (
        "Diligent MeshRenderer PSO compilation; compiler version not exposed by this harness"),
}
SUMMARY_FIELDS = {"min", "median", "p50", "p95", "p99", "max"}
RUN_SUMMARY_FIELDS = SUMMARY_FIELDS | {"sampleCount", "frameIndexRange"}
PAIR_SUMMARY_FIELDS = RUN_SUMMARY_FIELDS | {"runId"}
COMPARISON_RESULT_FIELDS = {
    "schemaVersion", "comparison", "metric", "measurementKind", "phase",
    "unit", "baselineConditionId", "candidateConditionId", "pairIds",
    "pairCount", "perPair", "deltaSummary",
}
EVIDENCE_ENVELOPE_REQUIRED_FIELDS = {
    "runId", "capturedAtUtc", "appRevision", "fixturePathAndSha256",
    "routeAndTestCase", "backendDeviceDriver", "resolutionAndRenderQuality",
    "sceneCameraLightingAndSeed", "colorSpaceTransferDisplayTransform",
    "alphaAssociationAndBackground", "outputPathsAndSha256",
    "analysisToolRevisionAndMetrics", "reviewerAndDefectLog",
    "performanceMeasurements",
}
VALID_PHASES = {
    "cold-compile", "material-apply", "warmup", "steady-state",
    "present-vsync", "resource-memory-snapshot",
}
MEASUREMENT_KINDS = {"distribution", "counter", "snapshot"}
PERCENTILE_MIN_SAMPLE_COUNTS = {"p95": 100, "p99": 1000}
MIN_PAIRED_RUNS = 5
STEADY_STATE_SAMPLES_PER_RUN = 200
COLD_COMPILE_PHASE = "cold-compile"
COLD_COMPILE_REQUIRED_FIELDS = {"cacheState"}
COLD_COMPILE_MIN_INDEPENDENT_RUNS = 5
COLD_COMPILE_SAMPLES_PER_RUN = 1


def normalized_capture_context_value(field: str, value: Any) -> str | None:
    if value is None or value == CAPTURE_CONTEXT_UNAVAILABLE_VALUES.get(field):
        return None
    if field == "deviceType" and isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"capture report {field} has an unsupported value")
    return value


def percentile(ordered: list[float], fraction: float) -> float | None:
    if not ordered:
        return None
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    ratio = position - lower
    return ordered[lower] * (1.0 - ratio) + ordered[upper] * ratio


def summarize(record: dict[str, Any], capture_report: Path | None = None) -> dict[str, Any]:
    missing = sorted(REQUIRED_RECORD_FIELDS - record.keys())
    if missing:
        raise ValueError("missing required fields: " + ", ".join(missing))
    schema_version = record["schemaVersion"]
    if (isinstance(schema_version, bool) or not isinstance(schema_version, int) or
            schema_version != SCHEMA_VERSION):
        raise ValueError(f"unsupported schemaVersion: {schema_version}")
    if not isinstance(record["phase"], str) or record["phase"] not in VALID_PHASES:
        raise ValueError(f"unsupported phase: {record['phase']!r}")
    if (not isinstance(record["measurementKind"], str) or
            record["measurementKind"] not in MEASUREMENT_KINDS):
        raise ValueError(f"unsupported measurementKind: {record['measurementKind']!r}")
    if ((record["phase"] == "resource-memory-snapshot") !=
            (record["measurementKind"] == "snapshot")):
        raise ValueError("resource-memory-snapshot phase and snapshot kind must match")
    for field in ("metric", "unit", "conditionId", "instrumentation"):
        if not isinstance(record[field], str) or not record[field].strip():
            raise ValueError(f"{field} must be a non-empty string")
    if record["phase"] == COLD_COMPILE_PHASE:
        missing_cold_compile = sorted(COLD_COMPILE_REQUIRED_FIELDS - record.keys())
        if missing_cold_compile:
            raise ValueError(
                "cold-compile records require: " + ", ".join(missing_cold_compile))
    if "cacheState" in record and (
            not isinstance(record["cacheState"], str) or
            not record["cacheState"].strip()):
        raise ValueError("cacheState must be a non-empty string when provided")
    context = record["context"]
    if not isinstance(context, dict):
        raise ValueError("context must be an object")
    missing_context = sorted(REQUIRED_CONTEXT_FIELDS - context.keys())
    if missing_context:
        raise ValueError("context is missing: " + ", ".join(missing_context))
    for field in REQUIRED_CONTEXT_FIELDS:
        if not isinstance(context[field], str) or not context[field].strip():
            raise ValueError(f"context.{field} must be a non-empty string")
    is_counter = record["measurementKind"] == "counter"
    is_snapshot = record["measurementKind"] == "snapshot"
    if is_snapshot or is_counter:
        aggregation = record.get("aggregation")
        if not isinstance(aggregation, str) or not aggregation.strip():
            raise ValueError(
                "resource snapshots and counters require an explicit aggregation")
    samples = record["samples"]
    if not isinstance(samples, list) or not samples:
        raise ValueError("samples must be a non-empty array")

    values: list[float] = []
    run_ids: set[str] = set()
    sample_indices: set[tuple[str, int]] = set()
    measured_frames: set[tuple[str, int]] = set()
    values_by_run: dict[str, list[float]] = {}
    frames_by_run: dict[str, list[int]] = {}
    for sample in samples:
        if not isinstance(sample, dict):
            raise ValueError("each sample must be an object")
        if not isinstance(sample.get("runId"), str) or not sample["runId"].strip():
            raise ValueError("each sample requires a non-empty runId")
        if not isinstance(sample.get("pairId"), str) or not sample["pairId"].strip():
            raise ValueError("each sample requires a non-empty pairId")
        if not isinstance(sample.get("capturedAtUtc"), str):
            raise ValueError("each sample requires capturedAtUtc")
        try:
            captured_at = datetime.fromisoformat(
                sample["capturedAtUtc"].replace("Z", "+00:00"))
        except ValueError as error:
            raise ValueError("capturedAtUtc must be an ISO-8601 timestamp") from error
        if captured_at.tzinfo is None or captured_at.utcoffset() != timedelta(0):
            raise ValueError("capturedAtUtc must include a UTC offset")
        value = sample.get("value")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("each sample value must be numeric")
        numeric_value = float(value)
        if not math.isfinite(numeric_value):
            raise ValueError("sample values must be finite")
        run_id = sample["runId"]
        sample_index = sample.get("sampleIndex")
        if (isinstance(sample_index, bool) or not isinstance(sample_index, int) or
                sample_index < 0):
            raise ValueError("each sample requires a nonnegative integer sampleIndex")
        key = (run_id, sample_index)
        if key in sample_indices:
            raise ValueError(f"duplicate sampleIndex {sample_index} in run {run_id}")
        sample_indices.add(key)
        frame_index = sample.get("frameIndex")
        if frame_index is not None and (isinstance(frame_index, bool) or
                                        not isinstance(frame_index, int) or
                                        frame_index < 0):
            raise ValueError("frameIndex must be a nonnegative integer when provided")
        if record["phase"] == "steady-state":
            if frame_index is None:
                raise ValueError("steady-state samples require frameIndex")
            frame_key = (run_id, frame_index)
            if frame_key in measured_frames:
                raise ValueError(
                    f"duplicate frameIndex {frame_index} in run {run_id}")
            measured_frames.add(frame_key)
            frames_by_run.setdefault(run_id, []).append(frame_index)
        values.append(numeric_value)
        run_ids.add(run_id)
        values_by_run.setdefault(run_id, []).append(numeric_value)

    ordered = sorted(values)
    summary: dict[str, float | None] = {
        "min": ordered[0],
        "median": statistics.median(ordered),
        "p50": percentile(ordered, 0.50) if not (is_counter or is_snapshot) else None,
        "p95": percentile(ordered, 0.95)
        if not (is_counter or is_snapshot) and
        len(ordered) >= PERCENTILE_MIN_SAMPLE_COUNTS["p95"] else None,
        "p99": percentile(ordered, 0.99)
        if not (is_counter or is_snapshot) and
        len(ordered) >= PERCENTILE_MIN_SAMPLE_COUNTS["p99"] else None,
        "max": ordered[-1],
    }
    run_summaries: dict[str, dict[str, Any]] = {}
    for run_id, run_values in sorted(values_by_run.items()):
        run_ordered = sorted(run_values)
        run_summary: dict[str, Any] = {
            "sampleCount": len(run_values),
            "min": run_ordered[0],
            "median": statistics.median(run_values),
            "p50": percentile(run_ordered, 0.50)
            if not (is_counter or is_snapshot) else None,
            "p95": percentile(run_ordered, 0.95)
            if not (is_counter or is_snapshot) and
            len(run_ordered) >= PERCENTILE_MIN_SAMPLE_COUNTS["p95"] else None,
            "p99": percentile(run_ordered, 0.99)
            if not (is_counter or is_snapshot) and
            len(run_ordered) >= PERCENTILE_MIN_SAMPLE_COUNTS["p99"] else None,
            "max": run_ordered[-1],
        }
        if record["phase"] == "steady-state":
            run_frames = frames_by_run[run_id]
            run_summary["frameIndexRange"] = [min(run_frames), max(run_frames)]
        run_summaries[run_id] = run_summary
    pair_summaries: dict[str, dict[str, Any]] = {}
    pair_runs: dict[str, set[str]] = {}
    run_pairs: dict[str, set[str]] = {}
    for sample in samples:
        pair_id = sample["pairId"]
        pair_runs.setdefault(pair_id, set()).add(sample["runId"])
        run_pairs.setdefault(sample["runId"], set()).add(pair_id)
    if any(len(pair_ids) != 1 for pair_ids in run_pairs.values()):
        raise ValueError("each runId must map to exactly one pairId")
    if record["phase"] == "steady-state":
        if len(run_ids) < MIN_PAIRED_RUNS:
            raise ValueError(
                f"steady-state requires at least {MIN_PAIRED_RUNS} paired runs")
        for run_id, run_values in values_by_run.items():
            if len(run_values) != STEADY_STATE_SAMPLES_PER_RUN:
                raise ValueError(
                    f"steady-state run {run_id} requires exactly "
                    f"{STEADY_STATE_SAMPLES_PER_RUN} measured frames")
            frame_indices = sorted(frames_by_run[run_id])
            if frame_indices != list(range(
                    frame_indices[0],
                    frame_indices[0] + STEADY_STATE_SAMPLES_PER_RUN)):
                raise ValueError(
                    f"steady-state frameIndex values must be contiguous in run {run_id}")
    if record["phase"] == COLD_COMPILE_PHASE:
        if len(run_ids) < COLD_COMPILE_MIN_INDEPENDENT_RUNS:
            raise ValueError(
                "cold-compile requires at least "
                f"{COLD_COMPILE_MIN_INDEPENDENT_RUNS} independent runs")
        for run_id, run_values in values_by_run.items():
            if len(run_values) != COLD_COMPILE_SAMPLES_PER_RUN:
                raise ValueError(
                    f"cold-compile run {run_id} requires exactly "
                    f"{COLD_COMPILE_SAMPLES_PER_RUN} sample")
    for pair_id, pair_run_ids in sorted(pair_runs.items()):
        if len(pair_run_ids) != 1:
            raise ValueError(f"pairId {pair_id} is assigned to multiple runIds")
        pair_run_id = next(iter(pair_run_ids))
        pair_samples = [sample for sample in samples if sample.get("pairId") == pair_id]
        pair_values = sorted(float(sample["value"]) for sample in pair_samples)
        pair_summary: dict[str, Any] = {
            "runId": pair_run_id,
            "sampleCount": len(pair_samples),
            "min": pair_values[0],
            "median": statistics.median(pair_values),
            "p50": percentile(pair_values, 0.50)
            if not (is_counter or is_snapshot) else None,
            "p95": percentile(pair_values, 0.95)
            if not (is_counter or is_snapshot) and
            len(pair_values) >= PERCENTILE_MIN_SAMPLE_COUNTS["p95"] else None,
            "p99": percentile(pair_values, 0.99)
            if not (is_counter or is_snapshot) and
            len(pair_values) >= PERCENTILE_MIN_SAMPLE_COUNTS["p99"] else None,
            "max": pair_values[-1],
        }
        if record["phase"] == "steady-state":
            pair_frames = [sample["frameIndex"] for sample in pair_samples]
            pair_summary["frameIndexRange"] = [min(pair_frames), max(pair_frames)]
        pair_summaries[pair_id] = pair_summary
    result = {
        "schemaVersion": SCHEMA_VERSION,
        "metric": record["metric"],
        "measurementKind": record["measurementKind"],
        "phase": record["phase"],
        "unit": record["unit"],
        "conditionId": record["conditionId"],
        "context": context,
        "sampleCount": len(values),
        "samples": samples,
        "summary": summary,
        "instrumentation": record["instrumentation"],
        "runIds": sorted(run_ids),
        "runSummaries": run_summaries,
        "pairSummaries": pair_summaries,
    }
    for optional in ("aggregation", "cacheState", "notes"):
        if optional in record:
            result[optional] = record[optional]
    if capture_report is not None:
        report_bytes = capture_report.read_bytes()
        report = json.loads(report_bytes.decode("utf-8"))
        if not isinstance(report, dict):
            raise ValueError("capture report root must be an object")
        report_status = report.get("status", "not-reported")
        if not isinstance(report_status, str) or not report_status.strip():
            raise ValueError("capture report status must be a non-empty string")
        for report_field, context_field in CAPTURE_CONTEXT_FIELDS.items():
            report_value = normalized_capture_context_value(
                report_field, report.get(report_field))
            if report_value is None:
                continue
            if report_value != context[context_field]:
                raise ValueError(
                    f"capture report {report_field} differs from context.{context_field}")
        normalized_capture_fields = {
            field: (normalized_capture_context_value(field, report.get(field)) or
                    "not-reported")
            for field in CAPTURE_CONTEXT_FIELDS
        }
        result["captureEvidence"] = {
            "reportPath": str(capture_report),
            "reportSha256": hashlib.sha256(report_bytes).hexdigest().upper(),
            "status": report_status,
            **normalized_capture_fields,
        }
    return result


def validate_normalized_measurement(record: dict[str, Any], index: int) -> None:
    missing = sorted(OUTPUT_REQUIRED_FIELDS - record.keys())
    if missing:
        raise ValueError(
            f"existing performance measurement {index} is missing: " +
            ", ".join(missing))
    raw_record = {
        field: record[field]
        for field in REQUIRED_RECORD_FIELDS
    }
    for optional in ("aggregation", "cacheState", "notes"):
        if optional in record:
            raw_record[optional] = record[optional]
    recomputed = summarize(raw_record)
    for field in OUTPUT_REQUIRED_FIELDS:
        if record[field] != recomputed[field]:
            raise ValueError(
                f"existing performance measurement {index} has inconsistent {field}")
    capture_evidence = record.get("captureEvidence")
    if capture_evidence is not None:
        if not isinstance(capture_evidence, dict):
            raise ValueError(
                f"existing performance measurement {index} captureEvidence must be an object")
        missing_capture_fields = sorted(
            CAPTURE_EVIDENCE_FIELDS - capture_evidence.keys())
        if missing_capture_fields:
            raise ValueError(
                f"existing performance measurement {index} captureEvidence is missing: " +
                ", ".join(missing_capture_fields))
        for field in ("reportPath", "status", *CAPTURE_CONTEXT_FIELDS.keys()):
            value = capture_evidence[field]
            if not isinstance(value, str) or not value.strip():
                raise ValueError(
                    f"existing performance measurement {index} captureEvidence.{field} "
                    "must be a non-empty string")
        for report_field, context_field in CAPTURE_CONTEXT_FIELDS.items():
            report_value = capture_evidence[report_field]
            if (report_value != "not-reported" and
                    report_value != record["context"][context_field]):
                raise ValueError(
                    f"existing performance measurement {index} captureEvidence."
                    f"{report_field} differs from context.{context_field}")
        digest = capture_evidence["reportSha256"]
        if (not isinstance(digest, str) or len(digest) != 64 or
                any(character not in "0123456789ABCDEFabcdef" for character in digest)):
            raise ValueError(
                f"existing performance measurement {index} capture report hash is invalid")


def compare_paired_records(
    baseline: dict[str, Any], candidate: dict[str, Any]
) -> dict[str, Any]:
    for label, record in (("baseline", baseline), ("candidate", candidate)):
        validate_normalized_measurement(record, 0)
        if not isinstance(record.get("conditionId"), str):
            raise ValueError(f"{label} conditionId is invalid")
    for field in ("metric", "measurementKind", "phase", "unit"):
        if baseline[field] != candidate[field]:
            raise ValueError(f"paired records differ in {field}")
    if baseline["conditionId"] == candidate["conditionId"]:
        raise ValueError("baseline and candidate conditionId must differ")
    if baseline.get("aggregation") != candidate.get("aggregation"):
        raise ValueError("paired records differ in aggregation")
    if (baseline["phase"] == COLD_COMPILE_PHASE and
            baseline.get("cacheState") != candidate.get("cacheState")):
        raise ValueError("paired cold-compile records differ in cacheState")
    if baseline["context"] != candidate["context"]:
        differing_context = sorted(
            field for field in baseline["context"].keys() | candidate["context"].keys()
            if baseline["context"].get(field) != candidate["context"].get(field)
        )
        raise ValueError(
            "paired records differ in context: " + ", ".join(differing_context))

    baseline_pairs = {sample["pairId"] for sample in baseline["samples"]}
    candidate_pairs = {sample["pairId"] for sample in candidate["samples"]}
    if baseline_pairs != candidate_pairs:
        raise ValueError("baseline and candidate pairId sets differ")

    deltas: list[float] = []
    per_pair: dict[str, dict[str, Any]] = {}
    for pair_id in sorted(baseline_pairs):
        if (baseline["phase"] == COLD_COMPILE_PHASE and
                baseline["pairSummaries"][pair_id]["runId"] ==
                candidate["pairSummaries"][pair_id]["runId"]):
            raise ValueError(
                f"cold-compile pair {pair_id} must use distinct process/run identities")
        baseline_samples = [
            sample for sample in baseline["samples"] if sample["pairId"] == pair_id
        ]
        candidate_samples = [
            sample for sample in candidate["samples"] if sample["pairId"] == pair_id
        ]
        def sample_key(sample: dict[str, Any]) -> int:
            key = sample.get("frameIndex") if baseline["phase"] == "steady-state" else sample["sampleIndex"]
            if key is None:
                raise ValueError(f"pair {pair_id} has no comparable sample index")
            return key

        baseline_by_key = {sample_key(sample): sample for sample in baseline_samples}
        candidate_by_key = {sample_key(sample): sample for sample in candidate_samples}
        if (len(baseline_by_key) != len(baseline_samples) or
                len(candidate_by_key) != len(candidate_samples) or
                baseline_by_key.keys() != candidate_by_key.keys()):
            raise ValueError(f"pair {pair_id} sample indices differ")
        pair_deltas = [
            float(candidate_by_key[key]["value"]) -
            float(baseline_by_key[key]["value"])
            for key in sorted(baseline_by_key)
        ]
        deltas.extend(pair_deltas)
        pair_baseline_values = [float(sample["value"]) for sample in baseline_samples]
        pair_candidate_values = [float(sample["value"]) for sample in candidate_samples]
        per_pair[pair_id] = {
            "sampleCount": len(pair_deltas),
            "baselineMedian": statistics.median(pair_baseline_values),
            "candidateMedian": statistics.median(pair_candidate_values),
            "medianDelta": statistics.median(pair_deltas),
            "minDelta": min(pair_deltas),
            "maxDelta": max(pair_deltas),
        }

    ordered_deltas = sorted(deltas)
    is_distribution = baseline["measurementKind"] == "distribution"
    delta_summary = {
        "sampleCount": len(deltas),
        "min": ordered_deltas[0],
        "median": statistics.median(deltas),
        "p50": percentile(ordered_deltas, 0.50) if is_distribution else None,
        "p95": percentile(ordered_deltas, 0.95)
        if is_distribution and
        len(deltas) >= PERCENTILE_MIN_SAMPLE_COUNTS["p95"] else None,
        "p99": percentile(ordered_deltas, 0.99)
        if is_distribution and
        len(deltas) >= PERCENTILE_MIN_SAMPLE_COUNTS["p99"] else None,
        "max": ordered_deltas[-1],
    }
    return {
        "schemaVersion": SCHEMA_VERSION,
        "comparison": "paired-candidate-minus-baseline",
        "metric": baseline["metric"],
        "measurementKind": baseline["measurementKind"],
        "phase": baseline["phase"],
        "unit": baseline["unit"],
        "baselineConditionId": baseline["conditionId"],
        "candidateConditionId": candidate["conditionId"],
        "pairIds": sorted(baseline_pairs),
        "pairCount": len(baseline_pairs),
        "perPair": per_pair,
        "deltaSummary": delta_summary,
    }


def attach_to_evidence_envelope(
    measurement: dict[str, Any], envelope_path: Path
) -> dict[str, Any]:
    envelope = json.loads(envelope_path.read_text(encoding="utf-8"))
    if not isinstance(envelope, dict):
        raise ValueError("evidence envelope root must be an object")
    missing = sorted(EVIDENCE_ENVELOPE_REQUIRED_FIELDS - envelope.keys())
    if missing:
        raise ValueError("evidence envelope is missing: " + ", ".join(missing))
    measurements = envelope["performanceMeasurements"]
    if not isinstance(measurements, list):
        raise ValueError("evidence envelope performanceMeasurements must be an array")
    for index, existing in enumerate(measurements):
        if not isinstance(existing, dict):
            raise ValueError(
                f"existing performance measurement {index} must be an object")
        validate_normalized_measurement(existing, index)
    measurements.append(measurement)
    return envelope


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        stream.write(encoded)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path,
                        help="raw measurement JSON object")
    parser.add_argument("--compare-baseline", type=Path,
                        help="normalized baseline record for paired comparison")
    parser.add_argument("--compare-candidate", type=Path,
                        help="normalized candidate record for paired comparison")
    parser.add_argument("--output", type=Path,
                        help="write the normalized record; stdout when omitted")
    parser.add_argument("--capture-report", type=Path,
                        help="optionally link a related capture report and its hash")
    parser.add_argument("--append-to-evidence-record", type=Path,
                        help="attach the measurement to a complete evidence envelope")
    args = parser.parse_args()
    try:
        compare_mode = (args.compare_baseline is not None or
                        args.compare_candidate is not None)
        if compare_mode and (args.compare_baseline is None or
                             args.compare_candidate is None or args.input is not None or
                             args.capture_report is not None or
                             args.append_to_evidence_record is not None):
            raise ValueError(
                "paired comparison requires both comparison records and cannot be combined with raw-input options")
        if not compare_mode and args.input is None:
            raise ValueError("--input is required outside paired comparison mode")
        if args.output is not None:
            protected_inputs = ([args.compare_baseline, args.compare_candidate]
                                if compare_mode else [args.input])
            if args.capture_report is not None:
                protected_inputs.append(args.capture_report)
            if args.append_to_evidence_record is not None:
                protected_inputs.append(args.append_to_evidence_record)
            output_identity = args.output.resolve(strict=False)
            if any(path.resolve(strict=False) == output_identity
                   for path in protected_inputs):
                raise ValueError("output path must differ from every input path")
        if compare_mode:
            baseline = json.loads(args.compare_baseline.read_text(encoding="utf-8"))
            candidate = json.loads(args.compare_candidate.read_text(encoding="utf-8"))
            if not isinstance(baseline, dict) or not isinstance(candidate, dict):
                raise ValueError("paired comparison inputs must be JSON objects")
            result = compare_paired_records(baseline, candidate)
        else:
            payload = json.loads(args.input.read_text(encoding="utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("input root must be an object")
            result = summarize(payload, args.capture_report)
            if args.append_to_evidence_record is not None:
                result = attach_to_evidence_envelope(
                    result, args.append_to_evidence_record)
        if args.output:
            write_json(args.output, result)
        else:
            sys.stdout.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as error:
        print(f"performance evidence error: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
