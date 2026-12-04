# Neural Irradiance Volume R&D — image evaluation plan

**最終更新:** 2026-12-05
**Status:** R0 baselines and gates are recorded; both bounded R1 candidates failed the pre-frozen quality and latency gates. R3 rejects these configurations for product consideration; no product integration was made.

## 1. Purpose and scope

Evaluate whether a compact Neural Irradiance Volume (NIV) can reconstruct diffuse indirect illumination for a static 3D environment and previously unseen moving objects, with useful image quality and cost on the available workstation.

This is an isolated research prototype under `experiments/NeuralIrradianceLab/`. It does not authorize a product renderer change, UI, default change, or feature adoption. The first prototype will use an original synthetic scene and an independent path-traced reference. A successful lab result will only justify a separate integration design.

The paper represents irradiance as a function of world position and surface normal, trains the model on path-traced irradiance, and evaluates it from position and normal buffers. Its reported RTX 4090 timings are reference claims, not Artifact targets. The authors' publication listing links the paper PDF but no implementation code; the lab will be an original implementation from the paper description.

## 2. Target, controls, and reference

| Item | Role | Ground truth? |
|---|---|---|
| Independently path-traced indirect irradiance for held-out `(position, normal)` queries | Primary reference for the learned field | Yes, within the recorded path-tracing noise and scene contract |
| High-sample path-traced linear render of the fixture | Image-level quality reference | Yes, within the recorded convergence error and matching Lambertian material contract |
| Uniform second-order spherical-harmonic probe grid at a matched storage budget | Classical GI control | No; quality/performance control |
| Artifact's existing PBR + environment IBL + shadow output, if an existing offline render route can produce it | Product-context control | No; it is not a GI ground truth |

Do not describe the paper's reported quality or timing as an Artifact measurement. If the path-traced reference cannot be generated and convergence checked, quality remains unverified and no candidate can pass.

## 3. Evaluation fixture and provenance

Create the fixture procedurally in the lab so no third-party asset license or untracked source image is needed:

- A Cornell-box-style room with diffuse walls of distinct colors, a ceiling emitter, and two static diffuse objects.
- A separate small diffuse sphere or box that moves through fixed world-space sample locations without changing the room's baked illumination.
- A fixed camera view for image comparisons and a short deterministic camera/object sequence for temporal checks.
- Seeded sampling. Record the generator revision, seed, scene dimensions, material albedos, emitter power/shape, camera, path depth, sample counts, and hashes in each capture manifest.

Initial development renders may use 512×512. Quality and timing results intended for comparison use 1920×1080. Keep the same geometry, light, camera, and color contract across the candidate, controls, and reference.

## 4. Fixed image conditions

- Use scene-linear floating-point RGB throughout training, inference, and measurement. Do not apply an OCIO/display transform before numeric comparison.
- Use opaque diffuse materials for the first pass. Record the input alpha and require output alpha to remain unchanged. Transparency, glossy/specular response, emissive GI feedback, and HDR display mapping beyond the linear reference are out of scope for this pass.
- Train only the diffuse indirect irradiance field. Preserve direct illumination, emission, and the existing material albedo in the reconstruction.
- Fix camera transforms, frame IDs, sample seeds, and output dimensions. Save source measurements separately from display-normalized review images.
- For the bounded R1 run, the visual fixture is 128×128 at 2,048 samples per visible surface query, matching the frozen visual-review gate. The separate 1920×1080 timing run uses synthetic position/normal inputs and establishes model-only throughput; it is not a 1080p image-quality result.
- For the moving-object sequence, distinguish expected image motion from instability by comparing matched world-space query positions and normals as well as the rendered frames.

## 5. Candidate and control setup

The first registered candidate is the paper's smaller model variant: a four-layer, width-64 coordinate MLP with eight-band Fourier position encoding, raw normal input, and training to predict pre-integrated diffuse irradiance `E(x,n)`. If this underfits, a later candidate may use a multi-level hash encoding (2, 4, and 6 levels); those variants are not part of the initial candidate comparison. Do not assume the paper's 4090 timings transfer to the RTX 4070 Ti.

