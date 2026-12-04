# Neural Irradiance Volume R1 results

**最終更新:** 2026-12-04

## Decision

Reject both tested Python NIV configurations for product consideration. Each failed the frozen held-out quality and tail-error gates, and each missed the 16.67 ms model-only 1080p inference ceiling. Both were deterministic for repeated identical inputs and stayed below the 1 GiB incremental-memory limit.

This is a no-go for these prototypes, not a rejection of Neural Irradiance Volumes as a research method. Neither candidate was integrated into Artifact. The baseline SH field outperformed both with nearly the same FP32 model data size.

## Conditions

- Synthetic 36-triangle Cornell-room-style diffuse scene; five-bounce cosine-sampled CPU Monte Carlo reference.
- R0 held-out set: 128 fixed position/normal queries, each labeled at 32,768 spp.
- SH control: uniform 8×8×8 second-order real-SH probe grid, 492 valid probes, 53,136 coefficient bytes, 24 directions × 512 spp per probe.
- Each candidate: 4,096 seeded mixed surface/volume training queries at 512 spp; 12,000 Adam steps; batch size 1,024.
- Candidate image: 128×128 indirect-only linear RGB at 2,048 spp per visible query. This reference is visibly noisy and the image metrics are diagnostic only.
- Performance: RTX 4070 Ti, PyTorch CUDA model-only 1920×1080 inputs, 10 warmups and 50 measured runs; excludes G-buffer generation, direct light, and presentation.
- Paired comparison: 10,000 query-row bootstrap resamples with fixed seed 20261244.

## Results

| Candidate | FP32 state bytes | Held-out MAE / RMSE | Held-out p95 error | Paired MSE 95% CI (SH − candidate) | 1080p p95 | Extra allocated VRAM | Outcome |
|---|---:|---:|---:|---:|---:|---:|---|
| Fourier MLP, width 64 | 48,172 | 0.11616 / 0.15516 | 0.30044 | [-0.02471, -0.00599] | 26.08 ms | 159,383,552 B | Quality, tail, and latency fail |
| Five-level hash grid + width-28 MLP | 55,516 | 0.20147 / 0.29043 | 0.51001 | [-0.12879, -0.04056] | 32.59 ms | 140,247,040 B | Quality, tail, and latency fail |
| SH probe control | 53,136 | 0.04976 / 0.09166 | 0.12431 | — | — | — | Baseline |

The tail-error limit was 0.16692. Both bootstrap intervals are entirely below zero, meaning the candidate's per-query squared error was worse than SH on this held-out set. Repeated identical-query inference had maximum difference 0.0 for both candidates. Both stayed under the 1 GiB memory ceiling.

## Image and moving-query checks

| Candidate | 128×128 linear-RGB MAE vs path-traced reference | 32-point moving-query MAE |
|---|---:|---:|
| Fourier MLP | 0.02525 | 0.08222 |
| Hash grid | 0.04267 | 0.17237 |
| SH control | 0.01276 | — |

The image reference is noisy at 2,048 spp. The Fourier image shows grid artifacts; the hash image shows mottled variation. Human review remains pending, but neither candidate can pass the numeric acceptance gates as measured.

## Limits and next useful experiment

This study uses a small original Python implementation, a synthetic diffuse room, and CPU Monte Carlo labels. It does not reproduce the paper's complete capacity sweep or optimized runtime. It does not measure Artifact rendering, Diligent, D3D12/Vulkan parity, or 1080p image quality. Alpha difference is zero because the opaque alpha channel is copied unchanged by the review harness; the model predicts irradiance only.

If this line is resumed, first reduce reference and training-label noise and test a stable target-normalized loss/generalization setup. Register that run against the unchanged R0 gates before training. Do not integrate either current checkpoint.

## Reproduction

Use the pinned isolated environment described in `requirements.txt`; the virtual environment and unreviewed arrays/checkpoints remain under ignored `temp/`.

```powershell
.\temp\NeuralIrradianceLab-venv\Scripts\python.exe experiments/NeuralIrradianceLab/measure_controls.py
.\temp\NeuralIrradianceLab-venv\Scripts\python.exe experiments/NeuralIrradianceLab/run_experiment.py --full --candidate fourier
.\temp\NeuralIrradianceLab-venv\Scripts\python.exe experiments/NeuralIrradianceLab/run_experiment.py --full --candidate hash
```

See `fourier_metrics.json`, `hash_metrics.json`, and `manifest.json` files for full distributions, environment, training details, and source hashes. Selected PNGs and SHA-256 provenance are listed in `manifest.json` in this directory.
