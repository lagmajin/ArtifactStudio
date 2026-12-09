# 2D rigid-body motion visual check

This check runs the headless `ArtifactCoreFracturePlaneImageTest` twice. The
Voronoi collapse fixture saves PNG evidence and matching dependency-free PPM
captures at burst, falling, impact, and settled frames. A joint-motion fixture
captures a motorized hinge, a spring-driven wheel joint, and a damped weld at
four frames. The Python checker recognizes the saved body colors and verifies
that the images show hinge rotation, spring motion, and a stable weld.

Build the existing target in a configured test preset, then run:

```powershell
python tests/physics2d_visual/check_rbd_collapse.py `
  --test-exe out/build/x64-Debug-ClangCL/tests/ArtifactCore/ArtifactCoreFracturePlaneImageTest.exe
```

Each run is retained under `output/physics2d-visual/run-<UTC timestamp>/` with
eight PNGs, eight PPMs, and `physics2d-motion-vision.json`. Pass `--output-dir`
to select a different parent directory. The checker uses only the Python
standard library; it needs no OpenCV or hand-authored golden image.
