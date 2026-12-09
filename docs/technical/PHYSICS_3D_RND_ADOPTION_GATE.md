# 3D Physics R&D Adoption Gate

**最終更新:** 2026-12-09

## Purpose

Allow a requested 3D physics experiment to mature in an isolated lab before its proven contracts are introduced into `ArtifactCore` and the `Artifact` application. Passing this gate grants the scoped child-repository edit permission described in `AGENTS.md`; it does not require adopting a particular donor or solver.

## Trial requirements

The lab at `experiments/Physics3DLab/` must record its source revision, donor revision and license (when applicable), build/toolchain configuration, fixture hashes, trial parameters, machine/backend, and result hashes. Generated captures and arrays stay ignored by default; only individually selected evidence may be force-added, with its subject, conditions, capture date, source, and hash recorded in a manifest.

Before promotion, all of the following must be complete:

1. **Baseline and repeatability:** Run the same seeded cases at least five times. Compare final state and per-step summaries, and record any nondeterminism. Establish a no-simulation or analytical reference where applicable.
2. **Behavior coverage:** Test at least three distinct physical scenarios, including a basic free-motion case, a contact/constraint case, and a stress or edge case. Record initial conditions and expected invariants for each.
3. **Parameter trials:** Sweep at least three fixed-step/substep configurations and three relevant solver-quality settings. Explain the selected operating point and report numerical error, stability, and runtime cost against the baseline.
4. **Load and recovery:** Exercise at least three scene sizes, reset/recreate the world repeatedly, and verify bounded memory/resource use, clean teardown, and no stale state across runs.
5. **Captures:** Produce a headless capture for every behavior scenario and the selected quality/performance comparison. Each capture must map to a fixture and trial row through the manifest; visual evidence must be inspected for tunneling, jitter, drift, penetration, and visibly broken geometry as relevant to the domain.
6. **Integration review:** Document the authoritative state owner, fixed-step and frame/seek mapping, snapshot/render boundary, allocation and thread model, supported D3D12/Vulkan implications, license obligations, and the exact smallest Core/App integration slice. No unresolved correctness blocker may remain.
7. **Verification:** The lab's complete relevant background test set passes on the declared toolchain. Failures must be classified with evidence; unrelated failures do not count as a pass. Any application-facing claim must also have a headless runtime/capture check through an existing public or offscreen path.

## Completed trial: 2026-12-08

- Lab: `experiments/Physics3DLab/`, Jolt Physics v5.7.0 (`cf16769`, MIT), CPU backend, `clang-cl` MSVC ABI, Ninja Debug.
- Build tree: `out/standalone-build/x64-Debug-Agent/Physics3DLab`; no app window or renderer was started.
- CTest: 6 passed, 0 failed (`Freefall`, `Drop`, `Stack`, `CCD`, `Stress`, `Lifecycle`).
- Matrix: 48 trials, five-run identical CSV hashes for each of the five behavior fixtures and each of the three solver-quality profiles; 14 PNG debug projections.
- Fixed-rate/substep sweep: 30/60/120 Hz × 1/2/4 collision steps. The largest discrete freefall reference error was 0.00001391 m in position and 0.00001663 m/s in velocity.
- Solver quality: velocity/position iterations 5/1, 10/2, and 20/4. Against the default 10/2 stack, maximum final body-position errors were 0.008636 m, 0 m, and 0.004063 m respectively. The initial slice uses Jolt's 10/2 default; Debug timing is recorded but not treated as release performance evidence.
- Load: 8, 64, and 256 bodies; the same 64-body world was created and destroyed five times in one process. Jolt-managed live bytes returned to the 5,550-byte runtime baseline after each teardown. The 16 MiB temp allocator is included in the reported Jolt allocation total; thread stacks and CRT bookkeeping are outside that counter.
- Allocation observation: no Jolt reallocation occurred in the update loops. The largest total Jolt allocation during 240 updates was 419,840 bytes for the 256-body stress case (302 allocation calls). This is recurring bounded internal allocation, not an allocation-free claim; keep the world/body/pair limits fixed and profile it before raising production budgets. No vendor source was changed.
- Capture inspection: floor contact settles, the stack remains upright without visible drift, the CCD sphere stops before the wall, and all three stress sizes remain finite and bounded. PNGs are orthographic debug projections from state CSVs, not Artifact renderer output.
- Harness corrections: explicit zero damping and the semi-implicit discrete reference fixed an analytical-oracle mismatch; multiplying the internal time step by collision steps fixed the 30 Hz / 2-step oracle mismatch. These were trial setup/reference issues, not donor failures.

## Integration review and adopted slice

