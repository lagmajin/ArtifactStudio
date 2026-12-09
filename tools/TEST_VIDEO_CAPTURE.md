# Test video capture

The repository has an application `FFmpegEncoder` and a single-frame native
window capture helper. The transition render contract also writes numbered
PNG frames and can attach FFV1 videos to its report, but that encoder was local
to the transition analyzer.

`encode_test_video.py` is the reusable test artifact path. It converts a
numbered PNG sequence into a lossless FFV1/Matroska (`.mkv`) file and writes a
JSON sidecar containing the frame rate, frame count, encoder, pixel format,
output hash, and availability result. It has both a command-line interface and
an importable `encode_png_sequence` function for Python test runners.

```powershell
python tools/encode_test_video.py `
  --input-pattern "captures/my-test/frame_%04d.png" `
  --frame-count 120 `
  --start-number 0 `
  --fps 60 `
  --output "captures/my-test/review.mkv"
```

The command checks that all requested numbered PNG frames exist, does not
replace an existing video unless `--overwrite` is supplied, and encodes to a
temporary sibling before finalizing the output. If FFmpeg is unavailable, the
sidecar reports that status while the original PNG sequence remains untouched.
The source PNGs remain authoritative for pixel assertions; use the video for
time-based review and sharing.

Python runners can call the same helper directly:

```python
from pathlib import Path
from tools.encode_test_video import encode_png_sequence

result = encode_png_sequence(
    Path("captures/my-test/frame_%04d.png"),
    Path("captures/my-test/review.mkv"),
    fps=60,
    frame_count=120,
)
if not result["encoded"]:
    print(result["reason"])
```

For native-window tests, `tests/ArtifactTestWindowCapture.h` currently returns
one `QImage` per call. A test can save each sampled frame to the numbered PNG
sequence, then pass the sequence to this encoder. This helper encodes existing
test frames; it does not run or record the application itself.
