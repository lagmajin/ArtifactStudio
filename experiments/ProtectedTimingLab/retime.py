"""Generate a timing report and an ArtifactStudio JSON variant for the lab."""

import argparse
import json
from fractions import Fraction
from pathlib import Path

from preflight import demo_preflight


def allocate_durations(segments, target):
    if any(not 1 <= segment["minimum"] <= segment["frames"] for segment in segments):
        raise ValueError("各区間には 1 フレーム以上の有効な最短尺が必要です。")
    durations = [segment["frames"] for segment in segments]
    original = sum(durations)
    minimum = sum(segment["minimum"] for segment in segments)
    if target < minimum:
        limits = "、".join(f'{s["label"]} {s["minimum"]}f' for s in segments)
        raise ValueError(f"指定尺まであと {minimum - target}f 必要です。区間の下限は {limits}。")
    if target > original:
        raise ValueError(f"指定尺は元の尺 {original}f 以下にしてください。")

    remaining = original - target
    priorities = sorted({
        segment["priority"] for segment in segments
        if segment["minimum"] < segment["frames"]
    })
    for priority in priorities:
        capacities = {
            index: segment["frames"] - segment["minimum"]
            for index, segment in enumerate(segments)
            if segment.get("priority") == priority
        }
        capacity = sum(capacities.values())
        reduction = min(remaining, capacity)
        if not reduction:
            break
        shares = {
            index: divmod(reduction * available, capacity)
            for index, available in capacities.items()
        }
        for index, (whole_frames, _) in shares.items():
            durations[index] -= whole_frames
        undistributed = reduction - sum(share[0] for share in shares.values())
        order = sorted(shares, key=lambda index: (-shares[index][1], index))
        for index in order[:undistributed]:
            durations[index] -= 1
        remaining -= reduction
    return durations


def map_frame(frame, report):
    for interval in report:
        start, end = interval["source"]
        if start <= frame < end:
            output_start, output_end = interval["output"]
            offset = Fraction(frame - start, end - start) * (output_end - output_start)
            rounded_offset = int(offset + Fraction(1, 2))
            return min(output_start + rounded_offset, output_end - 1)
    raise ValueError(f"フレーム {frame} がコンポジションの範囲外です。")


def plan_transform_keys(layer, frame_rate, report):
    updates = []
    for name, channel in layer["transform"].get("channels", {}).items():
        occupied = set()
        for key in channel.get("keyframes", []):
            frame = Fraction(key["timeValue"], key["timeScale"]) * frame_rate
            mapped = map_frame(frame, report)
            if mapped in occupied:
                raise ValueError(f'{layer["name"]} の {name} でキーが {mapped}f に衝突します。')
            occupied.add(mapped)
            updates.append((key, mapped))
    return updates


def retime_fixture(project, timing, target):
    composition = next(
        composition for composition in project["compositions"]
        if composition["id"] == timing["compositionId"]
    )
    segments = timing["segments"]
    durations = allocate_durations(segments, target)
    frame_range = composition["frameRange"]
    source = output = frame_range["start"]
    boundaries = {source: output}
    report = []
    for segment, duration in zip(segments, durations, strict=True):
        report.append({
            "label": segment["label"],
            "source": [source, source + segment["frames"]],
            "output": [output, output + duration],
            "removedFrames": segment["frames"] - duration,
        })
        source += segment["frames"]
        output += duration
        boundaries[source] = output
    if source != frame_range["end"] + 1:
        raise ValueError("区間の合計尺がコンポジションと一致しません。")

    # The fixture's layer boundaries are aligned with the timing segments.
    frame_rate = composition["frameRate"]
    key_updates = []
    for layer in composition["layers"]:
        for key in ("inPoint", "outPoint"):
            if layer[key] not in boundaries:
                raise ValueError(f'{layer["name"]} の {key} が区間境界にありません。')
        key_updates.extend(plan_transform_keys(layer, frame_rate, report))
    for layer in composition["layers"]:
        layer["inPoint"] = boundaries[layer["inPoint"]]
        layer["outPoint"] = boundaries[layer["outPoint"]]
    for key, mapped in key_updates:
        key["timeValue"] = mapped
        key["timeScale"] = frame_rate
    frame_range["end"] = output - 1
    project["name"] = f"Protected Timing — {target}f"
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frames", type=int, help="出力フレーム数")
    parser.add_argument("--output", type=Path, help="バリアントの保存先。省略時は差分を表示。")
    parser.add_argument("--preflight-demo", action="store_true", help="試作用の横・縦レイアウトの重なりも表示。")
    parser.add_argument("--portrait-title-x", type=int, default=124, help="検査用の縦版タイトルの X 座標。")
    args = parser.parse_args()
    lab = Path(__file__).resolve().parent
    project = json.loads((lab / "spot-15s.json").read_text(encoding="utf-8"))
    timing = json.loads((lab / "timing.json").read_text(encoding="utf-8"))
    try:
        report = retime_fixture(project, timing, args.frames)
        result = report
        if args.preflight_demo:
            result = {"timing": report, "layouts": demo_preflight(project, timing, args.portrait_title_x)}
        if args.output:
            with args.output.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(json.dumps(project, ensure_ascii=False, indent=2) + "\n")
    except (ValueError, OSError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
