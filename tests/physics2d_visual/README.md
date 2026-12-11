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
| Persistent cache | Save and import a valid sidecar, change the 2D start frame, and try malformed or pre-boundary rigid snapshots | Matching start-frame data restores; a changed boundary rejects the entire incompatible sidecar; snapshots before the configured start are never restored | A valid sidecar round-trips and is rejected after changing the start frame. A pre-boundary rigid snapshot is rejected while the existing valid cache remains eligible. Malformed anchor payloads are not covered. |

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
