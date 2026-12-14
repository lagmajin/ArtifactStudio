# Physics3DLab

**最終更新:** 2026-12-09

This standalone project evaluates 3D rigid-body behavior using Jolt Physics v5.7.0. It is isolated from the ArtifactCore and Artifact build graph so donor integration can be tested without changing production child repositories. It builds a single C++ test runner and fetches the pinned donor into the build tree; it does not vendor Jolt source.

## Scope and boundaries

- CPU rigid bodies only; no Jolt GPU compute, editor UI, Qt, Diligent, or desktop process.
- Fixed-step cases: free fall, resting box stack, high-speed wall impact with linear-cast motion, scene-size stress, a mixed static/kinematic/dynamic contact fixture, horizontal sliding, restitution rebound, isolated linear/angular damping, density-controlled impact, collision-layer pair filtering, and sensor pass-through. The mixed fixture drives a kinematic pusher into a dynamic sphere between a fixed floor and wall, then verifies that the static and kinematic bodies respect their motion contracts. The baseline matrix covers three fixed rates, three collision-step budgets, and three velocity/position solver iteration settings.
- Background CTest validates physical invariants. `run_trials.py` performs the repeated and parameter-matrix runs and writes raw output under the ignored `captures/` directory.
- Every runner process tracks Jolt allocation callbacks and requires the world-scoped live bytes to return to the post-registration baseline. The lifecycle case recreates a 64-body world five times in one process; stack quality profiles each repeat five times and report final-position error against the default profile.
- The runner also records Jolt allocation calls and bytes during the `Update` loop. The fixed 16 MiB temporary allocator is included in Jolt callback totals and listed separately for clarity; CRT bookkeeping and OS/thread-stack memory are outside the callback counter.
- `capture_png.py` creates small headless debug projections from CSV state samples. These inspect motion and collision, drawing boxes as squares, spheres as disks, and a short speed marker for nonzero angular velocity; they are not screenshots of Artifact and do not prove render parity.
- `run_material_trials.py` sweeps friction and restitution at three fixed-rate/collision-step pairs, with five repeats per setting. It checks deterministic CSV hashes, monotonic slide/rebound response, finite bounded states, and allocator teardown, and records selected response captures under ignored `captures/` output.
- `run_body_control_trials.py` sweeps shape density, linear damping, angular damping, gravity factor, and CCD across the fixed-rate, collision-step, solver-quality, and five-repeat matrix. It checks repeated CSV hashes, bounded and finite state, monotonic control response, expected CCD wall stopping plus a coarse-step discrete tunneling control, invalid values, allocator teardown, and captures selected low/high cases under ignored `captures/` output.
- `run_collision_relationship_trials.py` repeats allowed/blocked object-layer pairs and a static sensor crossing across three rates, collision-step budgets, solver-quality profiles, and five repeats. It checks state and contact-callback repeatability, verifies filtered impacts and unfiltered pass-through, confirms that sensor overlap does not deflect the body, checks allocator teardown, and maps three selected debug projections to their source CSVs.
- Jolt is used as a linked dependency. No donor implementation code is copied. The full MIT notice is recorded in `docs/THIRD_PARTY_NOTICES.md`, and the Artifact deploy copy places it beside the executable.

## Build and run

This reduced-closure standalone suite requires CMake 4.4.4 or newer. Use the prescribed standalone path and the custom Windows Clang 24 SLOC toolchain configuration. The repository's shared root test tree has a different dependency graph and is not reused.

```powershell
$repoRoot = (Resolve-Path .).Path
$buildDir = Join-Path $repoRoot 'out/standalone-build/x64-Debug-Agent/Physics3DLab'
$clangCl = 'V:/clang-sloc/build/bin/clang-cl.exe'
cmake -S experiments/Physics3DLab -B $buildDir -G Ninja `
  -DCMAKE_BUILD_TYPE=Debug `
  "-DCMAKE_CXX_COMPILER=$clangCl"
cmake --build $buildDir --config Debug --target Physics3DLabRunner --parallel 4
ctest --test-dir $buildDir -C Debug --output-on-failure
python experiments/Physics3DLab/run_trials.py --binary "$buildDir/Physics3DLabRunner.exe"
python experiments/Physics3DLab/run_material_trials.py --binary "$buildDir/Physics3DLabRunner.exe"
python experiments/Physics3DLab/run_body_control_trials.py --binary "$buildDir/Physics3DLabRunner.exe"
python experiments/Physics3DLab/run_collision_relationship_trials.py --binary "$buildDir/Physics3DLabRunner.exe"
```

Before configuring, inspect any existing `CMakeCache.txt` at the selected binary directory and confirm source root, Ninja generator, `clang-cl`, Debug configuration, and MSVC ABI. Do not reuse the root test build tree or mix another compiler/configuration into this directory.

## Evidence

`fixtures/trial_plan.json` fixes the donor, units, scenario intent, and trial matrix. The runner creates CSV/JSON/PNG outputs in `captures/`; generated data is ignored. The tracked `manifest.json` records the environment, trial outcomes, selected capture hashes, and review notes. Do not add all sweep output to Git. Any manually selected capture must be individually force-added and documented with its fixture, settings, date, source, and hash.

See [the adoption gate](../../../docs/technical/PHYSICS_3D_RND_ADOPTION_GATE.md), [the completed R&D milestone](../../../docs/done/MILESTONE_PHYSICS_3D_RND_2026-12-08.md), and [the production roadmap](../../../docs/planned/MILESTONE_PHYSICS_3D_PRODUCTION_2026-12-09.md). Passing a scoped trial permits only the listed Core/App slice; it does not approve unrelated changes or third-party/submodule edits.

## Fracture trial (3D Voronoi breaking)

**最終更新:** 2026-12-13

Trial-only clean-room generator (`src/Fracture3DGenerator.hpp`): deterministic jittered-grid seeds inside a 1 m box, convex cells from bisector half-space clipping, divergence-theorem volume per cell. The runner spawns each cell as a Jolt `ConvexHullShape` body in two scenarios: `fracture_drop` (free-fall settle) and `fracture_burst` (radial burst speed, default 3 m/s in the matrix). Invariants: zero dropped fragments, fragment volume within 2% of the box volume, finite bounded states, settled speeds, and Jolt allocator teardown.

```powershell
python experiments/Physics3DLab/run_fracture_trials.py --binary "$buildDir/Physics3DLabRunner.exe"
```

The matrix sweeps fragment counts 8/27/64 (125 stress, different seed), three fixed-rate/collision-step pairs, three solver profiles, and five repeats, plus a five-cycle 64-fragment lifecycle. Results and debug-projection captures stay under the ignored `captures/` tree until manually inspected and hash-mapped. CTest cases: `Physics3DLab.FractureDrop`, `Physics3DLab.FractureBurst`, `Physics3DLab.FractureStress`.

Gate checkpoint (2026-12-13): 276 trials passed with identical five-repeat CSV hashes per setting, zero dropped fragments, zero maximum volume error, and leak-free lifecycle; CTest passed 18/18 on the custom Clang 24 SLOC standalone tree. The three selected captures were visually inspected (settled drop pile, radial burst scatter, bounded 125-fragment stress pile). Run `fracture_20261213T004241Z` and its hashes are recorded under `fracture_trial` in `manifest.json`. Criteria 1–6 are complete; see `docs/planned/MILESTONE_FRACTURE_3D_2026-12-13.md`. Core/App promotion still requires its own build authorization and criterion-7 verification before the slice may be called adopted.
