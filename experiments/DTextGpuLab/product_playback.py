"""Run the opt-in Artifact.exe fixture. The counters are process-wide DXGI submissions."""
import argparse
import ctypes
from ctypes import wintypes
import time
import json
import os
from pathlib import Path
import re
import subprocess


def summarize(log):
    matches = re.findall(
        rb"\[DPlaybackProbe\] layers=(\d+) ms=(\d+) frames=(-?\d+) presents=(\d+) depth=(\d+)", log)
    if len(matches) != 1 or b"[DPlaybackProbe] measured=1" not in log:
        raise ValueError("Product playback was not verified. Inspect the process logs.")
    layers, ms, frames, presents, clears = map(int, matches[0])
    if layers != 100 or ms < 8000 or frames <= 0 or presents <= 0:
        raise ValueError("Invalid or incomplete measurement")
    playback = re.findall(rb"\[DPlaybackProbe\] fps=(\d+) observed=(\d+) dropped=(\d+)", log)
    if len(playback) != 1:
        raise ValueError("Missing presentation observer")
    fps, observed, dropped = map(int, playback[0])
    if not 0 < observed <= presents or fps not in (30, 60):
        raise ValueError("Invalid presentation observer")
    windows = re.findall(rb"\[DPlaybackWindow\] second=(\d+) frames=(\d+)", log)
    mixed = b"[DMixed] solids=99 video=1 effect=invert seconds=120" in log
    seconds = 120 if mixed else 8
    if ms < seconds * 1000 or (mixed and not windows):
        raise ValueError("Incomplete timed run")
    if windows and [int(i) for i, _ in windows] != list(range(seconds)):
        raise ValueError("Incomplete playback windows")
    counts = [int(n) for _, n in windows]
    if sum(counts) > observed:
        raise ValueError("Inconsistent playback windows")
    return dict(targetFps=fps, observedPresentedFrames=observed, droppedFrames=dropped,
                guiFramesPerSecond=counts,
                everySecondAtTarget=(min(counts) >= fps and dropped == 0 and
                                     observed*1000 >= fps*ms) if counts else None,
                atTargetFps=observed*1000 >= fps*ms,
                observedFps=round(observed*1000/ms, 3), atLeast30Fps=observed*1000 >= 30*ms,
                layers=layers, elapsedMs=ms, timelineFrames=frames, nativePresents=presents,
                nativeDepthClears=clears, timelineFramesPerSecond=round(frames*1000/ms, 3),
                nativePresentsPerSecond=round(presents*1000/ms, 3),
                atLeast30SubmissionsPerSecond=presents*1000 >= 30*ms)


def wait_for_probe(proc, log):
    # Some Qt versions discard a Quit event queued before exec(). Request a
    # normal close only on this child's enabled editor after the fixture stops.
    deadline = time.monotonic() + 360
    user = ctypes.WinDLL("user32", use_last_error=True)
    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user.EnumWindows.argtypes = (callback, wintypes.LPARAM)
    user.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
    user.IsWindowEnabled.argtypes = user.IsWindowVisible.argtypes = (wintypes.HWND,)
    user.GetWindowTextW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
    user.PostMessageW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

    @callback
    def close_editor(window, unused):
        pid = wintypes.DWORD()
        user.GetWindowThreadProcessId(window, ctypes.byref(pid))
        if pid.value == proc.pid and user.IsWindowVisible(window) and user.IsWindowEnabled(window):
            title = ctypes.create_unicode_buffer(512)
            user.GetWindowTextW(window, title, len(title))
            if title.value.startswith("Artifact ") and proc.poll() is None:
                return not user.PostMessageW(window, 0x0010, 0, 0)
        return True

    while proc.poll() is None and time.monotonic() < deadline:
        if b"[DPlaybackProbe] measured=" in log.read_bytes():
            try:
                return proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                user.EnumWindows(close_editor, 0)
                break
        time.sleep(0.5)
    return proc.wait(timeout=90)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("exe", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--fps", type=int, default=30, choices=(30, 60))
    parser.add_argument("--trace", action="store_true", help="Report GUI event deliveries over 25 ms")
    parser.add_argument("--video", type=Path, help="122s or longer test video with Invert, replacing one solid")
    args = parser.parse_args()
    exe = args.exe.resolve(strict=True)
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    env = os.environ.copy()
    vcpkg = Path("C:/vcpkg/installed/x64-windows")
    if exe.parent.name.lower() == "debug":
        vcpkg /= "debug"
    env["PATH"] = os.pathsep.join([str(exe.parent), str(vcpkg/"bin"), env["PATH"]])
    env["QT_PLUGIN_PATH"] = str(vcpkg/"Qt6/plugins")
    env["QT_QPA_PLATFORM_PLUGIN_PATH"] = str(vcpkg/"Qt6/plugins/platforms")
    env["QT_QPA_PLATFORM"] = "windows"
    with (out/"stdout.log").open("wb") as stdout, (out/"stderr.log").open("wb") as stderr:
        command = [str(exe), "--renderer", "dx12", "--d-playback-probe"]
        if args.fps == 60:
            command.append("--d-playback-60")
        if args.video:
            command.append("--d-playback-video=" + str(args.video.resolve(strict=True)))
        if args.trace:
            command.append("--d-playback-trace")
        proc = subprocess.Popen(command,
                                cwd=exe.parent, env=env, stdout=stdout, stderr=stderr)
        print("Artifact PID", proc.pid, flush=True)
        code = wait_for_probe(proc, out/"stderr.log")
    if code:
        raise RuntimeError(f"Artifact exit code {code}")
    result = summarize((out/"stderr.log").read_bytes())
    if args.video:
        decode = re.search(rb"\[DMixed\] decode=([^\r\n]+)", (out/"stderr.log").read_bytes())
        if not decode or len(result["guiFramesPerSecond"]) != 120:
            raise ValueError("Missing video diagnostics")
        result.update(video=args.video.name, effect="invert", decode=decode[1].decode(errors="replace"))
    if result["targetFps"] != args.fps:
        raise ValueError("Unexpected timeline rate")
    result["executable"] = str(exe)
    result["trace"] = args.trace
    report = json.dumps(result, indent=2)
    (out/"product-playback.json").write_text(report+"\n", encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
