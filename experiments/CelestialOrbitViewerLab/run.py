from argparse import ArgumentParser
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess


def main():
    parser = ArgumentParser(description="Capture Aster System through the offscreen Composition View draw path")
    parser.add_argument("executable", type=Path)
    parser.add_argument("capture_dir", type=Path)
    parser.add_argument("--backend", choices=("vulkan", "d3d12"), default="vulkan")
    args = parser.parse_args()

    repo = Path(__file__).resolve().parents[2]
    scene = repo / "examples" / "celestial-orbit" / "aster-system-3d.artifact.json"
    input_hash = sha256(scene.read_bytes()).hexdigest()
    executable = args.executable.resolve(strict=True)
    capture_dir = args.capture_dir.resolve()
    capture_dir.mkdir(parents=True)
    env = os.environ.copy()
    env.update(
        QT_QPA_PLATFORM="offscreen",
        ARTIFACT_RENDER_BACKEND=args.backend,
        ARTIFACT_ASTER_VIEWER_PROJECT=str(scene),
        ARTIFACT_ASTER_VIEWER_CAPTURE_DIR=str(capture_dir),
    )
    with (capture_dir / "test.log").open("wb") as log:
        try:
            result = subprocess.run(
                [str(executable), "--gtest_filter=CelestialOrbitViewerLab.AsterSystemHeadlessFrames"],
                cwd=executable.parent,
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=120,
                check=False,
            )
            exit_code = result.returncode
        except subprocess.TimeoutExpired:
            log.write(b"\nAster viewer test exceeded the 120-second timeout.\n")
            exit_code = 124
    frames = (0, 90, 240, 480)
    files = [(frame, capture_dir / f"aster-{frame:03}.png") for frame in frames]
    manifest = {
        "recorded_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "input": scene.relative_to(repo).as_posix(),
        "input_sha256": input_hash,
        "backend": args.backend,
        "exit_code": exit_code,
        "resolution": [1280, 720],
        "fps": 30,
        "captures": [
            {"frame": frame, "file": path.name, "sha256": sha256(path.read_bytes()).hexdigest()}
            for frame, path in files if path.is_file()
        ],
    }
    (capture_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(capture_dir / "manifest.json")
    return exit_code or (0 if len(manifest["captures"]) == len(frames) else 1)


if __name__ == "__main__":
    raise SystemExit(main())
