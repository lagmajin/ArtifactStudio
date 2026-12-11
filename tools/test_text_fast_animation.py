#!/usr/bin/env python3
"""Export a fast-slamming text title through Artifact's render queue.

Complements test_text_animation_video.py (slow complex-script waves): this
fixture slams the whole layer in within five frames (~166 px/frame at comp
scale) with a two-frames-per-character glyph stagger, then settles. OpenCV
decodes the MP4 and asserts entry displacement, monotonic approach, settle
stability, early-frame stagger narrowing, and absence of a left-edge ghost.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time


class FastAnimationError(RuntimeError):
    def __init__(self, message: str, diagnostics: dict[str, object]):
        super().__init__(message)
        self.diagnostics = diagnostics


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", required=True, type=Path,
                        help="ArtifactUiTest.exe path")
    parser.add_argument("--output-dir", required=True, type=Path,
                        help="directory for the MP4 and analysis artifacts")
    parser.add_argument("--timeout-seconds", type=float, default=300.0,
                        help="maximum time for render queue export (default: 300)")
    parser.add_argument("--backend", choices=("gpu", "cpu"), default="gpu",
                        help="render queue backend (default: gpu)")
    parser.add_argument("--encoder", choices=("auto", "native", "pipe"),
                        default="auto", help="video encoder backend")
    return parser.parse_args()


def analyze_video(video_path: Path, artifact_dir: Path) -> dict[str, object]:
    try:
        import cv2
        import numpy as np
    except ImportError as error:
        raise RuntimeError(
            "image analysis requires Python packages opencv-python and numpy"
        ) from error

    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        raise RuntimeError(f"OpenCV could not decode the MP4: {video_path}")
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = float(capture.get(cv2.CAP_PROP_FPS))
    frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    fourcc = int(capture.get(cv2.CAP_PROP_FOURCC))
    codec = "".join(chr((fourcc >> (8 * index)) & 0xFF) for index in range(4))
    if width != 640 or height != 360:
        capture.release()
        raise RuntimeError(f"unexpected video dimensions: {width}x{height}")
    if not np.isfinite(fps) or abs(fps - 30.0) > 0.05 or frame_count != 90:
        capture.release()
        raise RuntimeError(
            f"unexpected video timing: fps={fps:.3f}, frames={frame_count}"
        )
    if codec.lower() not in {"avc1", "h264", "x264"}:
        capture.release()
        raise RuntimeError(f"expected H.264 MP4 video, decoded fourcc={codec!r}")

    sample_indices = [0, 2, 4, 6, 9, 12, 20, 45, 89]
    frames: list[tuple[int, object]] = []
    for target in sample_indices:
        capture.set(cv2.CAP_PROP_POS_FRAMES, target)
        ok, frame = capture.read()
        if not ok or frame is None:
            capture.release()
            raise RuntimeError(f"could not decode sampled frame {target}")
        frames.append((target, frame))
    capture.release()

    artifact_dir.mkdir(parents=True, exist_ok=True)
    observations: list[dict[str, object]] = []
    masks: dict[int, object] = {}
    for ordinal, (frame_index, frame) in enumerate(frames):
        corner_pixels = np.concatenate((
            frame[:12, :12].reshape(-1, 3),
            frame[:12, -12:].reshape(-1, 3),
            frame[-12:, :12].reshape(-1, 3),
            frame[-12:, -12:].reshape(-1, 3),
        ), axis=0)
        background = np.median(corner_pixels, axis=0)
        color_distance = np.linalg.norm(frame.astype(np.float32) - background, axis=2)
        mask = color_distance > 42
        masks[frame_index] = mask
        ys, xs = np.where(mask)
        if xs.size < 500:
            raise RuntimeError(
                f"frame {frame_index} contains too little detected text "
                f"({xs.size} foreground pixels)"
            )
        frame_path = artifact_dir / f"sample_{ordinal:02d}_frame_{frame_index:04d}.png"
        if not cv2.imwrite(str(frame_path), frame):
            raise RuntimeError(f"could not write diagnostic frame {frame_path}")
        observations.append({
            "frame": frame_index,
            "foreground_pixels": int(xs.size),
            "bbox": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())],
            "centroid": [float(xs.mean()), float(ys.mean())],
            "ink_width": int(xs.max()) - int(xs.min()),
            "sample_image": frame_path.name,
        })

    by_frame = {item["frame"]: item for item in observations}
    diagnostics: dict[str, object] = {"sampled_frames": observations}

    def centroid_x(frame: int) -> float:
        return float(by_frame[frame]["centroid"][0])

    def centroid_y(frame: int) -> float:
        return float(by_frame[frame]["centroid"][1])

    def ink_width(frame: int) -> int:
        return int(by_frame[frame]["ink_width"])

    # Entry displacement: the layer slams from off-screen left to center
    # within five frames, so the visible centroid must travel far, fast.
    entry_displacement = centroid_x(6) - centroid_x(0)
    diagnostics["entry_displacement_px"] = entry_displacement
    if centroid_x(0) > 0.35 * width:
        raise FastAnimationError(
            f"frame 0 text centroid should start near the left edge, "
            f"got x={centroid_x(0):.1f} of {width}",
            diagnostics,
        )
    if entry_displacement < 0.20 * width:
        raise FastAnimationError(
            f"entry travel too small for a fast slam: "
            f"{entry_displacement:.1f}px between frames 0 and 6",
            diagnostics,
        )

    # Monotonic approach during the slam (small tolerance for glyph shaping).
    approach = [centroid_x(f) for f in (0, 2, 4, 6)]
    for previous, current in zip(approach, approach[1:]):
        if current < previous - 6.0:
            raise FastAnimationError(
                f"centroid moved backwards during entry: {approach}",
                diagnostics,
            )

    # Settle: after frame 12 the title must be stationary.
    settle_dx = abs(centroid_x(89) - centroid_x(12))
    settle_dy = abs(centroid_y(89) - centroid_y(12))
    diagnostics["settle_drift_px"] = [settle_dx, settle_dy]
    if settle_dx > 20.0 or settle_dy > 20.0:
        raise FastAnimationError(
            f"text did not settle by frame 12 (drift to frame 89: "
            f"dx={settle_dx:.1f}px, dy={settle_dy:.1f}px)",
            diagnostics,
        )

    # Per-glyph stagger: at frame 2 later glyphs are still transparent or
    # displaced, so the ink span must be measurably narrower than settled.
    early_ratio = ink_width(2) / max(1, ink_width(12))
    diagnostics["early_ink_width_ratio"] = early_ratio
    if early_ratio > 0.85:
        raise FastAnimationError(
            f"frame 2 ink width should still be narrowing "
            f"(ratio vs frame 12: {early_ratio:.2f})",
            diagnostics,
        )

    # No ghost at the entry edge once settled.
    final_mask = masks[89]
    strip = final_mask[:, : int(0.12 * width)]
    ghost_ratio = float(strip.sum()) / max(1.0, float(final_mask.sum()))
    diagnostics["left_edge_ghost_ratio"] = ghost_ratio
    if ghost_ratio > 0.03:
        raise FastAnimationError(
            f"settled frame retains ink at the left entry edge "
            f"(ghost ratio {ghost_ratio:.3f})",
            diagnostics,
        )

    return {
        "status": "passed",
        "video": str(video_path),
        "codec_fourcc": codec,
        "width": width,
        "height": height,
        "fps": fps,
        "decoded_frames": frame_count,
        "sampled_frames": observations,
        "entry_displacement_px": entry_displacement,
        "settle_drift_px": [settle_dx, settle_dy],
        "early_ink_width_ratio": early_ratio,
        "left_edge_ghost_ratio": ghost_ratio,
        "checks": [
            "MP4 decodes with the expected dimensions, frame rate, and count",
            "text centroid starts near the left edge and travels >20% width by frame 6",
            "centroid approach is monotonic during the slam",
            "text is stationary between frames 12 and 89",
            "frame 2 ink span is narrower than settled (glyph stagger)",
            "no ghost ink remains at the left edge after settling",
        ],
    }


def main() -> int:
    args = parse_args()
    try:
        import cv2  # noqa: F401
        import numpy  # noqa: F401
    except ImportError as error:
        print("test_text_fast_animation: image analysis requires "
              "opencv-python and numpy", file=sys.stderr)
        return 2
    exe_path = args.exe.expanduser().resolve()
    if not exe_path.is_file():
        print(f"test_text_fast_animation: executable not found: {exe_path}",
              file=sys.stderr)
        return 2

    run_name = f"text-fast-animation-{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}"
    artifact_dir = args.output_dir.expanduser().resolve() / run_name
    artifact_dir.mkdir(parents=True, exist_ok=False)
    video_path = artifact_dir / "fast_title_animation.mp4"
    result_path = artifact_dir / "app_result.json"
    app_log_path = artifact_dir / "app.log"
    report_path = artifact_dir / "visual_analysis.json"
    project_root = artifact_dir / "project"
    appdata_root = artifact_dir / "appdata"
    project_root.mkdir()
    appdata_root.mkdir()

    environment = os.environ.copy()
    for fixture_flag in (
        "ARTIFACT_UI_TEST_TIMELINE",
        "ARTIFACT_UI_TEST_CURVE_EDITOR",
        "ARTIFACT_UI_TEST_RENDER_MANAGER",
        "ARTIFACT_UI_TEST_CONTENTS_VIEWER",
        "ARTIFACT_UI_TEST_CONTENTS_VIEWER_PATH",
        "ARTIFACT_UI_TEST_AUDIO_MIXER",
        "ARTIFACT_UI_TEST_AUDIO_MIXER_AUDIO_PATH",
        "ARTIFACT_UI_TEST_TEXT_ANIMATION_VIDEO",
        "ARTIFACT_UI_TEST_CLONER",
        "ARTIFACT_UI_TEST_COMPONENTS",
        "ARTIFACT_UI_TEST_COMPONENT",
        "ARTIFACT_UI_TEST_COMPONENTS_RESULT_PATH",
        "ARTIFACT_UI_TEST_COMPONENTS_NO_WINDOW",
        "ARTIFACT_UI_TEST_TRACKER",
    ):
        environment.pop(fixture_flag, None)
    environment["ARTIFACT_UI_TEST_TEXT_FAST_ANIMATION"] = "1"
    environment["ARTIFACT_UI_TEST_TEXT_FAST_ANIMATION_BACKEND"] = args.backend
    environment["ARTIFACT_UI_TEST_TEXT_FAST_ANIMATION_ENCODER"] = args.encoder
    environment["ARTIFACT_UI_TEST_TEXT_FAST_ANIMATION_OUTPUT"] = str(video_path)
    environment["ARTIFACT_UI_TEST_TEXT_FAST_ANIMATION_RESULT"] = str(result_path)
    environment["ARTIFACT_UI_TEST_FORCE_SHUTDOWN"] = "1"
    environment["ARTIFACT_UI_TEST_PROJECT_ROOT"] = str(project_root)
    environment["APPDATA"] = str(appdata_root)
    environment["LOCALAPPDATA"] = str(appdata_root)
    try:
        completed = subprocess.run(
            [str(exe_path), "--lang", "en"],
            cwd=exe_path.parent,
            env=environment,
            capture_output=True,
            text=True,
            timeout=args.timeout_seconds,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        app_log_path.write_text(
            (error.stdout or "") + "\n--- stderr ---\n" + (error.stderr or ""),
            encoding="utf-8", errors="replace")
        print(f"test_text_fast_animation: app timed out after "
              f"{args.timeout_seconds:.0f}s; artifacts: {artifact_dir}",
              file=sys.stderr)
        if error.stdout:
            print(error.stdout[-6000:], file=sys.stderr)
        if error.stderr:
            print(error.stderr[-6000:], file=sys.stderr)
        return 1

    app_log_path.write_text(
        completed.stdout + "\n--- stderr ---\n" + completed.stderr,
        encoding="utf-8", errors="replace")

    if completed.returncode != 0:
        print(f"test_text_fast_animation: app exited {completed.returncode}; "
              f"artifacts: {artifact_dir}", file=sys.stderr)
        print(completed.stdout[-6000:], file=sys.stderr)
        print(completed.stderr[-6000:], file=sys.stderr)
        return 1
    if not result_path.is_file():
        print("test_text_fast_animation: app did not write its result marker; "
              f"artifacts: {artifact_dir}", file=sys.stderr)
        print(completed.stdout[-6000:], file=sys.stderr)
        print(completed.stderr[-6000:], file=sys.stderr)
        return 1

    app_result = json.loads(result_path.read_text(encoding="utf-8"))
    if app_result.get("status") != "passed" or not video_path.is_file():
        print(f"test_text_fast_animation: render queue failed: {app_result}; "
              f"artifacts: {artifact_dir}", file=sys.stderr)
        print(completed.stderr[-6000:], file=sys.stderr)
        return 1

    try:
        if app_result.get("animator_count") != 3:
            raise RuntimeError(
                "fixture did not report the expected three-animator stack: "
                f"count={app_result.get('animator_count')}"
            )
        report = analyze_video(video_path, artifact_dir)
    except RuntimeError as error:
        report = {"status": "failed", "reason": str(error),
                  "video": str(video_path), "app_result": app_result}
        if isinstance(error, FastAnimationError):
            report["diagnostics"] = error.diagnostics
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"test_text_fast_animation: {error}; artifacts: {artifact_dir}",
              file=sys.stderr)
        return 1
    report["app_result"] = app_result
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Fast text animation passed. Report: {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
