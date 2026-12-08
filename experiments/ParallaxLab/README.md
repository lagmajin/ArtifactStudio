# Parallax Lab

**最終更新:** 2026-11-19

Offline R&D for turning a still image into a small-motion 2.5D scene. The first round isolates parallax rendering and disocclusion from AI model quality by using synthetic ground-truth layers.

The image evaluation is preregistered in [`EVALUATION_PLAN.md`](EVALUATION_PLAN.md). It follows `docs/technical/IMAGE_EFFECT_RND_EVALUATION_RULES.md` and does not authorize a product renderer/UI change.

## Current round

- `parallax_lab.py` creates four deterministic 384x256 fixtures: a clean silhouette, thin branches, translucent glass, and overlapping depth layers.
- It renders exact layer-based oracle frames and a nearest-depth forward-splatted RGB-D image with no hole fill at disparities 0, ±2, ±4, ±8, and ±16 pixels.
- It records per-frame hole coverage, disocclusion precision/recall/IoU, largest hole component, region-specific RGB errors, foreground/edge alignment, 1 px thin-structure recall and component counts, runtime samples, image evidence, fixture provenance, and script/environment hashes.
- The baseline's 36 randomized 1:1 ROI comparisons are complete. Per-scene hard numeric gates and a separate visual gate were fixed before candidate execution in `EVALUATION_PLAN.md`.
- An initial mismatch (script omitted negative shifts) was corrected before candidate comparison. The old positive-only run folders remain as audit artifacts and are not protocol evidence. The authoritative 8-bit signed sweep is `captures/rd4_8bit_contract_baseline/` with repeat `captures/rd4_8bit_contract_repeat_20261117/`; all 352 generated PNG hashes and non-timing metrics match.
- `captures/rd0_signed_baseline/signed_overview_contact_sheet.png` compares oracle, no-fill output, and holes at ±8/±16 px as a downscaled overview.
- P3 screened Telea and Navier–Stokes inpainting at radii 3/8 px, then nearest-covered-pixel extension. All five pass numeric gates but fail the randomized 1:1 visual gate: diffusion adds tinted/doubled halos and strand ghosts; nearest-pixel extension adds hard streaks/steps and dotted branch edges. No method was accepted. Captures and blind packs are `captures/rd5_cv_inpaint_candidates/`, `reviews/rd5_candidates_blind_review/`, `captures/rd6_edge_inpaint_candidates/`, and `reviews/rd6_candidates_blind_review/`.
- P4 first surface-separated set (nearest plate, Telea r16/r32, NS r16/r32) reduces mean full/disocclusion MAE from 1.706/61.337 to 0.152–0.176/2.708–2.909, but all five fail the strict edge-geometry gate on negative `stacked_shapes` shifts and the blind visual gate (translucent cross/streak artifacts; occasional overlap edge fringes). Evidence: `captures/rd7_surface_separation/` and `reviews/rd7_surface_separation_blind_review/`. Further input-contract/surface research is needed; this lab does not evaluate production GPU output or authorize product integration.
- The source-observability audit (`captures/rd8_surface_observability/`) finds 0% fully unobserved target-visible foreground in `flat_disc` and `thin_branches`, but 100% mixed-alpha pixels in `soft_glass`; `stacked_shapes` reaches 1.86% unobserved foreground at +16 px and is direction-dependent. These fractions are over target-visible foreground only. The result points to alpha/depth association and hidden-surface identity as additional causes; it is not a real-image estimator.
- A separate diagnostic gave the renderer exact per-surface mattes/depth while withholding hidden RGB (`captures/rd9c_oracle_surface_metadata/`). Both nearest and Telea r16 achieved exact foreground geometry (IoU/edge precision/recall 1.0) and reduced mean full/disocclusion MAE to 0.1439–0.1473 / 1.5469–1.5727. This is an oracle-input upper bound, not a source-only candidate. The 36-card review showed Telea avoids the obvious nearest-color cross on translucent glass. Diagnostic pack: `reviews/rd9c_oracle_surface_metadata_blind_review/`.
- P4.2 hidden-color observability (`captures/rd10d_hidden_surface_color/`) found that constant opaque surface colors are trivial in these fixtures (median/affine mean MAE 0; nearest 0.01). `soft_glass` has no pure opaque samples and is not scored. This does not test texture recovery.
- P4.3 adds deterministic patterned surfaces under exact oracle geometry (`captures/rd11d_textured_hidden_surface/`). Mean hidden-pixel MAE: nearest 0.75, Telea r16 0.67, NS r16 14.61, median 124.17, affine-Huber 124.71. All query points are within 8 px of observed pure samples, so results only describe short-range exposure at patterned edges. The 120-card blind review is `reviews/rd11d_textured_hidden_surface_blind_review/`; flat-color predictors visibly lose the texture. These remain synthetic oracle-metadata diagnostics.
- P4.4 widens the relative layer shifts to 30.4 px at ±32 (`captures/rd12_wide_hidden_surface/`). Overall MAE: median/affine 16.42, nearest 0.24, Telea r16 0.25, NS r16 0.22; nearest/Telea/NS rise to 0.89/0.91/0.83 at +32 but stay near zero for negative offsets. Only 0.34% of queried pixels exceed 8 px from observed samples. Review: `reviews/rd12_wide_hidden_surface_blind_review/`. This is still primarily local edge continuation under exact layer metadata.
- P4.5 extreme ±64 (`captures/rd13_extreme_hidden_surface/`) raises the >8 px hidden-query share to only 3.96%. Overall MAE: nearest 1.15, Telea 1.00, NS 1.01; on the >8 px band at +64 those methods are 24.97–27.36. Review: `reviews/rd13_extreme_hidden_surface_blind_review/`. Stop increasing disparity for this geometry; a controlled thin-support/visible-island fixture is needed to study broad extrapolation.
- P4.6 controlled shutter (`captures/rd14_shutter_occlusion/`) makes 62.7% of 44,556 hidden queries farther than 8 px from a pure-known rear sample. Mean MAE: median/affine 16.50, nearest 18.40, Telea r16 17.02, NS r16 16.10. All 40 blind cards are in `reviews/rd14_shutter_occlusion_blind_review/`; local predictors show pattern phase errors/bands, while median/affine flatten texture. This closes the procedural broad-gap diagnostic; no method was selected.
- P4.7 source representation audit (`captures/rd15i_surface_representation/`) records only `source.png`, the saved union alpha, and scalar `depth.png` under `candidate_inputs/`, with evaluator labels separated. Of 908 neighboring source-surface identity transitions, 898 include an endpoint below 0.5 top-surface coverage and share the same scalar depth code; the 10 transitions with both endpoints at/above 0.5 have distinct codes. The equal-code cases are antialias/visibility-threshold transitions in this fixture, not evidence that clear opaque boundaries lose depth ordering. The rear-depth-swap counterfactual failed the registered identity check because the depth image changed, so no ownership comparison was scored. This is one synthetic representation audit, not proof of general non-identifiability and not a candidate result.
- P5a CC0 motion proxy (`captures/rd16d_cc0_photo_motion/`) evaluated two night photographs with constant, luminance-derived, and vertical depth controls, without model inference. At ±2% width, luma forward splatting left 16.46%/16.41% holes in the neon city and 6.40%/6.41% in the streetlight image. All 63 ROI cards were viewed; 62 before answer-key access and P0026 after, so the preregistered fully blind review was not achieved. The reviewed cards showed wavy tearing across road/building detail and distortion around lamp, pole, wires, and scaffold. Constant/vertical controls mainly act as rigid translations with about 1.04% border holes. The capture has a per-card SHA-256 review record. This rejects the simplistic controls only for these two images; there is no ground truth, independent human review, or product-renderer parity evidence.

