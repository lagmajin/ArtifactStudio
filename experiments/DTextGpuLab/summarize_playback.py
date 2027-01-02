"""Summarize timed Artifact GUI runs without conflating timeline ticks with presents."""
import json
import sys
from pathlib import Path


def summarize(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    samples = data["samples"]
    if len(samples) < 2:
        raise ValueError("At least two samples are required")
    first, last = samples[0], samples[-1]
    seconds = (last["elapsedMs"] - first["elapsedMs"]) / 1000
    if seconds <= 0:
        raise ValueError("Invalid sampling window")
    result = {"run": path.parent.name, "layers": data["layersPerComposition"],
              "target": data["fps"], "seconds": seconds, "passed": data["passed"]}
    for field in ("nativePresents", "nativeBlends", "nativeDepthClears", "observedPresentedFrames"):
        values = [sample[field] for sample in samples]
        if any(b < a for a, b in zip(values, values[1:])):
            raise ValueError(f"{field} reset during sampling")
        result[field] = values[-1] - values[0]
        result[field + "PerSecond"] = round(result[field]/seconds, 2)
    # A looped timeline can wrap. Do not infer a rate across discontinuities.
    frames = [sample["frame"] for sample in samples]
    if all(b >= a for a, b in zip(frames, frames[1:])):
        result["timelineFramesPerSecond"] = round((frames[-1] - frames[0])/seconds, 2)
    result["reportedDrops"] = last["droppedFrames"]
    result["stalledSamples"] = data["stalledSamples"]
    return result


if __name__ == "__main__":
    for filename in sys.argv[1:]:
        print(json.dumps(summarize(Path(filename)), ensure_ascii=False))