- **Authoritative state:** Jolt's CPU world in `ArtifactCore` owns active rigid-body positions, orientations, and velocities. The app consumes value snapshots and applies them to `Artifact3DLayer` transforms before rendering; Jolt handles and headers stay behind Core.
- **Time mapping:** Composition playback advances one composition frame at a time with `dt = 1 / frameRate`; Jolt uses two collision steps unless the existing rigid-body LOD setting overrides it. Explicit seek restores the cached 2D and 3D rigid states together when available. A cache miss clears both worlds and lazily recreates bodies from the target frame's authored transforms.
- **Snapshot/render boundary:** Core returns bounded value snapshots keyed by layer ID, including position, orientation, and linear/angular velocity. App applies restored and stepped values to root-level model transforms before drawing; no GPU readback, Diligent submission, Qt image conversion, or render-path callback is introduced.
- **Allocation/thread model:** World construction and body/shape creation are cold-path operations. Each active composition is capped at 256 bodies, 32,768 broadphase pairs, and 8,192 contacts. Each world owns a fixed 16 MiB Jolt temp allocator; the process shares a two-worker Jolt job pool. This avoids concurrent use of one scratch buffer but costs 16 MiB per active physics composition. The measured update-loop allocations remain a documented bounded exception.
- **D3D12/Vulkan:** Jolt runs on the CPU and does not receive Diligent contexts or GPU resources. Both renderer backends consume the same layer transforms and need no backend-specific physics path.
- **License:** Jolt is MIT licensed. The full notice is recorded in `docs/THIRD_PARTY_NOTICES.md`, and the Artifact deploy copy places that notice beside the executable. Source is fetched at the pinned tag rather than copied into the repository.
- **Smallest supported slice:** dynamic box proxies from model bounds and sphere proxies for fixed sphere geometry, for root-level 3D model layers only. Dimensions use 100 Artifact units per meter; layer scale is applied to the proxy. A fixed default ground plane has its top surface at -1 m. Fixed-step composition playback, CPU transform sync, and bounded seek snapshots are supported. Parented layers, arbitrary triangle-mesh collision, 3D joints, custom ground planes, authorable static/kinematic bodies, GPU physics, and a new editor panel are outside this milestone.
- **Activation and lifetime:** a layer's persisted `PhysicsSolverKind::RigidBody3D` initializes its body when it joins a composition; toggling it through the layer API creates/removes the body on the authoring path. Composition teardown removes its Jolt world.

The isolated trial criteria are met. The scoped Core/App edit exception in `AGENTS.md` is active for this slice. Core and Artifact source integration is in place.

## Promoted verification: 2026-12-09

- Re-audited the lab evidence: the manifest's result-report and fixture hashes match, all 48 trial rows are present with five repeat hashes per behavior case, and all 14 selected PNG/source-CSV hash pairs match. Recorded the machine as Windows 11 Home build 26300 on an Intel Core i7-13700KF (16 physical cores, 24 logical processors, 31.9 GiB RAM).
- The first production Core runtime test exposed an initialization-order fault: `JobSystemThreadPool` invoked Jolt's custom allocation callback before `RegisterDefaultAllocator()`. A first-declared allocator-registration member now guarantees registration before pool construction.
- `ArtifactCorePhysics3DContractTest` passes 10 consecutive CTest repetitions. The contract exercises per-composition world creation, gravity stepping, snapshot/restore, invalid and duplicate body rejection, and a dynamic box settling on the static floor.
- Seven changed Artifact model-layer, physics-bridge, and layer-interface object targets compile with the standard Windows `clang-cl` toolchain.
- Full `ArtifactAppRuntime` linking and an Artifact renderer capture remain open. Clang fails compiling `ArtifactAbstractComposition.cppm` with `ran out of source locations` at about 2.13 GB of loaded AST before reaching the changed implementation. This limit also occurred after Jolt was removed from `Physics.System`; do not treat the isolated lab projections as Artifact renderer captures.
- The older combined physics determinism executable has independent SoftBody and Fluid snapshot failures. The Jolt contract is isolated in its own test process because Jolt owns process-wide allocator/type state and a shared worker pool.

At this verification checkpoint the milestone remained In Progress pending an app-facing capture. The headless renderer verification below completed that requirement.

### Clang-cl recheck: 2026-12-09

- `Physics.RigidBody3D` is now a private import of `Physics.System`; the app-facing Core API exchanges `Physics3DBodyPose` values instead of exposing `Physics3DWorld`. This keeps Jolt implementation types out of unrelated module interfaces.
- The updated `ArtifactCorePhysics3DContractTest` passes 10 consecutive CTest runs.
- A direct object build of `ArtifactAbstractComposition.cpp` still fails in clang-cl 22.1.3 at 2.13 GiB of imported AST locations (`ran out of source locations`). The full Model3D integration target also reached the same source-location limit in `ArtifactLayerPanelPresentation.cpp` at 2.14 GiB. No Artifact app runtime executable or renderer capture was produced.
- The full-target attempt was stopped when 12 compiler processes reduced free RAM to about 0.1 GiB, then resumed at four-way parallelism. A custom Clang 24 `dedup-sloc` object trial also stopped before parsing the Artifact translation unit because its module PCM was missing; building the complete module graph hit an unrelated duplicate `W_TypeRegistry<FramePosition>` registration.
- Clang also exposed existing missing module imports in unrelated app sources; only direct imports required to keep the changed Artifact module graph compiling were added. The full app still reports an unresolved `MediaType` visibility error in `ArtifactContentsViewer.cpp`.