Run from the repository root:

```powershell
python experiments/ParallaxLab/parallax_lab.py --run-id rd0_signed_baseline
```

The run directory is created once under `experiments/ParallaxLab/captures/`; use a new run id for a later revision. Only Python, NumPy, and Pillow are required. Do not treat this forward-splat proxy as Artifact's production mesh renderer or as evidence of GPU parity.

## Deferred

Real-photo generalization, model inference, accepted fill algorithms, perspective/rotation, temporal sequences, HDR/OCIO, production mesh topology, UI, save/reload, Render Queue, backend parity, and product performance remain untested.

The current product path also constrains what an offline depth PNG can prove: `DepthMap::load` converts the image to 8-bit grayscale, and `DepthMeshGenerator` samples it onto a regular grid (default 64×64 vertices; serialized values clamp to 512×512). Thin structures and sharp depth edges may therefore be lost at mesh sampling even when preserved in the input map. Any future parity study must record map resolution separately from mesh grid density.

P6a (`captures/rd17_mesh_sample_retention/`) applied the exact integer map lookup to 1,600 synthetic line-feature conditions. For 1536×1024 maps on the default 64×64 grid, a 1 px line hit any vertex in 47% of tested angle/phase combinations on average (worst orientation: 12%); 16 px lines averaged 93% (worst: 62%). At 512×512, 4 px and wider lines hit vertices in all tested phases; this does not make 512 a recommended setting. The diagnostic records vertex sample support only, not interpolated or rendered image quality.

