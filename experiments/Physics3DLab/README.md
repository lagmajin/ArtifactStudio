# Physics3DLab

**最終更新:** 2026-12-09

This standalone project evaluates 3D rigid-body behavior using Jolt Physics v5.7.0. It is isolated from the ArtifactCore and Artifact build graph so donor integration can be tested without changing production child repositories. It builds a single C++ test runner and fetches the pinned donor into the build tree; it does not vendor Jolt source.

## Scope and boundaries

- CPU rigid bodies only; no Jolt GPU compute, editor UI, Qt, Diligent, or desktop process.
- Fixed-step cases: free fall, resting box stack, high-speed wall impact with linear-cast motion, and scene-size stress. The trial matrix covers three fixed rates, three collision-step budgets, and three velocity/position solver iteration settings.
- Background CTest validates physical invariants. `run_trials.py` performs the repeated and parameter-matrix runs and writes raw output under the ignored `captures/` directory.
- Every runner process tracks Jolt allocation callbacks and requires the world-scoped live bytes to return to the post-registration baseline. The lifecycle case recreates a 64-body world five times in one process; stack quality profiles each repeat five times and report final-position error against the default profile.
- The runner also records Jolt allocation calls and bytes during the `Update` loop. The fixed 16 MiB temporary allocator is included in Jolt callback totals and listed separately for clarity; CRT bookkeeping and OS/thread-stack memory are outside the callback counter.
- `capture_png.py` creates small headless debug projections from CSV state samples. These inspect motion and collision, drawing boxes as squares and spheres as disks; they are not screenshots of Artifact and do not prove render parity.
- Jolt is used as a linked dependency. No donor implementation code is copied. The full MIT notice is recorded in `docs/THIRD_PARTY_NOTICES.md`, and the Artifact deploy copy places it beside the executable.

## Build and run

This is a reduced-closure standalone suite, so use the prescribed standalone path and the standard Windows Clang toolchain configuration. The repository's shared root test tree has a different dependency graph and is not reused.

```powershell
$repoRoot = (Resolve-Path .).Path
$buildDir = Join-Path $repoRoot 'out/standalone-build/x64-Debug-Agent/Physics3DLab'
$clangCl = 'C:/Program Files/Microsoft Visual Studio/18/Community/VC/Tools/Llvm/x64/bin/clang-cl.exe'
cmake -S experiments/Physics3DLab -B $buildDir -G Ninja `
  -DCMAKE_BUILD_TYPE=Debug `
  "-DCMAKE_CXX_COMPILER=$clangCl"
cmake --build $buildDir --config Debug --target Physics3DLabRunner --parallel 4
ctest --test-dir $buildDir -C Debug --output-on-failure
python experiments/Physics3DLab/run_trials.py --binary "$buildDir/Physics3DLabRunner.exe"
```

Before configuring, inspect any existing `CMakeCache.txt` at the selected binary directory and confirm source root, Ninja generator, `clang-cl`, Debug configuration, and MSVC ABI. Do not reuse the root test build tree or mix another compiler/configuration into this directory.

## Evidence

`fixtures/trial_plan.json` fixes the donor, units, scenario intent, and trial matrix. The runner creates CSV/JSON/PNG outputs in `captures/`; generated data is ignored. The tracked `manifest.json` records the environment, trial outcomes, selected capture hashes, and review notes. Do not add all sweep output to Git. Any manually selected capture must be individually force-added and documented with its fixture, settings, date, source, and hash.

See [the adoption gate](../../../docs/technical/PHYSICS_3D_RND_ADOPTION_GATE.md) and [the milestone](../../../docs/planned/MILESTONE_PHYSICS_3D_RND_2026-12-08.md). Passing the gate permits the selected small slice to be introduced to ArtifactCore and Artifact; it does not approve unrelated changes or third-party/submodule edits.
