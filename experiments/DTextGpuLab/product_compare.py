"""Compare D upload/transition and diagnostic I/O modes in the same Release binary."""
from pathlib import Path
import argparse
import json
import os
import re
from statistics import median
import subprocess
import sys


def sample(exe, folder, native, background, profile, inline):
    env = dict(os.environ, ARTIFACT_D_WINDOW_FRAMES=str(native), ARTIFACT_D_INLINE_QUADS=str(inline),
               ARTIFACT_ASYNC_BRIDGE=str(background), ARTIFACT_D_PRIMITIVES="1",
               ARTIFACT_VIDEO_PREVIEW_PROFILE_SETUP=str(int(profile)))
    log = Path(env["APPDATA"])/"Logs/artifact.log"
    offset = log.stat().st_size if log.exists() else 0
    command = [sys.executable, str(Path(__file__).with_name("product_playback.py")),
               str(exe), str(folder), "--fps", "60"]
    if profile:
        command.append("--trace")
    subprocess.run(command, env=env, check=True, stdout=subprocess.DEVNULL)
    with log.open("rb") as stream:
        stream.seek(offset)
        events = stream.read()
    record = json.loads((folder/"product-playback.json").read_text())
    record.update(folder=folder.name, requestedNative=native, requestedBackground=background, requestedInline=inline)
    for pattern, names in [
        (rb"processNativeQuadDraws (\d+) lines (\d+) triangles (\d+) strips (\d+)",
         ("quads", "lines", "triangles", "strips")),
        (rb"\[DFrames\] lists (\d+) uploads (\d+) spills (\d+) quadUploads (\d+)",
         ("lists", "uploads", "spills", "quadUploads"))]:
        rows = re.findall(pattern, events)
        if len(rows) != 1:
            raise ValueError(f"Missing or ambiguous window counters in {folder}")
        record.update(zip(names, map(int, rows[0])))
    acquire = re.search(rb"quadUploads \d+ acquire (\d+) depthTransitions (\d+)", events)
    bundles = re.search(rb"depthTransitions \d+ bundles (\d+)", events)
    record["bundles"] = int(bundles[1]) if bundles else 0
    if acquire:
        record.update(acquire=int(acquire[1]), depthTransitions=int(acquire[2]))
    if bool(record["lists"]) != bool(native):
        raise ValueError("Window mode disagrees with requested setting. Check ArtifactStartup.json.")
    if profile:
        trace = (folder/"stderr.log").read_bytes()
        bridge = re.search(rb"\[BridgeProfile\] async=(\d+) snapshots=(\d+) coalesced=(\d+) maxBuildUs=(\d+) maxSaveUs=(\d+)", trace)
        if bridge:
            record.update(zip(("background", "snapshots", "coalesced", "maxBuildUs", "maxSaveUs"),
                              map(int, bridge.groups())))
            if record["background"] != background:
                raise ValueError("Bridge mode overridden")
        delays = [int(x) for x in re.findall(rb"\[DPlaybackSlow\] us=(\d+) event=1 receiver=QObject parent=ArtifactMainWindow", trace)]
        record.update(slowTimers=len(delays), maxSlowTimerUs=max(delays, default=0))
        for key in ("queuedMs", "directLayerBoundaryMs", "presentMs", "totalMs"):
            values = [float(x) for x in re.findall(rb"\b"+key.encode()+rb"=([\d.]+)", trace)]
            if values:
                record["median_"+key] = median(values)
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("exe", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--profile", action="store_true")
    parser.add_argument("--compare-inline", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    modes = [(1, 0), (1, 1), (1, 1), (1, 0)] if args.profile else [
        (0, 1), (1, 1), (1, 1), (0, 1), (0, 1), (1, 1)]
    records = []
    for i, (native, background) in enumerate(modes, 1):
        inline = 1
        if args.compare_inline:
            inline, native, background = (background if args.profile else native), 1, 1
        result = sample(args.exe, args.output/f"run-{i}", native, background, args.profile, inline)
        records.append(result)
        print(i, native, background, result["observedFps"], result["guiFramesPerSecond"],
              result["lists"], result["uploads"], result["quadUploads"],
              result.get("maxSaveUs"), result.get("maxSlowTimerUs"), flush=True)
        (args.output/"comparison.json").write_text(json.dumps(records, indent=2)+"\n")


if __name__ == "__main__":
    main()
