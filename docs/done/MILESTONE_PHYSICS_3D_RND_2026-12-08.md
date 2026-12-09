# 3D Physics R&D and Adoption

**最終更新:** 2026-12-09

**ステータス:** ✅ Complete

## Goal

Evaluate a small 3D physics slice in an isolated background test project, inspect headless captures, and promote only the measured result into ArtifactCore and Artifact. The initial track targets general rigid bodies and collision because the codebase already contains a separate 3D cloth solver but no general-purpose 3D rigid-body system. Jolt Physics v5.7.0 is adopted for the CPU rigid-body slice.

## Existing baseline

- `ArtifactCore/src/Physics/ClothSolver3D.cppm` provides a custom fixed-step PBD/Verlet cloth solver with plane and sphere collision.
- `ArtifactCore/src/Physics/PhysicsSystem.cppm` owns per-layer 2D rigid worlds and a separate Cloth3D registry.
- Existing Core tests cover 2D rigid/soft/fluid solvers, physics LOD, and Cloth3D. There is no isolated 3D rigid-body R&D lab.
- Local changes already exist in both `ArtifactCore` and `Artifact`. Do not fold or overwrite them; preserve their current worktree state while this R&D is isolated.

## Trial project

`experiments/Physics3DLab/` is a reduced-closure CMake project. It pins Jolt at v5.7.0, uses the standard Windows `clang-cl` MSVC-ABI toolchain in a dedicated `out/standalone-build/x64-Debug-Agent/Physics3DLab` tree, and runs without a desktop window. Physics output samples are converted into ignored PNG debug captures by a Python standard-library script. These captures inspect motion and collision only; they do not claim Artifact renderer parity.

The initial cases are free fall, a resting box stack, high-speed wall impact, and increasing body counts. The trial matrix varies fixed timestep, collision steps, and scene size, repeats selected inputs five times, records elapsed simulation time and state hashes, and associates generated captures with its manifest.

## Adoption gate

All requirements in [PHYSICS_3D_RND_ADOPTION_GATE.md](../technical/PHYSICS_3D_RND_ADOPTION_GATE.md) were met before editing the ArtifactCore and Artifact child repositories for the new 3D rigid-body slice. The production slice keeps authoritative simulation state in Core, exposes value frame snapshots to rendering, uses fixed-step time mapping, and keeps Diligent rendering independent from the CPU solver.

The isolated trial requirements and integration review passed on 2026-12-08. The conditional edit permission in the root `AGENTS.md` now allows only the requested `ArtifactCore` and `Artifact` changes needed for the adopted slice. Existing child worktree changes remain user-owned and must be preserved.

## Donor record

| Donor | Revision | License | Trial use | Decision |
|---|---|---|---|---|
| Jolt Physics | v5.7.0 (`cf16769`, released 2026-11-14) | MIT | CPU rigid body, collision, fixed-step, body count, and memory/thread model baseline | Adopted for root-level 3D model proxies |

Jolt's official architecture documents static/dynamic/kinematic bodies, CMake integration, job-based simulation, and recommends fixed timestep. Its coordinate/scale conventions must be mapped explicitly because Artifact layer space is not SI by default. GPU compute remains out of this trial.

## Completion record

### R&D gate result

- Build: `out/standalone-build/x64-Debug-Agent/Physics3DLab`, Ninja Debug, `clang-cl` MSVC ABI, Jolt v5.7.0.
- CTest: 6/6 passed. Trial matrix: 48/48 completed; all five behavior fixtures and all three quality profiles repeated with identical state CSV hashes across five runs.
- Freefall reference error across the 3×3 rate/substep matrix: max 0.00001391 m position and 0.00001663 m/s velocity.
- Stack quality against default 10/2: 5/1 max 0.008636 m; 10/2 0 m; 20/4 max 0.004063 m. Debug timings are diagnostic only.
- Five same-process lifecycle cycles at 64 bodies returned Jolt-managed live memory to the 5,550-byte baseline. Maximum reported world footprint was 22,971,432 bytes; this includes the 16 MiB temp allocator and excludes CRT bookkeeping and OS thread stacks.
- Update-loop Jolt allocation maximum: 419,840 bytes / 302 calls over 240 steps at 256 bodies; zero reallocations. This bounded donor-internal behavior is a tracked performance constraint.
- Fourteen captures and the baseline, timestep, quality, and load projections were visually inspected. No visible tunneling, stack drift, broken shapes, or non-finite states were found. They are headless CSV projections, not Artifact renderer captures.
- Trial fixes: disabled inherited damping, used the semi-implicit Euler discrete reference, and accounted for Jolt's internal substep duration in the 30 Hz / 2-step analytical check. No Jolt source changes were needed.
- Adoption decision: proceed with CPU dynamic box/sphere proxies on 3D model layers, fixed composition-frame stepping, value snapshots, and seek reset/restore. Keep D3D12/Vulkan rendering unchanged. Defer 3D joints, arbitrary mesh collision, static/kinematic authoring controls, and editor UI.