Generate training targets with an independent path tracer. Use volume samples plus a surface-sample subset, and reserve disjoint positions, normals, camera views, and moving-object locations for validation. Record model architecture, parameter count, precision, optimizer, learning-rate schedule, sample distribution, training iterations, random seeds, and weight hash.

Compare against the matched-memory SH probe control and the path-traced reference. Artifact's PBR/IBL/shadow image is an additional context control only if it can be obtained through an existing non-UI/offline route; do not add event wiring or a new UI path to obtain it.

## 6. Required evaluation and gates

Numeric gates will be frozen in `captures/rd0/gates.json` after the reference and both controls are measured, and before candidate result images are generated. Do not choose thresholds after viewing candidate results.

| Required item | Region and method | Gate policy |
|---|---|---|
| Effect correctness | Zero diffuse albedo, neutral indirect scale, and enabled/disabled comparison; verify direct and emissive terms are not learned or added twice | Exact contracts are required for disabled/neutral behavior; other numeric tolerances are set from the R0 control precision before R1 |
| Field fidelity | Held-out position/normal queries, full frame, corners, contact regions, wall boundaries, and novel-object positions; report RGB/luminance MAE, RMSE, p95/p99, maximum error, and error maps | Compare with path-traced reference and matched-memory SH control. Freeze relative gates after R0; no single aggregate metric proves quality |
| Image detail and leaks | Full frame plus equal-scale crops of wall corners, contact shadows, object self-occlusion, and volume boundaries | Human visual review is required. Any visible light leak, boundary seam, or major loss of contact detail blocks a pass |
| Color and alpha | Linear RGB distribution and reference difference; output alpha compared with input alpha | Alpha must be unchanged. Record luminance/RGB min, max, mean, percentiles, non-finite count, and clipping policy |
| Temporal stability | Deterministic repeated queries, static-camera moving-object sequence, and fixed world-space points across the camera sequence | Report frame-to-frame variation only after motion correspondence. A visible flicker or stale lighting trail blocks a pass |
| Resolution and path | 512×512 development; 1920×1080 candidate results. Isolated CUDA/PyTorch inference first | This lab cannot claim Diligent, Artifact viewport, Render Queue, D3D12, or Vulkan parity. Those remain unverified until a later authorized integration evaluation |
| Performance and memory | RTX 4070 Ti 12 GB, driver 610.88; warm-up separated from steady-state; record inference time, training time, peak VRAM, model bytes, and output size | Measure controls first and freeze a practical budget before the candidate comparison. Report the paper's RTX 4090 figures only as context |

### Image statistics

Measure the entire frame and separately defined masks for diffuse surfaces, corners, contact regions, moving-object surfaces, and volume boundaries. Record mask generation method and pixel/query counts. Report distributions and high-percentile/max errors with the mean. PSNR/SSIM may be included as supporting measures but cannot establish correctness or visual quality by themselves.

### Visual review

Retain full-frame and crop images under `captures/<rd>/`. Review the reference, SH control, and candidate at the same scale and display mapping. Reviewers must look for light leaks, over-darkening, missing high-frequency contact shadows, spatial seams, and temporal trails. Record reviewer, date, defects, and disposition in the capture manifest.

## 7. Stages and completion

| Stage | Work | State |
|---|---|---|
| R0 | Confirm Python/runtime compatibility, implement deterministic fixture and path-traced query reference, run control convergence, freeze numeric gates | Complete for the isolated lab; evidence and gates are in `captures/rd0/` |
| R1 | Compare Fourier MLP and a storage-bounded multilevel hash NIV candidate against the identical SH control and held-out reference | Complete; both candidates failed the paired quality and tail-error gates |
| R2 | Run held-out spatial, image, temporal, resolution, and resource evaluation | Bounded checks complete; 128×128 image review was diagnostic, and 1080p was model-only. Full-resolution product rendering remains out of scope after the quality failures |
| R3 | Record adopt/reject/defer decision, limitations, and any separate product-integration acceptance criteria | Reject both tested prototype configurations for product consideration; see `captures/rd1/RESULTS.md` |

