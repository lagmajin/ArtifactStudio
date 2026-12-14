# 2D rigid-body motion visual check

This check runs the headless `ArtifactCoreFracturePlaneImageTest` twice. The
Voronoi collapse fixture saves PNG evidence and matching dependency-free PPM
captures at burst, falling, impact, and settled frames. A joint-motion fixture
captures a motorized hinge, a spring-driven wheel joint, and a damped weld at
four frames. The Python checker recognizes the saved body colors and verifies
that the images show hinge rotation, spring motion, and a stable weld.

Use the shared `x64-Debug-Tests` build tree. Build the existing targets and
run the Composition contracts and Core visual check:

```powershell
cmake --build --preset x64-Debug-Tests --target ArtifactCompositionPhysics2DContractTest ArtifactCoreFracturePlaneImageTest
ctest --preset x64-Debug-Tests -R '^ArtifactCompositionPhysics2DContractTest$' --output-on-failure
python tests/physics2d_visual/check_rbd_collapse.py `
  --test-exe out/build/x64-Debug-Agent-Clang24SLOC/tests/ArtifactCore/ArtifactCoreFracturePlaneImageTest.exe
```

Each run is retained under `output/physics2d-visual/run-<UTC timestamp>/` with
eight PNGs, eight PPMs, and `physics2d-motion-vision.json`. Pass `--output-dir`
to select a different parent directory. The checker uses only the Python
standard library; it needs no OpenCV or hand-authored golden image.

## Composition Render Queue capture

The `physics2d` scenario saves an editable `falling-shapes.artifact` project
with seven dynamic circles, squares, and triangles and a static U-shaped
container. It reopens the project and uses the CPU Render Queue backend to
capture the fall and pileup. It checks the capture dimensions and falling
motion, then compares frame 150 of the sequence against frame 150 rendered on
its own by a separate job. The project and PNGs are kept in a new
`physics2d-*` subdirectory on every run.

```powershell
cmake --build --preset x64-Debug-Tests --target ArtifactPipelineIntegrationTest
ctest --preset x64-Debug-Tests -R '^ArtifactCompositionPhysics2DCaptureTest$' --output-on-failure
```

The Render Queue scenario requires a preset with the pipeline target enabled.
CTest writes the PNGs under `out/build/x64-Debug-Agent-Clang24SLOC/artifacts/physics2d/`.
On 2026-12-12, `x64-Debug-Tests-MSVC` passed all seven Composition contracts
and the CPU Render Queue capture. Frame 150 matched pixel for pixel between
the two jobs. Use frames 1, 18, and 150 to review the release, impact, and pileup.

The `crate-collapse` scenario includes a hinged panel connected to a static
anchor as well as the six-crate tower. It checks that the panel rotates while
the hinge point stays within 0.1 px, then invokes the same Bake command as the
Animation menu. Bake, Undo, and Redo check Collision and hinge enablement plus
the out-of-range position key. The saved and reopened bake is compared across
all 150 frames, with a 0.01 px pose limit at three points per rigid body. The
PNG comparison allows one 8-bit RGB level of sampling difference and requires
exact alpha. The directory contains both projects and the live and baked
sequences. This expanded scenario is awaiting a build and runtime pass because
the shared MSVC build currently stops on unrelated errors in existing menu
sources (`resolveIconPath` and `currentDCCTheme`).

## Capture retention

`prune_capture_frames.py` keeps the newest two completed runs of each scene
and all runs from the last 14 days. For older runs it can remove intermediate
`sequence_*.png` frames while preserving the first, impact (18), and last
frames. The standalone final render, project, textures, videos, and other
files stay in place. Place a `.keep` file in a run directory to keep its full
sequence. Only completed Falling Shapes and Crate Collapse runs are eligible.

```powershell
python tests/physics2d_visual/prune_capture_frames.py --root output/physics2d-visual
python tests/physics2d_visual/prune_capture_frames.py --root output/physics2d-visual --apply
```

Append `-- <capture command and arguments>` to either invocation to check
retention immediately after a successful capture. Pass the same directory to
the capture command and `--root`. Use `--days` to change the age threshold.

## Coverage boundary

This image check exercises the Core rigid-body world directly. It does not
exercise Composition frame evaluation, transform handoff, Bake/Undo, or the
persistent simulation sidecar. PNG recognition is supporting visual evidence;
it is not a numerical acceptance test for those editor contracts.

Composition-level physics coverage should use the existing headless
`ArtifactAppRuntime` contract-test path and assert snapshots and authored
properties directly. Keep tests with the same runtime dependency in one
feature test executable unless process isolation is required. The minimum
contract matrix is:

| Contract | Scenario | Numerical or state assertion | Current Composition coverage |
| --- | --- | --- | --- |
| Evaluation order | Compare sequential playback, direct forward seek, cached rewind, and resumed playback for the same authored scene | Per-frame body positions, angles, and velocities agree within a documented float tolerance on the same build; ordered contact-event identities and counts agree | A floor and two stacked dynamic bodies compare every rigid snapshot for direct forward seek, sequential playback, and cached rewind/replay. The final live world is also compared body by body. Each frame stores a 64-bit ordered contact identity fingerprint and cumulative count. Cache invalidation and joint broken latches remain uncovered; the fingerprint is a compact signature, not a lossless event log. |
| Simulation boundary | Set a start frame after the composition range begins; evaluate viewport-facing current transforms, arbitrary-frame transforms, and Collision/Joint enablement before it | Authored transforms remain unchanged and no Composition 2D bodies exist before the boundary; bodies are initialized at the boundary and the first integration advances exactly one composition frame | A one-body contract checks current and arbitrary-frame transforms at frames before the boundary and confirms the body appears at the boundary. Viewport rendering and a multi-body scene are not covered. |
| Handoff | Animate Static/Kinematic bodies into Dynamic, including a negative composition start frame | The first Dynamic velocity equals the preceding authored frame delta scaled by FPS; angle wrap uses the shortest continuous delta | A negative-frame contract now checks Static-to-Dynamic handoff, linear velocity, and shortest-path angle wrap. The test has not been built or run. |
| Bake command and undo | Apply synthetic baked transform samples over a contiguous interval with existing keys outside it; undo and redo the combined macro | Every field of outside keys is unchanged; one undo restores all original tracks and Collision/Joint values, and redo reapplies all changes | Contiguous rigid snapshots are checked for Bake eligibility, gaps and frames before Simulation Start are rejected, and an eligible cached frame can be restored. Synthetic samples exercise the public undo commands and compare complete keyframe values after apply, undo, and redo. The real snapshot-to-transform Bake calculation is not exercised. |
| Persistent cache | Save and import a valid sidecar, change the 2D start frame, and try malformed or pre-boundary rigid snapshots | Matching start-frame data restores; a changed boundary rejects the entire incompatible sidecar; snapshots before the configured start are never restored | Covers a changed start frame and snapshots before the simulation boundary. The joint-anchor parser contract imports a synthetic valid entry, then checks that malformed types, the wrong coordinate count, out-of-range coordinates, and duplicate owner IDs after trimming are rejected while the accepted cache remains intact. The anchor contract has yet to run. |

For pose comparisons, choose tolerances from the stored precision and solver
path, state them in the test, and compare every recorded frame rather than
only the final settled image. Same-build replay equivalence is the initial
contract; cross-CPU or cross-build bitwise determinism is not implied. The
contact fingerprint is useful for detecting sequence changes but can collide,
so it does not replace a full event log for future event-payload contracts.
Keep the visual fixture for human-readable collapse and joint-motion evidence,
and use these numerical contracts for Composition behavior.

The current Composition Bake/Undo contract exercises the public undo commands
with synthetic key samples. It does not invoke the Animation menu or verify
that real cached body snapshots are converted to transform keys; that remains
a separate acceptance gap.

## Liquid surface capture

The liquid counterpart runs the headless `ArtifactCoreLiquidSurfaceImageTest`
and saves a dam-break sequence (suspended block, collapsing, spreading,
settled pool) as PNG/PPM pairs. The test rasterizes the production surface
snapshot (triangles shaded by thickness, contour, particle detail, foam) in
the same order as the layer consumer. `check_liquid_surface.py` recognizes
blue-dominant water pixels and verifies that the pool centroid moves right
and down, the settled pool reaches the container bottom, spans both walls,
and occupies the bottom band. Runs are retained under
`output/physics2d-visual/run-<UTC timestamp>/` with `liquid-surface-vision.json`.
The bulk numeric contracts (long-run conservation, tilted pooling, spill
collection, surface flattening) live in `LiquidBehaviorTest` inside
`ArtifactCorePhysicsDeterminismTest`. These liquid checks exercise the Core
`LiquidSolver2D` directly; Composition seek/checkpoint/save-load acceptance
for liquid layers remains separate coverage.

```powershell
cmake --build --preset x64-Debug-Tests --target ArtifactCoreLiquidSurfaceImageTest ArtifactCorePhysicsDeterminismTest
ctest --preset x64-Debug-Tests -R 'ArtifactCoreLiquidSurfaceImageTest' --output-on-failure
python tests/physics2d_visual/check_liquid_surface.py `
  --test-exe out/build/x64-Debug-Agent-Clang24SLOC/tests/ArtifactCore/ArtifactCoreLiquidSurfaceImageTest.exe
```
