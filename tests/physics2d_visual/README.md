# 2D rigid-body motion visual check

This check runs the existing headless `ArtifactCoreFracturePlaneImageTest`
Voronoi collapse fixture. The test saves PNG evidence and matching dependency-
free PPM captures at burst, falling, impact, and settled frames. The Python
checker segments the known background color, measures shard occupancy and
vertical centroid, and verifies that the saved images show the fall and pile.

Build the existing target in a configured test preset, then run:

```powershell
python tests/physics2d_visual/check_rbd_collapse.py `
  --test-exe out/build/x64-Debug-ClangCL/tests/ArtifactCore/ArtifactCoreFracturePlaneImageTest.exe
```

Each run is retained under `output/physics2d-visual/run-<UTC timestamp>/` with
four PNGs, four PPMs, and `physics2d-motion-vision.json`. Pass `--output-dir`
to select a different parent directory. The checker uses only the Python
standard library; it needs no OpenCV or hand-authored golden image.