R&D completion requires R0–R3 evidence, a decision, unresolved issues, and reproduction instructions. A partial or unmeasured result remains incomplete. A lab pass does not authorize product integration.

## 8. Environment and limitations

- Available GPU observed on 2026-12-04: NVIDIA GeForce RTX 4070 Ti, 12,282 MiB, driver 610.88, compute capability 8.9.
- Python 3.11.16 is available as an isolated interpreter. PyTorch, Mitsuba 3, and OpenImageIO are not installed in the current Python environment; NumPy and OpenCV are present.
- The isolated `temp/NeuralIrradianceLab-venv` currently contains PyTorch 2.14.1+cu130, Mitsuba 3.9.1, and NumPy 2.4.6. Mitsuba's `cuda_ad_rgb` Cornell-box 32×32, 4-spp smoke render completed on the RTX 4070 Ti.
- Put any virtual environment and all unreviewed generated renders, arrays, weights, and sweep outputs under the ignored repository `temp/` directory. Keep scripts, plans, fixtures-as-source, and selected manifests in this lab. Move only individually selected final image evidence into `captures/` after the evaluation gates are frozen; force-add only selected evidence with provenance and hashes.
- No official NIV source implementation or weights were linked from the checked author publication listing. Any model, training code, and reference adapter must be original and documented; do not copy a third-party engine implementation into Artifact.
- CUDA results on this GPU are a research-lab lane only. Diligent D3D12/Vulkan behavior, Artifact color/alpha contracts, render-queue behavior, and production frame-time impact are unverified.

### Exploratory pilot excluded from acceptance

A quick pilot was run while wiring the data/training path, before R0 controls and numeric gates were frozen. It is implementation-debug evidence only and must not be used to claim quality, pass a gate, or set a post-hoc threshold. It used 1,024 training queries at 32 spp, 128 held-out queries at 256 spp, 2,500 optimizer steps, and a 64×64 indirect-only view at 32 spp. Preliminary held-out irradiance MAE was 0.299, p95 absolute error 0.797, and the PyTorch-only 1920×1080 inference median was 25.1 ms. The low-spp preview is visibly noisy. The complete output and checkpoint remain under ignored `temp/NeuralIrradianceLab/rd0/`. R0 must first measure path-tracing convergence and the matched-memory SH control; R1 candidate comparisons start only after the gates are recorded.

### R0 baseline measurements

- A 32-query independent-repeat check at 32,768 spp gave irradiance RMSE 0.02035 against mean signal 0.28094 (7.24% relative); p95 absolute repeat difference was 0.04261. This supports using 32,768 spp for fixed-query references with the repeat tolerance recorded in the gates file.
- The uniform 8×8×8 second-order SH control had 492 valid probes, 53,136 FP32 coefficient bytes, and used 24 normal directions × 512 spp per probe. It was remeasured on the frozen 128 held-out queries with 32,768-spp labels before R1: MAE 0.04976, RMSE 0.09166, p95 absolute error 0.12431, p99 0.49392, maximum error 0.64700, and target mean 0.30291. The earlier 8,192-spp pilot control metrics are superseded and must not be used for acceptance.
- These are local control measurements for the synthetic room, not product quality evidence. Candidate acceptance must use the frozen paired comparison in `captures/rd0/gates.json`.

### R1 registered candidate run