P6c (`captures/rd19e_mesh_interpolation_retention/`) evaluates the source-formula piecewise-linear depth interpolation across the generated TL→BR triangle diagonal for 1,600 synthetic conditions. On 1536×1024 maps, mean line contrast retention / midpoint IoU across five angles and eight phases was 0.053/0.015, 0.168/0.087, and 0.531/0.433 for 1/4/16 px lines at 64 grid; at 512 grid it was 0.370/0.279, 0.791/0.753, and 0.947/0.928. Worst tested angle/phase remains 0 for all widths at 64 and for 1 px at 512. The 32-row block implementation has byte-identical CSVs and matching overlay hashes with the earlier inspected capture. This is a local-plane CPU proxy only: no camera projection, GPU rasterization, texture mapping, or product parity, and it does not select a mesh density.

An exact 1,600-row join of P6a's sample audit and P6c shows that any-vertex-hit rate is only a weak feature-retention summary: at 1536×1024 and 64 grid, 1 px lines hit a vertex in 47.5% of angle/phase cases but have 0.053 mean interpolated contrast retention and 0.015 midpoint IoU. At 512 grid those values are 80.0%, 0.370, and 0.279. This post-hoc synthetic comparison is descriptive and does not set a quality threshold.

P5b has been preregistered to add the fixed Depth Anything V2 Small model to the same two documented CC0 photos and compare its no-GT motion proxy against the P5a controls. It awaits explicit weight acquisition and installation of the optional `onnxruntime` runtime. No model inference, acceptance gate, or product selection is claimed.

After explicit authorization, install the pinned optional runtime with `python -m pip install -r experiments/GlowLab/requirements-depth.txt`, then run `flash_depth_estimate.py` once per source (use `--download-model` on the first run only). Pass both near-bright maps and their metadata sidecars to `preview_model_photo_motion.py`; it validates the registered image/model contract, preserves the raw and normalized model inputs, then records 56 full-frame conditions and 84 randomized ROI cards under a new capture directory. It refuses to overwrite the run directory and does not claim depth ground truth or product-renderer parity.

Example command sequence (the model download and package installation are intentionally explicit):

```powershell
python -m pip install -r experiments/GlowLab/requirements-depth.txt
python experiments/GlowLab/flash_depth_estimate.py `
  --input experiments/GlowLab/assets/cc0-neon-streets-1536.jpg `
  --output experiments/ParallaxLab/captures/rd18_model_inputs/neon `
  --download-model
python experiments/GlowLab/flash_depth_estimate.py `
  --input experiments/GlowLab/assets/cc0-street-light-night.jpg `
  --output experiments/ParallaxLab/captures/rd18_model_inputs/streetlight
python experiments/ParallaxLab/preview_model_photo_motion.py `
  --model-output "cc0-neon-streets-1536.jpg=experiments/ParallaxLab/captures/rd18_model_inputs/neon/depth-near-bright.png=experiments/ParallaxLab/captures/rd18_model_inputs/neon/depth-estimation-metrics.json" `
  --model-output "cc0-street-light-night.jpg=experiments/ParallaxLab/captures/rd18_model_inputs/streetlight/depth-near-bright.png=experiments/ParallaxLab/captures/rd18_model_inputs/streetlight/depth-estimation-metrics.json"
```
