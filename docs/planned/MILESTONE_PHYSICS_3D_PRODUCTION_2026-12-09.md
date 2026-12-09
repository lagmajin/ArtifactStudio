# 3D Rigid Body Production Milestone

**最終更新:** 2026-12-09

**ステータス:** In Progress

## Goal

Advance the Jolt-backed 3D rigid-body prototype into a reliable, authorable, seekable composition feature. Keep CPU simulation authoritative in `ArtifactCore`; let `Artifact` own persisted settings, timeline mapping, and the dedicated Components editing surface. Preserve backend-neutral rendering and avoid new event wiring.

The R&D baseline already covers fixed-step dynamic boxes and spheres, floor contact, stacking, CCD, bounded scene size, teardown, snapshots, seek/replay, and a D3D12 headless capture. A supplemental isolated trial now covers Dynamic, Static, and Kinematic body behavior. See [the R&D adoption gate](../technical/PHYSICS_3D_RND_ADOPTION_GATE.md) for evidence and the conditional edit boundary.

## Production feature phases

### Phase 1 — Authorable body modes and timeline behavior

- [x] Isolated Static/Kinematic/Dynamic interaction fixture, repeated deterministic trial, and inspected capture.
- [x] Persist body mode on 3D model layers and expose it through the dedicated Components surface.
- [x] Static bodies follow their authored composition transform without receiving simulation output.
- [x] Kinematic bodies receive authored fixed-step targets. Motion transfer to Dynamic bodies is proven in the isolated lab fixture.
- [x] Dynamic bodies remain simulation-owned and synchronize their world pose back to the layer.
- [ ] Seek/restore uses only simulation-owned dynamic state; authored Static/Kinematic transforms are reevaluated from the target frame.
- [x] Validate body-mode save/reload and produce an inspected Artifact headless Vulkan capture.
- [ ] Validate mode-specific seek/restore, body rebuild, layer removal, composition teardown, cache invalidation, D3D12/Vulkan offscreen parity, and an Artifact headless capture on custom Clang 24.

### Phase 2 — Collider and material authoring

- [x] Trial friction and restitution at 0.0 / 0.5 / 1.0 across three fixed-rate/collision-step pairs, three solver profiles, and five repetitions per setting; inspect the selected low/high captures.
- [ ] Verify persisted friction/restitution with `[0, 1]` ranges and existing-compatible defaults on the dedicated Components surface; verify live edits preserve body motion and invalidate future snapshots.
- [x] Trial density, linear/angular damping, gravity factor, and CCD across the fixed-rate, solver-quality, collision-step, and repeat matrix; inspect selected captures and allocator reports.
- [ ] Verify the integrated density/mass, linear/angular damping, gravity factor, and CCD controls in the Artifact test/capture path with finite ranges and backward-compatible defaults.
- [ ] Add explicit Box, Sphere, Capsule, and convex proxy choices with safe dimensions, offsets, scale behavior, and rebuild rules.
- Support triangle-mesh collision only for static bodies until concave dynamic meshes have a measured decomposition workflow.
- Trial each exposed control in `Physics3DLab`; compare behavior, determinism, numerical stability, and update-time allocation before enabling it in the editor.

### Material trial checkpoint — 2026-12-09

- CMake 4.4.4 / custom Clang 24 SLOC Lab build; 9/9 background tests passed three consecutive CTest runs.
- The 270-row material matrix passed with five identical CSV hashes for every setting and no allocator leak. The four low/high debug projection captures were visually inspected and hash-mapped in `experiments/Physics3DLab/manifest.json`.
- At this earlier trial-only checkpoint, friction and restitution had Lab evidence but no editor-facing controls. Density, damping, gravity, and CCD were still untested; their later trial and implementation state is recorded below.

### Material controls integration checkpoint — 2026-12-09

