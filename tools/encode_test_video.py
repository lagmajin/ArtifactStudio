#!/usr/bin/env python3
"""Encode numbered PNG frames as a lossless FFV1/Matroska test video.

The PNG sequence remains the pixel-comparison source of truth. The Matroska
file is a compact, time-based review artifact for test captures.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any


_FRAME_TOKEN = re.compile(r"%(?:0\d+)?d")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def encode_png_sequence(
    input_pattern: str | Path,
    output_path: str | Path,
    *,
    fps: float,
    frame_count: int,
    start_number: int = 0,
    ffmpeg_path: str | Path | None = None,
    overwrite: bool = False,
    timeout_seconds: float = 300.0,
) -> dict[str, Any]:
    """Encode an image2-style numbered PNG sequence to lossless FFV1 video.

    ``input_pattern`` must contain one printf-style integer token such as
    ``frame_%04d.png``. The requested frame range is checked before FFmpeg is
    launched. A sibling temporary file is encoded first, so a failed encode
    does not replace an existing output.
    """
    pattern = str(Path(input_pattern).expanduser().resolve())
    target = Path(output_path).expanduser().resolve()
    tokens = _FRAME_TOKEN.findall(pattern)
    if len(tokens) != 1 or pattern.count("%") != 1:
        return {"available": True, "encoded": False,
                "reason": "input pattern must contain exactly one %d frame token"}
    if target.suffix.lower() != ".mkv":
        return {"available": True, "encoded": False,
                "reason": "lossless FFV1 output must use the .mkv extension"}
    if not math.isfinite(fps) or fps <= 0.0:
        return {"available": True, "encoded": False,
                "reason": "fps must be finite and positive"}
    if frame_count < 2:
        return {"available": True, "encoded": False,
                "reason": "frame_count must be at least 2"}
    if start_number < 0:
        return {"available": True, "encoded": False,
                "reason": "start_number must be non-negative"}
    if not math.isfinite(timeout_seconds) or timeout_seconds <= 0.0:
        return {"available": True, "encoded": False,
                "reason": "timeout_seconds must be finite and positive"}
    if target.exists() and not overwrite:
        return {"available": True, "encoded": False,
                "reason": f"output already exists: {target}"}

    missing_frames = [
        pattern % frame_number
        for frame_number in range(start_number, start_number + frame_count)
        if not Path(pattern % frame_number).is_file()
    ]
    if missing_frames:
        return {"available": True, "encoded": False,
                "reason": "numbered PNG sequence is incomplete",
                "missing_frames": missing_frames[:20]}

    ffmpeg = shutil.which(str(ffmpeg_path)) if ffmpeg_path else shutil.which("ffmpeg")
    if not ffmpeg:
        return {"available": False, "encoded": False,
                "reason": "ffmpeg executable not found",
                "source_frames": "lossless PNG; pixel checks can use these directly"}

    target.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{target.stem}.", suffix=".mkv", dir=target.parent)
    os.close(descriptor)
    temporary = Path(temporary_name)
    command = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
        "-framerate", format(fps, ".15g"),
        "-start_number", str(start_number),
        "-i", pattern,
        "-frames:v", str(frame_count),
        "-an", "-c:v", "ffv1", "-level", "3", "-pix_fmt", "bgra",
        "-f", "matroska", str(temporary),
    ]
    try:
        completed = subprocess.run(
            command, capture_output=True, text=True, check=False,
            timeout=timeout_seconds)
    except subprocess.TimeoutExpired:
        temporary.unlink(missing_ok=True)
        return {"available": True, "encoded": False,
                "reason": f"ffmpeg timed out after {timeout_seconds:g} seconds"}
    except OSError as error:
        temporary.unlink(missing_ok=True)
        return {"available": False, "encoded": False,
                "reason": f"could not launch ffmpeg: {error}"}

    if completed.returncode != 0:
        temporary.unlink(missing_ok=True)
        return {"available": True, "encoded": False,
                "reason": f"ffmpeg exited with {completed.returncode}",
                "stderr": completed.stderr.strip()}
    if not temporary.is_file() or temporary.stat().st_size == 0:
        temporary.unlink(missing_ok=True)
        return {"available": True, "encoded": False,
                "reason": "ffmpeg reported success without writing a video"}

    try:
        if target.exists() and not overwrite:
            temporary.unlink(missing_ok=True)
            return {"available": True, "encoded": False,
                    "reason": f"output appeared during encoding: {target}"}
        temporary.replace(target)
    except OSError as error:
        temporary.unlink(missing_ok=True)
        return {"available": True, "encoded": False,
                "reason": f"could not finalize output: {error}"}

    return {
        "available": True,
        "encoded": True,
        "path": str(target),
        "sha256": _sha256(target),
        "codec": "FFV1",
        "container": "Matroska",
        "pixel_format": "bgra",
        "lossless": True,
        "fps": fps,
        "frame_count": frame_count,
        "start_number": start_number,
        "ffmpeg_path": str(Path(ffmpeg).resolve()),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-pattern", required=True,
                        help="numbered PNG pattern, e.g. captures/run/frame_%%04d.png")
    parser.add_argument("--output", required=True, type=Path,
                        help="output .mkv path")
    parser.add_argument("--fps", required=True, type=float,
                        help="playback frame rate")
    parser.add_argument("--frame-count", required=True, type=int,
                        help="number of consecutive frames to encode")
    parser.add_argument("--start-number", type=int, default=0,
                        help="first frame index in the input sequence (default: 0)")
    parser.add_argument("--ffmpeg", help="explicit ffmpeg executable path")
    parser.add_argument("--overwrite", action="store_true",
                        help="replace an existing output video")
    parser.add_argument("--timeout-seconds", type=float, default=300.0,
                        help="encoding timeout (default: 300)")
    parser.add_argument("--report", type=Path,
                        help="JSON report path (default: <output-stem>.capture.json)")
    args = parser.parse_args()

    result = encode_png_sequence(
        args.input_pattern, args.output, fps=args.fps,
        frame_count=args.frame_count, start_number=args.start_number,
        ffmpeg_path=args.ffmpeg, overwrite=args.overwrite,
        timeout_seconds=args.timeout_seconds)
    report_path = args.report or args.output.with_suffix(".capture.json")
    report_path = report_path.expanduser().resolve()
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2, sort_keys=True))
    if not result.get("available"):
        return 2
    return 0 if result.get("encoded") else 1


if __name__ == "__main__":
    raise SystemExit(main())
