# Agility SDK 1.621 / SM 6.10 Neural Irradiance Inference Plan

**最終更新:** 2026-12-05
**Status:** Completed with the pre-registered hardware stop condition. Agility runtime 1.621.0 loaded through Diligent and the SM 6.10 LinAlg smoke shader compiled with DXC 1.10.2611.19. The RTX 4070 Ti driver exposed only SM 6.9, LinAlg tier 0, and no FP32 thread-vector multiply support, so no NIV inference dispatch, image output, or timing run was performed. No app integration was made.

## 1. Purpose and decision boundary

Measure whether DirectX 12 Shader Model 6.10 LinAlg Matrix can run the existing Neural Irradiance Volume Fourier MLP inference correctly and within the existing latency target on the RTX 4070 Ti workstation.

This is an isolated execution-path experiment. It does not retrain the model, change the frozen R0/R1 quality gates, or authorize product integration. The current Fourier and hash-grid checkpoints remain rejected for product consideration because both failed the pre-registered quality, tail-error, and 1080p latency gates. An inference speedup alone cannot reverse that decision.

Use Diligent for device, resource, pipeline, dispatch, synchronization, and readback operations. Native D3D12 access is limited to read-only capability queries through Diligent's existing D3D12 device interface. Do not add UI, event wiring, or a production render path.

## 2. Candidate, controls, and reference

| Path | Role | Output reference |
|---|---|---|
| Existing Fourier MLP checkpoint, scalar FP32 HLSL on D3D12 | Same-device control and fallback | PyTorch CUDA FP32 output from the same checkpoint |
| Existing Fourier MLP checkpoint, SM 6.10 LinAlg Matrix on D3D12 | Candidate | Scalar D3D12 output and PyTorch CUDA FP32 output |
| Scalar FP32 HLSL on Vulkan, if the isolated harness can use the same Diligent interface | Cross-backend control | PyTorch CUDA FP32 output |
| Matched-budget SH probe field | Method-quality control only | Existing frozen R0/R1 reference data |

The checkpoint is `temp/NeuralIrradianceLab/rd1/niv_fourier_mlp.pt`. Record its SHA-256, exporter revision, runtime and driver versions, selected adapter, SDK/runtime path, DXC version, reported shader model, and LinAlg capability result in the run manifest. Generated weights, arrays, binaries, and full sweeps stay under ignored `temp/`.

If the checkpoint or frozen query arrays are unavailable, stop and record the missing prerequisite; do not substitute random or newly trained weights.

## 3. Fixture and fixed conditions

- Reuse the fixed 128 held-out position/normal queries, 32 moving-world queries, and existing 128×128 image fixture from R0/R1. Keep the world-position normalization, Fourier frequencies, hidden-layer activations, output softplus, FP32 PyTorch reference, and checkpoint unchanged.
- The implementation control may use FP32 HLSL. The LinAlg candidate may pack weights and vectors to a lower-precision format only when the chosen D3D12 LinAlg operation reports support. Record every conversion and keep the unconverted checkpoint hash.
- For throughput, use 1,920×1,080 seeded position/normal inputs. Record the seed and input hash; use the same inputs for all paths. Measure model inference only, excluding input generation and presentation, matching the prior R1 benchmark boundary.
- Keep outputs in scene-linear RGB. Do not apply display mapping before numeric comparison. The harness returns irradiance RGB rather than a complete RGBA rendered frame, so alpha compositing is out of scope for this kernel experiment and cannot be claimed as tested.
- Use 10 warmups and 50 measured runs, GPU timestamps where supported, and report median, p95, and maximum. Report incremental GPU memory and keep it below the existing 1 GiB limit.

## 4. Pre-frozen checks and gates

1. **SDK/runtime:** Require Agility runtime 1.621.0 / `D3D12SDKVersion=621` and DXC 1.10.2611.19. Record the loaded runtime path and versions. A version mismatch or failed device creation is a failed prerequisite, not a shader result.
2. **Device/feature:** Require D3D12 hardware device creation through Diligent and a positive runtime LinAlg capability result for every operation, datatype, and shape used by the candidate. PSO creation must also pass runtime validation. If the installed driver does not expose the feature, stop the hardware candidate and record it as unsupported; do not install or change a driver as part of this run.
3. **Kernel correctness:** First measure scalar D3D12 HLSL against PyTorch FP32 on the fixed held-out and moving queries. Derive an absolute/relative error tolerance from that baseline and freeze the tolerance in the manifest before measuring the LinAlg candidate. Then report MAE, RMSE, p95, p99, and maximum per-channel absolute error for LinAlg versus both references. Out-of-range, NaN, or infinite output is an unconditional failure.
4. **Method quality:** Keep the original R1 paired-quality and p95-error gates unchanged. Since the checkpoint already fails those gates, this experiment cannot pass product quality even if LinAlg matches its output perfectly. Re-render the existing 128×128 fixture only as diagnostic evidence; compare whole image and existing regions to the path-traced reference and SH control.
5. **Determinism and temporal behavior:** Repeat the same query set three times and compare matched world-space moving queries. Record repeat error and any frame-to-frame variation. This network has no temporal state, so unchanged inputs should produce results within the frozen kernel tolerance.
6. **Latency and memory:** The LinAlg hardware candidate passes the execution-path target only if 1080p model-only p95 is at or below 16.67 ms, incremental GPU memory is below 1 GiB, and output passes the frozen kernel-correctness tolerance. This is not a product acceptance gate while method quality remains failed.
7. **Backend/resolution:** Compare LinAlg D3D12 and scalar D3D12 on the same device and data. Run the scalar Vulkan control when supported by the harness; otherwise mark Vulkan parity unverified with the concrete blocker. The LinAlg API is DirectX-specific, so no LinAlg-on-Vulkan claim is made.

## 5. Required image and measurement evidence

- Retain numeric query outputs, comparison metrics, timing distributions, memory figures, feature/runtime diagnostics, and a manifest under `temp/NeuralIrradianceLab/rd2/` during the run.
- Retain only selected final images under `captures/rd2/` after review. Include the reference, SH control, scalar D3D12 output, LinAlg output, and normalized error image when the GPU run succeeds. Record source conditions, date, provenance, and SHA-256 in the manifest.
- Inspect full images and crops at 1:1 and enlarged scale. Report grid artifacts, banding, halos, color shifts, non-finite values, and spatially localized errors. Numerical similarity to the failed R1 checkpoint is implementation evidence only, not a quality pass.
- If hardware LinAlg is unavailable, retain no simulated performance claim. A compile-only or WARP run may establish shader/API correctness but must be labeled separately and cannot satisfy hardware latency.

## 6. Completion and stop conditions

Complete this R&D only with the run manifest, evidence, metric definitions, visual review status, results against all applicable gates, known limitations, and a clear adopt/defer/reject decision for this inference backend. Until both method-quality and execution-path gates pass, leave both checkpoints out of the product renderer.

Stop if D3D12 creation still falls back or fails, if Diligent requires changes beyond a narrow shader-model capability probe, if LinAlg operation support cannot be queried safely, or if the candidate would need native command recording outside Diligent's ownership/state tracking.