- The Artifact/Core implementation now stores 3D friction (`0.7`) and restitution (`0.0`) in the existing layer physics JSON, clamps finite values to `[0, 1]`, exposes them only in the dedicated Components group, applies them at both body creation paths, and updates active Jolt bodies without recreating them. Core invalidates cached future rigid-body snapshots after a live edit.
- `ArtifactCorePhysics3DContractTest` compiled with the modified Clang 24 SLOC toolchain and passed three consecutive CTest runs. The contract checks that missing bodies and non-finite values are rejected and live material edits leave pose and velocity unchanged.
- A headless Artifact test was added for save/reload, range handling, live update continuity, different rebound behavior, and two renderer captures. It has not compiled or run yet. The modified-Clang app target starts a 5,811-step cold dependency build, which was stopped before reaching Artifact sources. The authorized MSVC compatibility build reaches the unrelated existing `Artifact/src/Effects/Glow/NoiseEffect.cpp` failure at `ArtifactEffectImplBase.ixx:51` (`C2664`) before compiling the physics changes.
- No Artifact material capture exists yet. The two Lab material projections remain the only captures for these coefficients; app save/reload, live rebound, inspected renderer output, and custom-Clang app verification stay open.
- At this earlier material checkpoint, density, damping, gravity, and CCD still needed trials. Their later checkpoint is recorded below; collider choices and topology rebuild rules remain open.

### Density, damping, gravity, and CCD trial / implementation checkpoint — 2026-12-09

- The custom-Clang 24 SLOC / CMake 4.4.4 Lab matrix completed 2,295 trials with five identical CSV hashes per setting, rejected invalid controls, and returned all Jolt allocators to baseline. Density, linear/angular damping, gravity factor, and CCD responses matched the expected direction; CCD prevented wall tunneling while the discrete control tunneled at all nine fixed-rate/step pairs.
- Selected density, damping, gravity, CCD-on and CCD-off projections were visually inspected and hash-mapped in the Lab manifest. Maximum observed update-loop allocation in one trial was 240 calls / 4,800 bytes; release performance and production scene budgets remain unmeasured.
- Artifact/Core now persists these values on the layer physics component, exposes them on the dedicated Components surface, applies them on creation and through live edits, and invalidates future composition snapshots. The Core contract test passed three repeated runs with modified Clang 24 SLOC.
- The Artifact persistence/undo/live-edit/capture case is added to the existing offscreen target but remains uncompiled. The modified-Clang build started a 4,943-step cold dependency graph at OpenUSD and was stopped before Artifact sources. The MSVC compatibility lane is blocked by the unrelated `NoiseEffect.cpp` / `ArtifactEffectImplBase.ixx:51` C2664. No Artifact renderer capture exists yet for this control group.
- The integration stays in progress until the Artifact test runs and selected application captures are inspected. Shape selection, offsets/dimensions, collision filtering, sensors, joints, and lifecycle/seek verification remain production work.

### Phase 3 — Collision relationships and queries

- [x] Trial object-layer pair filtering and a static sensor volume across three rates, collision-step budgets, solver profiles, and five repeats.
- [x] Add persisted per-body collision category/mask fields, non-colliding pair behavior, and sensor settings to existing box/sphere proxies.
- [x] Return bounded contact/trigger snapshots with stable layer IDs, points, normals, relative-speed summaries, and start/persist/end state.
- Poll through existing Core/Composition APIs; do not add signals, slots, a global event bus, or unbounded per-contact allocation.
- Verify filtering, trigger overlap, high-speed impacts, layer deletion, and seek/replay cleanup in isolated and Artifact tests.

### Collision filtering and sensor R&D checkpoint — 2026-12-09

- The CMake 4.4.4 / custom Clang 24 SLOC Lab completed 405 trials with five matching state CSV and contact-callback signatures per setting; all allocators returned to baseline. The sensor world was recreated five times in one process with clean teardown. CTest passed 15/15 three consecutive times.
- Three selected debug projections for filter blocked, filter allowed, and sensor pass-through were visually inspected and hash-mapped in run `collision_relationships_20261209T_final05` in `experiments/Physics3DLab/manifest.json`. The trigger records overlap without changing the passing sphere's velocity.
- Core uses symmetric 16-bit category/mask checks, fixed-capacity callback/contact buffers, explicit overflow state, stable `LayerID` snapshots, and Start/Persist/End transitions. Live edits update Jolt object profiles, wake local moving bodies, and publish End before new filter state is observed; body deletion also publishes End. Sleeping contacts remain active when Jolt omits persisted callbacks. Callers reuse a `Physics3DContactSnapshot` to retain event storage between polls.
- Artifact persists category, mask, and sensor defaults in layer physics JSON; the dedicated Components properties route edits to active bodies and synchronize component descriptors. A focused Artifact save/reload/descriptor-restore test was extended. The implementation checkpoint is complete, with app verification still open.