### Core and Artifact integration

- `ArtifactCore` owns a Jolt `Physics3DWorld` per composition, with the pinned v5.7.0 dependency, 10/2 solver quality, two collision steps by default, a 256-body cap per world, and value snapshots for pose and velocity. Each active world owns a 16 MiB temp allocator; the process shares a two-worker job pool.
- `Artifact` adds `PhysicsSolverKind::RigidBody3D`. Root-level `Artifact3DLayer` instances create scaled AABB box proxies or spheres for fixed sphere geometry; 100 Artifact units map to one meter. Dynamic state is applied to the existing 3D transform before rendering.
- Composition frame advance, bounded rigid snapshot/restore, reset-to-authored-state fallback, layer removal, and composition teardown now cover the 3D world. The world includes a fixed ground plane at -1 meter; custom ground planes and authorable static/kinematic bodies remain outside this slice. The per-world scratch buffer adds 16 MiB for each active 3D physics composition.
- Jolt's MIT notice is recorded in `docs/THIRD_PARTY_NOTICES.md` and copied beside the executable by the Artifact deploy rule.
- `tests/ArtifactCore/Physics3DContractTest.cpp` covers production Core world creation, gravity stepping, snapshot restore, invalid/duplicate body rejection, and floor contact settling.
- No new UI, signal/slot, GPU path, or renderer backend dependency was introduced. Parented models are skipped until global transform decomposition is part of the physics contract.

Evidence and selected capture hashes are in [the lab manifest](../../experiments/Physics3DLab/manifest.json) and [the gate5 trial result](../../experiments/Physics3DLab/captures/rd_20261208_gate5/trial_results.json). The promoted Core contract and headless Artifact renderer integration passed; the capture record is below.

### Promotion verification update: 2026-12-09

- Fixed a production startup-order defect found by the first Core runtime test: Jolt's job pool allocated its barrier array before Jolt's custom allocator callbacks were registered. An allocator-registration member now initializes before the job pool.
- `ArtifactCorePhysics3DContractTest` passes 10 consecutive CTest repetitions. Each repetition covers composition stepping, snapshot/restore, invalid and duplicate body rejection, and a box settling on the static floor.
- The seven changed Artifact model-layer, physics-bridge, and layer-interface object targets compile with the standard `clang-cl` toolchain.
- The Core physics service keeps `Physics3DWorld` behind a private `Physics.System` import and exposes a pose value type to Artifact. `ArtifactCorePhysics3DContractTest` passes 10 consecutive CTest runs after this boundary change.
- A direct build of `ArtifactAbstractComposition.cpp` still fails in clang-cl 22.1.3 with `ran out of source locations` at approximately 2.13 GiB of imported AST. The full Model3D integration target also reached 2.14 GiB in `ArtifactLayerPanelPresentation.cpp`. A full Artifact link and renderer capture remain unverified.
- The full-target attempt was safely interrupted after 12 compiler processes left about 0.1 GiB free RAM, then resumed at four-way parallelism. Clang exposed an unresolved `MediaType` module visibility error in `ArtifactContentsViewer.cpp`. A custom Clang 24 `dedup-sloc` object attempt stopped before translation-unit parsing because the target PCM was unavailable; the full module graph also encountered an unrelated duplicate `W_TypeRegistry<FramePosition>` registration.
- The older combined physics determinism executable still reports separate pre-existing SoftBody and Fluid snapshot failures. The new Jolt contract runs in its own CPU process because Jolt has process-wide allocator/type state and a shared worker pool.

### Headless Artifact renderer integration: 2026-12-09