- Candidate: four-layer width-64 MLP with eight-band Fourier encoding; 4,096 seeded mixed surface/volume training queries at 512 spp each; 12,000 Adam steps with batch size 1,024.
- Validation: reuse the exact R0 128 query positions, normals, 32,768-spp reference labels, and matched-memory SH outputs. Report 10,000 paired query-row bootstrap samples and the pre-frozen tail-error gate.
- Image review: 128×128 indirect-only path-traced reference, candidate, and SH control at 2,048 spp per visible query, with linear RGB error measurements and shared display mapping.
- Temporal/resource checks: three identical-query inferences, a 32-query moving-object world-space path with 32,768-spp labels, and a PyTorch CUDA 1920×1080 model-only benchmark after 10 warmups and 50 measured runs.
- Store unreviewed outputs under ignored `temp/NeuralIrradianceLab/rd1/`. Record only individually selected final review images and their provenance in `captures/rd1/` after inspecting the result.
- First-candidate result: held-out MAE 0.11616 and RMSE 0.15516 versus SH MAE 0.04976 and RMSE 0.09166. The 10,000-resample paired-MSE confidence interval was [-0.02471, -0.00599], and candidate p95 absolute error 0.30044 exceeded the 0.16692 limit. The Fourier candidate did not pass either numeric quality gate. Its 1080p model-only p95 was 26.08 ms (over the 16.67-ms ceiling); additional allocated VRAM was 159,383,552 bytes (under 1 GiB). Repeated identical inputs were bit-identical. The raw FP32 state dictionary tensors total 48,172 bytes including the Fourier frequency buffer, versus 53,136 bytes for SH coefficients.
- The 2,048-spp image reference is visibly Monte Carlo noisy at 128×128, so image metrics and image appearance are diagnostic only; the high-spp held-out query comparison remains the numeric quality decision.

### R1 follow-up candidate registration

- Because the Fourier candidate failed, a second candidate is registered in `captures/rd1/hash_candidate_registration.json` before training. It uses five 3D hash-grid levels (resolutions 8/16/32/64/128, table sizes 256/512/1024/2048/2048, two features per level) and a three-hidden-layer width-28 MLP.
- Its predicted FP32 parameter payload is 55,516 bytes, within 5% of the 53,136-byte SH control. It reuses all R0 query/reference/control data and the same frozen numeric gates. This variant tests whether local multiscale encoding improves the Fourier candidate without spending substantially more model storage.
- Hash result: held-out MAE 0.20147 and RMSE 0.29043; paired-MSE 95% interval [-0.12879, -0.04056]; p95 error 0.51001 versus the 0.16692 limit. The 1080p model-only p95 was 32.59 ms. It failed both quality gates and the latency gate; identical-query repeat difference was 0.0 and additional allocated VRAM was 140,247,040 bytes.

### R2 bounded checks and R3 decision

- Both variants were measured against the same 128 held-out queries and 32,768-spp references. Both passed exact repeated-inference stability and the 1-GiB incremental memory ceiling, but failed the frozen quality and tail-error gates. The Fourier MLP had 128×128 linear-RGB MAE 0.02525 versus 0.01276 for SH; the hash grid had 0.04267. The reference image itself shows visible Monte Carlo noise at 2,048 spp, so these image numbers do not override the held-out query result.
- The 32-point moving-object query path also showed substantial error (MAE 0.08222 Fourier; 0.17237 hash). The 1080p measurement is PyTorch model-only and does not include a G-buffer, direct light, presentation, or Artifact renderer work.
- Decision: reject both tested Python NIV configurations for product consideration and defer integration. This result does not reject Neural Irradiance Volumes as a method; the tested training/reference setup did not outperform the much simpler matched-storage SH control. Improve target quality and generalization, then re-register a new candidate before any further comparison.
- Human visual review remains pending. It is not an acceptance blocker for this no-go decision because both candidates already fail frozen numeric gates; the retained images are diagnostic, and the reference is visibly noisy.

## References

- Coomans et al., [Real-time Rendering with a Neural Irradiance Volume](https://doi.org/10.1111/cgf.70400), *Computer Graphics Forum* 45(2), 2026; [open paper](https://arxiv.org/abs/2602.12949).
- Existing 3D baseline evidence and pending renderer design: `docs/planned/DESIGN_3D_IBL_SHADOW_ENHANCEMENT_2026-11-13.md`.
- Shared image evaluation requirements: `docs/technical/IMAGE_EFFECT_RND_EVALUATION_RULES.md`.