### Collision relationship implementation checkpoint — 2026-12-09

- `ArtifactCorePhysics3DContractTest` passes three consecutive runs with CMake 4.4.4, Ninja Debug, and the V: drive modified Clang 24 SLOC toolchain. The 12 GoogleTest cases cover allowed/blocked masks, live mask changes, contact Start/Persist/End, sensor pass-through, body deletion, and existing body/lifecycle contracts.
- The full Artifact app target and a direct app object build with custom Clang 24 both stop in the pre-existing duplicate `W_TypeRegistery<ArtifactCore::FramePosition>` registration between `ArtifactFrameCache.ixx` and `FramePosition.ixx`, before reaching changed Artifact source. The user-authorized MSVC 19.52 compatibility lane stops first at the existing `NoiseEffect.cpp` / `ArtifactEffectImplBase.ixx:51` C2664.
- The Artifact save/reload/descriptor-restore integration test is added but has not compiled or run. No app capture exists for collision filters or sensors. Phase 3 remains In Progress; do not call the integrated feature production-verified until the app test and a selected offscreen capture pass on the preferred modified Clang lane or its documented compatibility lane.

### Phase 4 — Constraints and authoring workflow

- Evaluate 3D fixed, distance, hinge, slider, spring, and cone constraints against motion-graphics use cases and Jolt's license/API boundary.
- Persist body-local anchors, limits, motors, break thresholds, and collide-connected settings.
- Ensure deleting or rebuilding either endpoint invalidates only dependent constraints; validate both endpoint IDs rather than names alone.
- Add simulation bake to transform keyframes only after deterministic replay and undo/redo behavior are proven.

### Phase 5 — Production playback, budgets, and diagnostics

- Define fixed-step accumulator, frame-rate mapping, pause/step/reset, exact cache invalidation, and reproducible replay contracts.
- Snapshot every state element required for deterministic continuation, including body and constraint state, topology revisions, and activation where needed.
- Set bounded world/body/pair/contact/cache/scratch budgets and explicit behavior when limits are reached.
- Measure hot-step allocation, per-composition memory, worker-pool contention, and D3D12/Vulkan render parity. Keep diagnostics lazy and disabled by default.
- Provide actionable authoring validation for unsupported parented transforms, invalid scales/shapes, exceeded budgets, and missing assets.

## Completion criteria

- Every user-facing setting survives save/reload and undo/redo and has a declared default, range, units, and rebuild/invalidation behavior.
- Isolated tests cover behavior, edge cases, determinism, load, teardown, and recovery; selected captures are inspected and hash-mapped in the lab manifest.
- Core contract tests and Artifact offscreen integration/capture pass with the custom Clang 24 preset first; any compatibility compiler is a separately named investigation lane.
- Composition seek/replay reproduces the same frame state after forward playback, random seek, reset, and scene edits.
- No renderer backend owns or reads back solver state, and no new global event wiring is introduced.
- Known donor diagnostics, bounded hot-step allocations, and every temporary limitation are recorded with the production decision.

## Body-mode integration checkpoint — 2026-12-09

- Core rigid-body contract: custom Clang 24 SLOC, 10/10 repeated CTest runs.
- Artifact mode test and headless capture: MSVC 19.52 compatibility tree, 3/3 CTest runs on Diligent Vulkan. The static authored transform and kinematic target are updated over eight composition frames; the test checks JSON persistence and before/after image change.
- The Vulkan captures are recorded in `experiments/Physics3DLab/manifest.json` and remain ignored generated evidence. Custom-Clang app integration, mode-specific seek/rebuild/lifecycle invalidation, and body-mode D3D12/Vulkan parity remain open; the milestone stays In Progress.