### MSVC app integration attempt: 2026-12-09

- The user authorized the existing `x64-Debug-Tests-MSVC` preset. CMake 4.4.4 reconfigured its existing Ninja build tree; the selected compiler is Visual Studio 18 Insider MSVC 19.52 preview.
- `ArtifactCorePhysics3DContractTest` built and passed 10 consecutive CTest repetitions. Its generated CTest environment omits the vcpkg Debug bin directory containing `gtest_main.dll`, so the successful run prepended `C:\vcpkg\installed\x64-windows\debug\bin` to `PATH` for that command. The earlier apparent hang was the Windows loader waiting on that missing DLL.
- A focused headless app render regression was added to `tests/Artifact/Model3DAndLightLayerImageTest.cpp`. It advances a composition-owned box, checks the `Artifact3DLayer` transform, and writes before/after PNGs through the existing offscreen renderer. This source has not yet compiled or run.
- The MSVC app-test build regenerated Diligent's libpng configuration after receiving the compiler/SDK include paths from the current CMake cache, then stopped at the pre-existing `ArtifactCore/src/Image/FFmpegEncoder.cpp:670` error: `ColorGamutConversion::identity` is not a member. That encoder error is outside the physics slice. No Artifact renderer capture has been produced.

### App renderer capture verification: 2026-12-09

- The encoder compile blocker was corrected at its Core namespace boundary; the `ArtifactModel3DAndLightLayerImageTest` target then compiled and linked with the existing Ninja Debug tree, CMake 4.4.4, and Visual Studio 18 Insider MSVC 19.52 preview.
- `ArtifactCorePhysics3DContractTest` passed 10 consecutive runs; the six isolated Physics3DLab CTest cases passed again (6/6).
- The focused Artifact integration test passed three consecutive runs. It advances a composition-owned cube from 100 Artifact units above the floor through eight frames, verifies the Jolt world pose and synced Artifact transform, then captures through `OffscreenCompositionRenderer::renderLayerToQImage()`.
- The 320×240 before/after captures were visually inspected. Their alpha bounding boxes are `(91, 24, 226, 151)` and `(93, 39, 224, 167)` using half-open extents; the pixel threshold reports 5,729 changed pixels. SHA-256 repeated identically across all three app runs: before `b93d4cd17e3ef9e152fe1c326479d9805477c464de80f0ad3356e5f679fd1a45`; after `dd6c85afbed1a5848d6838473196d66b294bf406c54cb5b406da5842ba4873a4`.
- The selected PNGs remain ignored generated evidence under `experiments/Physics3DLab/captures/app_renderer_20261209/`; the lab manifest records their conditions, hashes, source-file hashes, and repeatability.
- Core ownership, fixed-step composition mapping, seek snapshots, CPU-to-layer synchronization, and D3D12 headless rendering now have passing evidence for the adopted root-level model-box slice. The full interactive desktop session was not part of this headless workflow.

### Extended Core and seek/replay verification: 2026-12-09

- `ArtifactCorePhysics3DContractTest` now covers five cases: composition stepping and snapshot restore, invalid/duplicate bodies, malformed snapshot rejection without partial mutation, box-stack and sphere-floor contacts, and the 256-body cap plus body lifecycle. CTest passed ten consecutive repetitions (50 individual GoogleTest case executions).
- Capacity-contract review confirmed that Jolt's world limit also counts the static floor. `Physics3DWorld` now initializes Jolt with one extra slot, preserving the declared 256-body dynamic capacity; the boundary and lifecycle case passes at that limit.
- The focused Artifact D3D12 offscreen test passed three consecutive runs. It seeks from frame 8 to cached frame 4, verifies the restored pose, then replays through frame 8 and checks the same position and rotation.
- Captures in `experiments/Physics3DLab/captures/app_renderer_20261209_moretests/run_01/` were visually inspected. The replay frame-8 image is pixel-identical to the original frame-8 image; the two PNGs share SHA-256 `dd6c85afbed1a5848d6838473196d66b294bf406c54cb5b406da5842ba4873a4`. Before-step and seek-frame-4 hashes are respectively `b93d4cd17e3ef9e152fe1c326479d9805477c464de80f0ad3356e5f679fd1a45` and `40dff2f56bf3988487a25493230ddcacfdffce5ea3e1bbe9a654a7e3320c967a`. All states reproduced identically across three runs.

## Promotion boundary

Every listed gate requirement is now evidenced in the lab report and manifest, so the scoped exception in `AGENTS.md` is active for the selected `ArtifactCore` and `Artifact` rigid-body slice. Keep trial fixtures and generated captures in the lab unless a test is intentionally promoted to the existing root test graph. The gate does not authorize new event wiring, third-party/submodule edits, UI operations prohibited by `AGENTS.md`, or unrelated feature expansion.