- The existing Ninja Debug tree at `out/build/x64-Debug-Agent` used CMake 4.4.4 and Visual Studio 18 Insider MSVC 19.52 preview. The `ArtifactModel3DAndLightLayerImageTest` target compiled and linked.
- `ArtifactCorePhysics3DContractTest` passed 10 consecutive CTest repetitions. The app capture test passed three consecutive headless runs using the existing Diligent D3D12 offscreen renderer.
- The capture fixture starts a root-level model 100 Artifact units above the fixed floor, advances its composition through eight frames, and verifies the Core Jolt pose, the layer transform, visible output, and a nontrivial pixel difference. Starting at the floor had produced a nearly stationary cube, so the fixture was raised to exercise visible free fall.
- Captures are saved under `experiments/Physics3DLab/captures/app_renderer_20261209/`. Both are 320×240 and were visually inspected. Their alpha bounding boxes move from `(91, 24)-(226, 151)` to `(93, 39)-(224, 167)`; 5,729 pixels differ at the test threshold. The image hashes matched on all three runs: before `b93d4cd17e3ef9e152fe1c326479d9805477c464de80f0ad3356e5f679fd1a45`, after `dd6c85afbed1a5848d6838473196d66b294bf406c54cb5b406da5842ba4873a4`.
- The promoted transform sampling bridge exposes the live rigid-body pose at the current timeline frame while retaining authored samples for historical times. It adds no UI, event wiring, or GPU simulation dependency.
- The source integration, Core contract, and Artifact headless capture now satisfy this milestone. The full interactive desktop application was not launched as part of the background-test workflow.

### Extended contract and seek replay checks: 2026-12-09

- `ArtifactCorePhysics3DContractTest` now contains five cases: composition stepping and snapshot restore; invalid/duplicate bodies; malformed snapshot rejection without partial mutation; box-stack and sphere-floor contacts; and the 256-dynamic-body cap with remove/re-add/clear lifecycle. All five cases passed in ten consecutive CTest repetitions (50 case executions).
- Capacity-contract review confirmed that Jolt's `maxBodies` count includes the fixed floor. Core now reserves one additional Jolt slot so the declared limit is 256 dynamic bodies plus the static floor; the boundary and lifecycle test passes with this limit.
- The headless Artifact integration test now seeks from frame 8 back to cached frame 4, captures the restored state, then replays frames 5–8 and checks pose/rotation against the original frame-8 state. The complete test passed three consecutive MSVC/D3D12 offscreen runs.
- The 320×240 capture set is under `experiments/Physics3DLab/captures/app_renderer_20261209_moretests/run_01/` and is visually inspected. The before and frame-4 seek PNGs differ from the frame-8 capture; the replay frame-8 PNG is pixel-identical to the original frame-8 PNG. SHA-256 values: before `b93d4cd17e3ef9e152fe1c326479d9805477c464de80f0ad3356e5f679fd1a45`, after/replay `dd6c85afbed1a5848d6838473196d66b294bf406c54cb5b406da5842ba4873a4`, seek frame 4 `40dff2f56bf3988487a25493230ddcacfdffce5ea3e1bbe9a654a7e3320c967a`. All four named captures reproduced the same hashes in each of the three runs.

### Final MSVC verification and limitations: 2026-12-09

- CMake 4.4.4 is on the persistent Windows User PATH. The root `CMakeLists.txt` rejects older versions and `CMakePresets.json` declares 4.4.4 as its minimum. The approved `x64-Debug-Tests-MSVC` preset configured the existing compatible `out/build/x64-Debug-Agent` tree (Ninja, Debug, MSVC 19.52 preview, tests enabled).
- The focused `ArtifactCorePhysics3DContractTest` passed ten consecutive CTest runs. The focused `RigidBody3DCompositionStepsLayerTransformAndCapturesMotion` case passed three consecutive offscreen runs with Vulkan and produced non-background geometry captures; frame 8 and its deterministic replay had identical PNG hashes. A direct D3D12 launch failed during GoogleTest environment setup with SEH `0xc0000005`, before the test case ran, so D3D12 capture remains unverified. No desktop window was opened.
- The unfiltered 49-case `ArtifactModel3DAndLightLayerImageTest` executable did not pass: shader-graph cases reported an undefined HLSL `ViewMatrix`, and the run later stopped at `PrecompositionPreviewDownsamplesChildImageAndRestoresHigh` with an MSVC STL iterator assertion. The focused 3D rigid-body case was isolated with `GTEST_FILTER` and passed independently.
- The separate `ArtifactCorePhysicsLodSettingsContractTest` target could not compile because that test source calls private `removeMaterialSolver` and refers to absent `SoftBodyCollider` fields (`normalX`, `normalY`, and `planeDistance`). This does not affect the new 3D contract executable.
