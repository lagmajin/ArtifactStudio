# Agility SDK 1.621 NIV capability results

**最終更新:** 2026-12-04

## Decision

Stop the hardware NIV candidate at the registered feature gate. The Agility SDK 1.621.0 runtime loaded through a Diligent D3D12 device on the NVIDIA GeForce RTX 4070 Ti, but the installed 610.88 driver exposed Shader Model 6.9, Linear Algebra tier 0, and no FP32 thread-vector multiply support. The candidate therefore did not dispatch.

No NVIDIA driver was installed or changed. No product renderer or runtime integration was made. This is an unsupported execution-path result for the current driver, not evidence that the trained model or a future supported driver produces a particular output or performance.

## What ran

- Configured and built only the opt-in `NeuralIrradianceAgilityProbe` target in the existing `out/build/x64-Debug-Agent` tree. Diligent D3D12 capability detection succeeded.
- Loaded `D3D12Core.dll` version 1.621.0.0 from the probe's build output and created a Diligent D3D12 device on the RTX 4070 Ti.
- Compiled a 4×4 FP32 LinAlg Matrix API smoke shader to DXIL with DXC 1.10.2611.19. This confirms shader/API compilation only; it is not GPU dispatch or NIV inference.
- Queried Shader Model 6.10 and the FP32 thread-vector multiply feature read-only through the Diligent D3D12 device interface. Both returned successful query HRESULTs, with unsupported values.

## Evaluation status

| Check | Result |
|---|---|
| Runtime and device prerequisite | Pass: Agility 1.621.0 loaded; Diligent created the RTX 4070 Ti device |
| HLSL API compile smoke | Pass: 4×4 FP32 shader compiled; no dispatch occurred |
| SM 6.10 runtime support | Fail: highest reported model is 6.9 (`0x69`) |
| LinAlg FP32 operation support | Fail: tier 0; support flags 0 |
| NIV kernel correctness and determinism | Not run: hardware feature gate stopped the candidate |
| Image quality and visual review | Not run: no candidate image was generated |
| Latency and incremental GPU memory | Not measured: no inference dispatch occurred |
| Vulkan parity | Not run: the unsupported D3D12 candidate stopped before backend comparison |
| Method-quality/product gate | Remains no-go: both existing R1 candidates already failed the frozen quality, tail-error, and 1080p latency gates; this capability probe does not alter that result |
| Color/alpha and temporal image checks | Not evaluated here: no image was generated and the probe does not change rendering output |

The prior R1 Fourier checkpoint and frozen control arrays remain identified by their hashes in `manifest.json`. There are no new images, arrays, simulated timing results, or visual quality claims in this run.

## Evidence and reproduction boundary

The curated capability record is `capability.json`; hashes and tool/package provenance are in `manifest.json`. Raw runtime output, build logs, package archives, and compiled DXIL remain under ignored `temp/` and `out/` paths. The pre-registered criteria and stop rule are in `../../EVALUATION_PLAN_AGILITY_621.md`.

For the platform context, Microsoft's [Agility SDK 1.621 announcement](https://devblogs.microsoft.com/directx/agility-sdk-1-621-retail-and-shader-model-6-10/) describes the SM 6.10 rollout and the NVIDIA developer-driver requirement for LinAlg support on RTX GPUs. The current machine was left on driver 610.88.
