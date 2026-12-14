"""Preview or prune old, reproducible Composition capture frames."""

import argparse
from pathlib import Path
import re
import subprocess
import time


RUN_NAME = re.compile(r"(physics2d|crate-collapse)-[A-Za-z0-9]{6}")
FRAME_NAME = re.compile(r"sequence_(\d{4,})\.png")
PROJECT_NAMES = {"physics2d": "falling-shapes.artifact",
                 "crate-collapse": "crate-collapse.artifact"}


def is_link(path: Path) -> bool:
    return path.is_symlink() or (
        hasattr(path, "is_junction") and path.is_junction()
    )


def prune(root: Path, days: int, apply: bool) -> None:
    cutoff = time.time() - days * 86400
    runs = {kind: [] for kind in PROJECT_NAMES}
    for directory in root.iterdir():
        match = RUN_NAME.fullmatch(directory.name)
        if not match or is_link(directory) or not directory.is_dir():
            continue
        kind = match[1]
        project = directory / PROJECT_NAMES[kind]
        if is_link(project) or not project.is_file():
            continue
        frames = []
        for path in directory.iterdir():
            frame = FRAME_NAME.fullmatch(path.name)
            if frame and not is_link(path) and path.is_file():
                frames.append((int(frame[1]), path))
        if not frames:
            continue
        last_frame, _ = max(frames)
        # The stand-alone final render exists only after the sequence job.
        final_render = directory / f"direct_{last_frame:04}.png"
        if is_link(final_render) or not final_render.is_file():
            continue
        latest = max(
            project.stat().st_mtime, final_render.stat().st_mtime,
            max(path.stat().st_mtime for _, path in frames),
        )
        runs[kind].append((latest, directory, frames, last_frame))

    for group in runs.values():
        for latest, directory, frames, last_frame in sorted(group, reverse=True)[2:]:
            if latest >= cutoff or (directory / ".keep").exists():
                continue
            keep = {min(frame for frame, _ in frames), 18, last_frame}
            candidates = [path for frame, path in frames if frame not in keep]
            if not candidates:
                continue
            if apply:
                for path in candidates:
                    if not is_link(directory) and not is_link(path):
                        path.unlink(missing_ok=True)
            action = "Pruned" if apply else "Would prune"
            print(f"{action} {len(candidates)} sequence frames in {directory}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--days", type=int, default=14)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("capture", nargs=argparse.REMAINDER,
                        help="Optional capture command after --. Prune only if it succeeds.")
    args = parser.parse_args()
    if args.days < 1:
        parser.error("--days must be at least 1")

    capture = args.capture
    if capture and capture[0] == "--":
        capture = capture[1:]
    if capture:
        result = subprocess.run(capture, check=False)
        if result.returncode:
            return result.returncode
    if is_link(args.root) or not args.root.is_dir():
        parser.error("--root must be an existing capture directory")
    prune(args.root.resolve(), args.days, args.apply)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
