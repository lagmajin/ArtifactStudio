# Single-image 2.5D Parallax R&D Evaluation Plan

**最終更新:** 2026-11-19
**ステータス:** P1-P3 screening complete; P4 source-only and oracle-metadata diagnostics executed. P4.7 CC0-source representation audit, P5a fixed-control CC0 photo motion proxy, P6a regular-grid sample-retention source audit, P6b mesh-to-renderer source-path audit, and P6c piecewise-linear mesh-local depth-retention proxy complete. P5b model-depth CC0 photo motion proxy is registered but awaits explicit weight acquisition and runtime dependency. No source-only candidate accepted. Ground-truth model-quality evaluation, independent human review, and product raster parity remain pending.

### P4.7 source-only surface-representation audit (registered before execution, 2026-11-17)

Purpose: measure what a single scalar depth image and union alpha retain about surface boundaries before screening another source-only estimator. This is a synthetic representation diagnostic, not a candidate, renderer, or natural-image result.

- Reuse the fixed 384x256 `stacked_shapes` layers, source composite, alpha, depths, and 8-bit quantization from `parallax_lab.py`. Form observations solely from the source RGB, the baseline's saved 8-bit foreground alpha (`depth[alpha > 0.5]` convention), and saved 8-bit scalar depth map—the exact files exposed to P4 source-only candidates. Do not supply layer IDs, individual mattes, per-surface depths, hidden RGB, or target renders to the ambiguity analysis.
- Compare the registered source representation against the evaluator's exact per-surface layer identities, mattes, and depth ordering only after freezing computed observability metrics. First report pixel fractions where the scalar depth image equals any exact layer depth vs. pixels where its edge/antialias convention merges or drops layer evidence. Measure boundaries where adjacent source pixels have the same stored depth but different exact surface identity, and boundaries whose identity is absent from a source-visible opaque sample.
- First attempt an evaluator-only counterfactual by swapping rear per-surface depth labels while holding each surface's RGB/alpha/geometry fixed. The allowed-input files (source RGB, saved 8-bit foreground alpha, saved scalar depth) must all remain byte-identical; if this assertion fails, mark the counterfactual nonviable and do not score ownership. No target render or per-surface label is allowed into candidate inputs.
- Regardless of counterfactual viability, report the source representation's depth-code confusion against exact source-visible surface identity, alpha-edge depth code mixing, and same-depth adjacent identity boundaries. Keep per-surface support and direction-specific target ownership disagreement only when the byte-identity condition passes.
- This can quantify representation loss for the constructed synthetic fixture, not average ambiguity in photographs or impossibility under learned priors/additional views. A failed counterfactual is a recorded fixture limitation, not evidence of non-identifiability.


### Existing product input-contract audit (2026-11-17)

- `ArtifactCore/include/AI/ImageSegmenter.ixx` defines `IImageSegmenter::segment(source, DepthMap& foregroundMask)`: one normalized foreground mask is the common output. `OnnxImageSegmenter` can select one `foregroundChannel` from the model tensor, but still writes only that single mask; `RotoBrushImageSegmenter` also returns one alpha mask. Selecting different ONNX channels across calls does not preserve a jointly labeled surface set or occlusion order.
- `Artifact/include/Layer/ArtifactImageLayer.ixx` and `Artifact/src/Layer/ArtifactImageLayer.cpp` expose one `DepthMap` and one persisted `image.depthMapPath` for an image layer. The inspected API does not encode per-surface matte/depth layers or hidden RGB.
- The existing `experiments/MatteLab` fixtures and candidate outputs represent one foreground alpha matte per image. `experiments/DepthMapLab` evaluates a scalar depth field, including an occlusion stress scene, but its documented output is still one depth map; it does not provide per-surface IDs or a layer stack.
- Therefore existing segmentation and image-layer depth contracts can support a union matte plus one depth field, but not the exact per-surface metadata used by the P4.1 upper-bound diagnostic. This is a source/API audit only; it does not establish whether separate experimental tools or undocumented data paths exist. Product integration is out of scope.

### P4.2 hidden-surface color observability diagnostic (registered before execution, 2026-11-17)

Purpose: measure color/texture completion difficulty independently from surface geometry, using exact synthetic layer alpha/depth as explicitly unattainable oracle metadata. No renderer or product candidate is evaluated. Input/evaluator separation is mandatory: candidate estimators may see the source composite and a binary mask of source-visible pixels belonging to the queried surface, but may not read the fixture's per-layer RGB, background RGB, oracle target frames, or hidden-region values. The evaluator alone may compare predictions to withheld layer RGB.

- Reuse the fixed four fixtures and all 36 signed scene/disparity pairs. For each layer, classify source pixels as visible-known only where that layer is source-visible and alpha is at least 254/255; score only target-visible locations that were not visible-known in the source. Keep partial-alpha samples out of training/estimation so the test isolates hidden-color extrapolation rather than alpha unmixing.
- A source RGB sample is considered pure only when every nearer layer has exactly zero alpha at that coordinate. Any nearer nonzero alpha contaminates the composite RGB, even if its own coverage is below the 0.5 visibility threshold.
- Register four deterministic predictors: (1) per-channel median of visible-known RGB; (2) nearest visible-known RGB extension by Euclidean distance; (3) robust affine RGB plane fit over visible-known coordinates, with fixed Huber IRLS (3 iterations, delta 8 code values) and no spatial terms; (4) for the far background only, the same affine plane fit. Predictors are fit separately per layer and may use coordinates plus visible RGB only. No hyperparameter tuning after result inspection.
- Report hidden-pixel coverage, RGB MAE/p95, per-channel signed bias, and error by distance to the nearest known pixel (0–2, >2–8, >8 px); preserve scene/layer/disparity worst cases and separate partially mixed from fully occluded/out-of-frame categories. Include constant-color and spatially varying fixture surfaces as separate strata.
- Save prediction crops and randomized 1:1 comparison cards against withheld exact color for all nonempty hidden regions; freeze metrics before opening the card key. Visual review describes texture plausibility only; exact-color MAE is a synthetic bound and cannot establish natural-photo quality.
- This diagnostic cannot establish source-only surface discovery, because exact layer alpha/depth and source-visible layer identity are oracle metadata. If predictors fail on patterned surfaces, next work should quantify dependence on priors or additional views; do not respond by tuning on hidden test pixels.

### P4.2 result and review (2026-11-17)

- Authoritative capture: `captures/rd10d_hidden_surface_color/`; 126 method/scene/layer/disparity rows, 3 predictors, metrics and prediction/withheld target ROI hashes. Script/environment hashes are in `diagnostic_metrics.json`. Earlier `rd10`, `rd10b`, and `rd10c` attempts are superseded due unsigned error arithmetic, source-visible purity/classification or review-layout defects; do not use their metrics.
- On the eligible constant-color opaque layers, median and affine-Huber have 0.00 mean RGB MAE; nearest has 0.01 (8-bit code values). All 126 comparisons were visually reviewed in randomized order before opening the answer key. The review confirms that uniform foreground colors are trivial to extend in these fixtures; it says nothing about texture. `soft_glass` has no fully opaque pixels and therefore contributes no rows under this pure-sample contract.
- This result is deliberately narrow and is not evidence for natural images or translucent color recovery. P4.3 adds spatially varying surfaces to address the missing texture stress case.

### P4.3 patterned hidden-surface color diagnostic (registered before execution, 2026-11-17)

P4.2's existing fixtures use constant RGB for every fully opaque foreground layer; the translucent glass has no fully opaque samples and is intentionally excluded by the pure-observation rule. Therefore P4.2 cannot establish hidden texture recovery. P4.3 adds a separately generated, deterministic patterned version of `stacked_shapes` without changing or rescoring P4.2.

- Reuse exact shape mattes and depths from the fixed `stacked_shapes` geometry. Replace each surface RGB with a separately seeded, spatially varying texture formed from its distinct base color, two fixed sinusoidal frequencies (periods 37 and 9 px with layer-specific orientation/phase), and bounded seeded RGB grain (standard deviation 4 code values). Quantize to 8-bit before compositing. Seed is `20261117`; no external imagery/models are used.
- Candidate predictors receive only the quantized composite, source-visible pure-known mask for the exact queried surface (exclude any coordinate where any nearer surface alpha is nonzero), query coordinates, and fixed oracle surface matte/depth metadata. Per-layer RGB and hidden texture are evaluator-only. This is deliberately an oracle-metadata diagnostic, not a source-only estimator or product candidate.
- Compare fixed predictors: per-channel median, Euclidean nearest-known, affine RGB plane with the P4.2 fixed 3-iteration Huber IRLS/delta 8, OpenCV Telea inpaint radius 16, and Navier–Stokes inpaint radius 16. Inpainting input masks every non-known source pixel; only known pure samples may seed prediction. Do not tune parameters after inspection.
- Evaluate all 8 nonzero signed disparities and each surface's target-visible pixels that lack a pure visible source sample. Record MAE/p95/signed bias, distance bands (0–2, >2–8, >8 px), per-surface/disparity worst cases, known/query coverage, and timing. Identity is not applicable to hidden-pixel prediction.
- Generate randomized 1:1 spatial ROI cards for every nonempty surface/disparity/method. Freeze numeric metrics before opening the key. If cards show only color-average agreement without frequency/structure agreement, record as texture failure even when MAE is low. Findings are limited to this procedural synthetic texture family.

### P4.3 result and blind review (2026-11-17)

- Authoritative capture: `captures/rd11d_textured_hidden_surface/`; 120 comparisons (3 layers × 8 nonzero shifts × 5 methods), 8-bit RGB MAE/p95/bias and distance bands, plus script/environment and output hashes. OpenCV 4.13.0. Earlier `rd11`, `rd11b`, and `rd11c` runs are invalidated by target visibility classification, target-to-source coordinate mapping, and unsigned error arithmetic; use only `rd11d`.
- Across the 120 rows, mean hidden-pixel RGB MAE is: nearest 0.75, Telea r16 0.67, NS r16 14.61, median 124.17, affine-Huber 124.71 code values. Per-layer means show nearest/Telea/NS near 0–1 for the frontmost shape and 13.5–28.6 for the two rear shapes; median/affine remain 111–132. No queried pixel is more than 8 px from a pure known sample in this fixture; therefore these are short edge-extrapolation results, not broad texture reconstruction evidence.
- All 120 randomized 1:1 cards were inspected before opening the answer key. Median/affine visibly replace patterned surfaces with incorrect flat color. Nearest and Telea retain local pattern in the narrow exposed strips; NS is less consistent on rear surfaces. No natural-texture, translucent, large-hidden-region, or source-only segmentation conclusion follows from this procedural, exact-metadata diagnostic.
- Earlier attempts are retained as audit artifacts and excluded. The corrected error calculation casts to signed float before subtraction; target visibility uses back-to-front layer identity, and queries map from target x to source-surface x by subtracting that layer's disparity.

### P4.4 wide-occlusion texture stress (registered before execution, 2026-11-17)

P4.3's depth spacing produced no hidden query farther than 8 px from observed pure samples. P4.4 tests whether the short-range result survives a wider but still in-frame lateral stress case.

- Reuse the P4.3 procedural RGB texture and exact stacked-shape mattes. Change only relative depths to fixed values `(0.05, 0.50, 1.00)` for the three back-to-front layers, and render/query signed disparities `±8, ±16, ±32` px. This yields up to 30.4 px pairwise relative displacement. The 32 px setting is stress-only and is not a product motion requirement.
- Keep the exact same five predictors, 8-bit quantization, source-visible-pure rule, target-visible-layer rule, target-to-source coordinate mapping, and evaluation statistics as P4.3. All per-surface geometry/identity remains oracle metadata; no hidden RGB enters predictors.
- Blind-review every nonempty target-visible hidden ROI at 1:1 after freezing metrics. Report distance bands and the fraction of hidden query pixels >8 px from any pure-known sample. Do not retune methods or texture after P4.3/P4.4 results.
- This diagnostic isolates wider hidden-color extrapolation only; it does not estimate layers from a single image and does not establish natural-image quality.

### P4.4 result and review (2026-11-17)

- Authoritative capture: `captures/rd12_wide_hidden_surface/`, 90 comparisons (3 layers × 6 shifts × 5 methods); the 90 randomized 1:1 cards were inspected before answer-key access. Relative layer shifts reach 30.4 px at ±32.
- Mean RGB MAE over all rows: median 16.42, affine-Huber 16.42, nearest 0.24, Telea r16 0.25, NS r16 0.22. Median/affine lose the pattern. Nearest/Telea/NS remain close on most comparisons, but error rises with positive displacement: at +32 the mean is 0.89/0.91/0.83 and worst row is 1.68/1.76/1.57 respectively; negative directions remain near zero in these shapes. This direction asymmetry follows the fixture's overlap arrangement and is not a general camera-direction claim.
- Only 789 of 234,567 queried pixels (0.34%) are more than 8 px from a pure-known sample, all in rear shapes at +32. Thus even this wide stress mostly measures narrow-boundary continuation. It does not validate broad hidden-surface completion. Visual cards show patterned seams remain locally similar for the three local methods; color-only methods visibly flatten the texture. No source-only or natural-photo conclusion follows.

### P4.5 extreme-disparity visibility diagnostic (registered before execution, 2026-11-17)

P4.4 still left only 0.34% of hidden queries beyond 8 px from an observed sample. Extend the same textured fixture and depth spacing `(0.05, 0.50, 1.00)` to only `±64 px` as an extreme stress, retaining the fixed P4.4 `±32 px` control in a separate capture if needed.

- Use the same five methods, seeds, pure-observation and target-layer visibility rules, source-coordinate mapping, error statistics, and 1:1 blind review. No texture/parameter adjustment.
- Classify target-visible queried pixels whose mapped source coordinate is outside the original image separately; exclude them from in-frame hidden-color MAE because no source sample can exist, but report their count/fraction. Score only in-frame mapped coordinates in the extrapolation metrics.
- Report fraction and MAE for samples >8 px from any pure-known pixel and retain worst layer/direction. If the fixture still fails to produce a substantial >8 px stratum, stop expanding this synthetic sweep and move to controlled visible-island geometry rather than claiming broad completion evidence.

### P4.5 result and blind review (2026-11-17)

- Capture `captures/rd13_extreme_hidden_surface/` contains 30 comparisons (3 layers × 2 directions × 5 methods); all 30 randomized 1:1 cards were inspected before key access. All mapped queries were in-frame, so no source-coordinate-outside samples were excluded.
- 2,927 of 73,794 hidden queries (3.96%) were >8 px from a pure-known sample. Across all pixels, median/affine MAE is 16.45; nearest 1.15; Telea r16 1.00; NS r16 1.01. At +64, nearest/Telea/NS rise to 2.30/1.99/2.03; within the >8 px band specifically they are 24.97–27.36. At -64 they remain near zero due fixture-specific overlap direction. The substantial error confined to the far band confirms local extrapolation limits, while the band remains too small to generalize broad hidden completion.
- The registered stopping rule is met: even ±64 leaves >96% of queries within 8 px. Stop increasing disparity in this geometry and proceed only with a controlled visible-island/thin-support fixture if further synthetic work is useful. This does not establish natural-image behavior or source-only surface estimation.

### P4.6 controlled wide-occlusion support diagnostic (registered before execution, 2026-11-17)

P4.5's original overlap shapes keep nearly all hidden samples near an observed edge. This new fixture deliberately creates a wide unobserved band without changing the texture or predictors.

- Scene: a full-frame patterned rear surface at depth 0.05 and a solid opaque rounded-rectangle shutter at depth 1.0 covering x=72..311 and y=32..223. The shutter RGB is a fixed flat neutral color. Use the same deterministic period-37/period-9/grain procedural rear texture and seed `20261117`; 8-bit quantize before compositing.
- Render signed disparities `±8, ±16, ±32, ±64`. Candidate predictors receive exact surface identity/matte/depth and only the composite's pure-known rear RGB samples. Score rear-surface target-visible points mapped back to source coordinates where the rear was hidden by the shutter; exclude source-out-of-frame samples and report separately.
- Compare the same five fixed predictors and metrics. Keep pure-known masks, target top-layer visibility, source-coordinate mapping, and signed float error arithmetic identical to corrected P4.3-P4.5. No tuning.
- Report hidden query fractions in distance bands 0–2, >2–8, >8 px, plus >8-px band MAE/p95. Create randomized 1:1 spatial cards for both directions, all offsets and methods; freeze metrics and inspect before opening key.
- This tests a known, broad support gap on a procedural texture under oracle geometry. It is not image model estimation, inpainting acceptance, or a claim about what natural imagery contains.

### P4.6 result and blind review (2026-11-17)

- Capture `captures/rd14_shutter_occlusion/` contains 40 randomized comparisons (8 offsets × 5 methods); every card was inspected before opening the key. The target-visible hidden rear query totals 44,556 pixels and has no source-coordinate-outside samples. 27,921 pixels (62.7%) are >8 px from a pure-known rear sample, meeting the intended broad-gap stress.
- Overall RGB MAE is median 16.50, affine-Huber 16.50, nearest 18.40, Telea r16 17.02, NS r16 16.10. No method reliably beats the constant median baseline. At ±64, nearest is 21.27/21.26, Telea 17.31/17.59, NS 17.69/17.94. The >8 px band MAE is generally ~16–28 code values, with the local methods' worst cases at the larger shifts. All are far from the sub-1 MAE in the prior narrow-support diagnostic.
- Blind inspection shows median/affine remove all spatial texture, while nearest and inpaint methods introduce phase shifts, bands, or smoothed streaks over the broad hidden strip. These results support the conclusion that local methods work only when hidden samples remain close to observed texture. They do not estimate surface identity from RGB and do not establish natural-texture perceptual acceptability.
- The diagnostic is complete for this synthetic support-gap question. Next evidence needed for product claims remains separately scoped: source-only layer estimation, rights-cleared natural-image evaluation, alpha/translucency handling, and product renderer parity. No method is selected.

### P4.7 source-only surface-representation audit result (2026-11-17)

- `captures/rd15i_surface_representation/identifiability.json` records the source-only file hashes and evaluator-only measurements. The source RGB exactly matches the fixed fixture. Candidate-visible RGB/alpha/depth are copied to `candidate_inputs/`; surface support and diagnostic masks remain under `evaluator_only/`.
- The 908 adjacent source-visible identity transitions are split by local top-surface coverage: 898 have at least one endpoint below 0.5 coverage, and all 898 share the same stored depth code; 10 have both endpoints at or above 0.5, and none share the same code. Thus the equal-code count is an antialias/visibility-threshold effect in this fixture, not evidence that clear opaque boundaries lose depth ordering. On mixed-alpha pixels, 34.88% of saved depth codes equal any exact surface depth code; this descriptive value is not an estimator score or quality gate.
- Opaque source-visible support is 11,288 / 12,965 / 14,934 px for shape_0 / shape_1 / shape_2; fully hidden opaque support is 4,936 / 5,104 / 0 px. These are evaluator labels and do not enter the source-only input pack.
- The registered rear-depth-swap counterfactual did not satisfy input identity: RGB and alpha remained equal, but the scalar depth map changed. It is therefore marked nonviable and has zero scored target-ownership rows; the earlier exploratory ownership percentages are invalid and must not be cited.
- This single synthetic audit demonstrates a representation gap at identity boundaries; it does not establish source-only non-identifiability in general, natural-image prevalence, or which estimator/product architecture should be adopted. No candidate was selected.


## Purpose and boundary

Evaluate how much a still image can be moved in depth before parallax rendering exposes disoccluded pixels, depth-edge leakage, or matte halos. The first study uses deterministic synthetic scenes with exact color, depth, and foreground alpha. It evaluates rendering and failure observability only; it does not select monocular-depth or matting models and does not authorize product integration.

The target is one 384x256, 8-bit sRGB still image with straight alpha, a normalized relative-depth map (0=far, 1=near), and an explicitly known foreground matte. The initial camera path is horizontal orthographic translation. Perspective, lens distortion, motion blur, temporal effects, HDR/OCIO, video, model inference, production GPU, and interactive UI are out of scope for this round and remain unverified.

## Evidence and provenance

All initial fixtures are generated procedurally by `parallax_lab.py` using only NumPy and Pillow. Seed is fixed at `20261117`; geometry, colors, depth planes, alpha rules, and camera offsets are code-defined. Source/composite colors, source depth, layer alpha/color, background, and oracle frames are quantized to the registered 8-bit representation before rendering/measurement, matching the saved PNG evidence. Every run records the script SHA-256, environment versions, fixture hashes, settings, measurements, and PNG evidence under `captures/<run-id>/`. No external image or model weight is required.

## Scenes

| ID | Geometry | Stress condition | Ground truth |
|---|---|---|---|
| `flat_disc` | Opaque disk at one near depth over a smooth far plane | Large, clean silhouette | Exact target from independently translated foreground and background planes |
| `thin_branches` | Thin crossing foreground strokes with antialiased alpha | 1-3 px structures and disconnected strands | Exact alpha compositing after per-layer translation |
| `soft_glass` | Soft edge and translucent foreground patch | Partial alpha, halo and hidden-background exposure | Straight-alpha source layers and exact compositing equation |
| `stacked_shapes` | Three opaque shapes at distinct depth bands | Overlap ordering and multiple disocclusion bands | Per-layer depth sort and exact translated layer composite |

The fixture renderer exports source composite, foreground alpha, normalized depth, source background/foreground layers, target ground truth, and ROI masks. Synthetic truth validates geometric contracts only; it cannot prove natural-image plausibility or production quality.

## Comparisons

Every scene is rendered at signed horizontal shifts of `0`, `±2`, `±4`, `±8`, and `±16` pixels at the far-to-near disparity span. `0` is the identity baseline. The first renderer is a deterministic forward splat of the already-composited RGB-D source with a nearest-depth z-buffer and no hole fill. The oracle is an independent layer renderer using hidden background pixels unavailable to the single-image renderer.

Candidate inpainting/fill methods must be added only after the no-fill baseline is captured and inspected. All candidates use identical fixtures, camera offsets, color space, alpha association, and target oracle. Thresholds must be chosen from baseline behavior and engineering requirements before candidate comparison; current protocol intentionally contains no invented pass/fail threshold.

## Measurements

- **Coverage / holes:** oracle-visible pixel count, uncovered output pixel count, hole fraction over oracle-visible pixels, largest 4-connected hole component, and hole area by foreground-boundary distance band.
- **Disocclusion:** exact newly exposed-background mask from layer ground truth, recall/precision of detected holes, and overlap between holes and true disocclusion.
- **Image error:** RGB MAE, p95 and maximum absolute error over all pixels and covered pixels; report separately for foreground, background, 3 px silhouette boundary, disocclusion ROI, and covered disocclusion boundary.
- **Boundary integrity:** foreground-mask IoU/precision/recall, edge match within 1 px, false-foreground/background area, RGB error in foreground and disocclusion 3 px bands, thin-structure recall within 1 px, and foreground component counts. Component count and pixel recall do not prove branch topology; continuity is also reviewed visually. Alpha error is not applicable to this fully opaque composite proxy.
- **Depth sensitivity:** hole fraction and boundary error against disparity span, separately by scene and signed direction. Aggregate values never replace worst-scene/worst-offset results.
- **Runtime and memory:** per-scene oracle+splat sweep wall time over 5 warm runs (median/p95), excluding PNG I/O. Peak process memory is unmeasured because this Windows runtime has no standard portable peak-RSS API. These describe the Python proxy only, never product budgets.

## Human review and gates

At baseline freeze, save full frames and 1:1 crops for each scene/offset, plus a contact sheet. Review in a randomized, unlabeled order at 100% display scale. A reviewer records whether holes, tearing, halos, depth inversions, or implausible invented texture are visible and their severity/ROI. Numeric thresholds and any human acceptability gate are fixed only after reviewing the baseline and before adding a candidate fill algorithm. No PSNR or image-difference score alone constitutes visual acceptance.

### Preliminary positive-direction review (2026-11-17)

- The first positive-only overview was superseded after correcting the sweep. `captures/rd0_signed_baseline/signed_overview_contact_sheet.png` is an overview of oracle, no-fill output, and holes at signed shifts. It is downscaled for navigation; it is not a substitute for the 1:1 crop review.
- The disk has a clean crescent-shaped disocclusion; no-fill leaves it visibly uncovered. Thin branches show dark edge gaps and thin-structure displacement. The translucent panel shows a dark exposed crescent where hidden background is unavailable. Stacked shapes show black seams at multiple depth boundaries; the single visible RGB-D source cannot reconstruct the hidden layer contents.
- These are observed baseline defects, not candidate failures. No numeric or visual acceptance threshold is set yet. At this preliminary stage, signed-direction and 1:1 ROI review remained pending; see the completed review section below.
- Code/protocol mismatch found during review: the original script iterated only positive shifts even though the preregistered plan required signed directions. The script was corrected before any candidate comparison. The obsolete positive-only run directories remain as audit artifacts, but are excluded from protocol evidence and all gate decisions. No quality gate was set from the preliminary sweep.

### Signed baseline review (2026-11-17)

- `captures/rd0_signed_baseline/signed_overview_contact_sheet.png` compares oracle, no-fill output, and hole mask for every scene at -16, -8, +8, and +16 px. It confirms direction-sensitive failure structure, especially for overlaps. This remains a downscaled overview; 1:1 ROI review is still required.
- Repeated run `rd0_signed_repeat_20261117` matched all 208 generated PNG SHA-256 hashes and every non-timing metrics field. `run_id` and `elapsed_seconds` are excluded. Script SHA-256: `9904f5ee729945484405cad3158a8beeda954c98cedd2327166dbba0e73bcfd9`.
- At ±8/±16 px, hole fractions range 1.44–3.01% across the four fixtures. For `stacked_shapes`, hole-detection recall over oracle disocclusion is direction-sensitive: 0.842 vs 0.591 at ±8 px, and 0.862 vs 0.588 at ±16 px. This means a single aggregate hole ratio hides substantial overlap-ordering errors. These numbers describe this synthetic proxy only and are not pass/fail thresholds.
- The ± overview shows clean crescent holes on `flat_disc`, edge gaps and strand misregistration on `thin_branches`, exposed backdrop crescents on `soft_glass`, and direction-dependent uncovered seams on `stacked_shapes`. The mapped 1:1 review findings are recorded below.

### Expanded metric capture (2026-11-17)

- The metric contract was brought into line with this plan before candidate comparison: hole precision/recall/IoU, disocclusion error, foreground/background/silhouette/disocclusion-boundary RGB distributions, foreground-mask and edge alignment, boundary-distance hole bands, thin-structure recall, and connected-component counts are recorded. Foreground alpha output is explicitly N/A because this proxy composites every frame over an opaque background.
- The authoritative quantized capture is `captures/rd4_8bit_contract_baseline/`; `rd4_8bit_contract_repeat_20261117/` matches across all 352 generated PNG SHA-256 hashes and all non-timing fields. Source RGB, source depth, layer RGB/alpha, background, and oracle output are quantized to the registered 8-bit representation before measurement. Script SHA-256: `b5dd82e919bc46c6ce54d708a7b04b47242111d0eb20763a38542ec0d2cce80c`.
- The 36-card pack generated from the quantized capture is `reviews/rd4_8bit_contract_baseline_blind_review/`. All 36 cards were reviewed again; visual observations remain unchanged at displayed scale after 8-bit alignment.
- Five warm render sweeps (oracle plus forward splat for all shifts, PNG I/O excluded) measured median/p95 seconds: flat_disc 0.094/0.097, thin_branches 0.093/0.103, soft_glass 0.102/0.112, stacked_shapes 0.155/0.159. These are Python proxy measurements, not product budgets.
- Peak memory remains unmeasured. Foreground component counts and edge-match-within-1px can pass while antialiased thin-branch RGB edges still visibly split or darken; this confirms why both regional RGB error and visual review remain required. Nonzero no-fill shifts remain visibly defective: low at ±2, moderate at ±4/±8, and high at ±16. These descriptions are not acceptance thresholds.

### Randomized 1:1 ROI review (2026-11-17)

- `build_blind_review_pack.py` generated 36 one-to-one ROI cards (four scenes × nine disparities) in randomized order with neutral A/B sides and a hole mask. The answer key remained unopened during image inspection and was used afterward to map observations. The pack generated from the authoritative metric-rich capture is in `reviews/rd2_metric_contract_baseline_blind_review/`; complete frames remain in the capture.
- Zero-disparity identity cards match visually. At nonzero disparity, A/B comparisons show the same defect classes on every scene; severity grows with displacement. This is descriptive review evidence, not a pass/fail gate.

| Scene | 1:1 ROI observation across signed shifts | Descriptive severity |
|---|---|---|
| `flat_disc` | A continuous crescent-shaped uncovered strip follows the silhouette; it swaps sides with shift direction and widens at 8/16 px. | Low at 2 px; moderate at 4/8 px; high at 16 px. |
| `thin_branches` | Dark gaps and doubled/misaligned 1–3 px strands appear around crossings and along branches. At 8/16 px some strands separate visibly from the oracle. | Moderate at 2/4 px; high at 8/16 px. |
| `soft_glass` | A dark crescent and small endpoint gaps appear on the exposed panel edge; antialiased/translucent boundary makes the missing region especially visible against the smooth backdrop. | Low at 2 px; moderate at 4/8 px; high at 16 px. |
| `stacked_shapes` | Multiple simultaneous dark seams track the exposed edges of separate depth layers. The affected edges and number of components change with direction, matching the measured overlap asymmetry. | Low at 2 px; moderate at 4/8 px; high at 16 px. |

- No halo from a fill algorithm, depth inversion, or invented texture can be assessed because this is a no-fill baseline. The visible dark color is the diagnostic preview color substituted for uncovered pixels; it is a visualization of missing coverage, not a proposed product output.
- No acceptance gate has been fixed. The next phase should preregister gates for uncovered/disocclusion area, boundary defect size, thin-structure retention, and synthesized-area fraction before implementing any fill candidate.

### Candidate screening gates (fixed 2026-11-17 before P3)

These gates apply only to this synthetic proxy's algorithm screening. They are not product acceptance criteria. They follow from the observed no-fill defects and the opaque-frame contract; no external visual-quality thresholds are borrowed.

1. **Identity control:** at 0 px every candidate output must be byte-identical to the no-fill output.
2. **Coverage:** at every nonzero shift, output uncovered pixels must be zero. The proxy has an opaque background at every target pixel.
3. **Conservative fill:** every pixel already covered by the no-fill RGB-D projection must remain unchanged. Only the baseline hole mask may be edited; the maximum absolute channel delta outside that mask is 0 code values.
4. **Measured improvement:** for each scene and each nonzero signed shift, the all-visible RGB MAE and disocclusion-ROI RGB MAE must both be strictly lower than the no-fill diagnostic-color baseline. A pass on the full-frame average cannot offset a regression in a scene or direction.
5. **No new edge damage:** target foreground IoU, foreground false-positive/false-negative pixels, and edge-match metrics must not worsen, because fill is not authorized to alter geometry. Boundary-band RGB error is reported separately; it must not increase in regions outside the filled-hole mask.
6. **Visual screen:** review all 36 scene/offset comparisons in randomized, unlabeled order. For the core small-motion range (|shift| ≤ 4 px), no visible hole, dark seam, or new halo may remain at 100%. At stress shifts (8/16 px), no new high-severity artifact may be introduced; residual defects are recorded rather than hidden by aggregates. The descriptive severity vocabulary above is used, not a numeric image threshold.
7. **Uncertainty accounting:** report the synthesized pixel count and fraction for each scene/offset. A filled pixel is an estimate, never recovered ground truth; report its oracle error and keep the synthetic result separate from real-photo claims.

Gates 1–5 are evaluated per scene and shift; gate 6 is a separate visual review. Gate 7 is mandatory reporting, not a pass/fail cutoff. Candidate order, parameters, and code hashes are recorded before running comparisons. A candidate failing any hard gate is rejected for this proxy round; thresholds are not loosened after seeing candidate output.

### P3 first candidate set (fixed before its execution)

- OpenCV `cv2.inpaint` Telea fast-marching and Navier–Stokes methods, each at radius 3 px and 8 px. OpenCV version is recorded in the run manifest.
- The 3 px radius is a local boundary-repair scale; 8 px covers half of the maximum 16 px disparity stress displacement. These are two fixed representative scales, not post-result tuning.
- Input is the quantized RGB-D no-fill preview plus the exact baseline hole mask. The implementation restores every covered pixel byte-for-byte after inpainting, so only the recorded hole mask can differ. No oracle layer, foreground label, target image, or hidden pixel is given to the candidate.
- Candidate outputs are measured against the same quantized oracle and per-scene/offset baseline. Report fill-region error, full-frame and disocclusion-region error, synthesized-area fraction, runtime, and hard-gate results. Visual comparison uses a new randomized pack after metrics are frozen.

### P3 first candidate pass (2026-11-17)

- Run `captures/rd5_cv_inpaint_candidates/` used OpenCV 4.13.0 and candidate script SHA-256 recorded in its manifest. All four methods passed hard numeric gates: exact identity, full output coverage, zero changed channels outside holes, and lower all-image and disocclusion MAE for all 32 nonzero scene/offset pairs.
- The blind six-way comparison (oracle, no-fill, four methods) is in `reviews/rd5_candidates_blind_review/`; all 36 randomized cards were reviewed before opening the method key. Each inpainting method leaves a visible new edge artifact in the core range: Telea and Navier–Stokes both spread foreground color into the filled background, producing tinted/doubled rims on `flat_disc`, `soft_glass`, and `stacked_shapes`; on `thin_branches`, they create faint duplicate or dotted strands. Larger radius broadens the halo. Therefore all four pass numeric gates but fail the visual gate and are rejected for this round.
- Telea radius 8 had the lowest mean filled-region RGB MAE (29.67 code values vs 31.52 for Telea radius 3, 31.13 for Navier–Stokes radius 3, and 30.08 for Navier–Stokes radius 8), but its halo prevents selection. Inpaint time over the 36 frames was 0.123 s, 0.241 s, 0.109 s, and 0.287 s respectively; these are proxy timings only.

### P3 candidate-set addendum (registered before execution)

- Add one nearest-valid-pixel edge-extension candidate using OpenCV `distanceTransformWithLabels` (`DIST_L2`, 5×5 mask, per-pixel labels). For each hole, copy the RGB value of its nearest covered projected pixel; do not blur or synthesize neighborhood texture. This directly tests whether the visible rim is caused by inpainting diffusion.
- The candidate inherits the unchanged P3 gates. It may run only on the same quantized baseline and hole masks; no oracle data is provided to the fill function. The per-pixel source labels and candidate outputs are saved for audit.

### P3 edge-extension result (2026-11-17)

- `captures/rd6_edge_inpaint_candidates/` adds `nearest_valid` to the four fixed inpainting methods. The 7-panel randomized blind pack is `reviews/rd6_candidates_blind_review/`; all 36 cards were reviewed at 1:1 before opening `answer_key.csv`.
- `nearest_valid` passes every hard numeric gate: exact 0 px identity, complete coverage, unchanged covered pixels, and lower full-frame and disocclusion MAE in all 32 nonzero scene/offset pairs. Filled-region MAE averaged 32.36 8-bit code values; synthesized 42,162 pixels across the 32 pairs (maximum per-frame fraction 3.01%); summed candidate execution time was 0.159 s for the 36-frame sweep. These are synthetic Python/OpenCV proxy measurements.
- It fails the visual gate. On thin branches, nearest-color copying leaves dotted/doubled strands; on soft glass and stacked shapes, abrupt pixel-color propagation creates visible edge streaks/steps; on flat silhouettes it hides the hole but can leave a hard contour. The four diffusion candidates also fail due to tinted/doubled halos and strand ghosts (see the preceding P3 result). No fill candidate is accepted.
- P3 candidate screening is complete. Next, P4 will test whether separating foreground and background surfaces at depth/alpha discontinuities reduces the defects without inventing unsupported hidden texture. This remains offline synthetic R&D; no product integration is implied.

### P4 surface-separation candidate set (registered before execution, 2026-11-17)

P4 tests whether separating the known source matte from its visible background before parallax movement improves disocclusion quality. This uses the fixture's source composite, source alpha, and quantized source depth as inputs because this phase isolates rendering/surface separation from upstream estimation. It must not read `background.png`, any `layer_*.png`, oracle target frames, oracle visibility/disocclusion masks, or other hidden target content during candidate generation. Those files are evaluator-only. No external photos or models are introduced.

1. Reconstruct a background plate from only source pixels outside the source foreground matte, using one of these fixed methods: nearest valid pixel (`distanceTransformWithLabels`, DIST_L2, 5x5 labels); OpenCV Telea inpaint with radius 16 px or 32 px; OpenCV Navier–Stokes inpaint with radius 16 px or 32 px. Pixels outside the matte must be restored byte-for-byte after plate reconstruction. No post-run parameter tuning is allowed.
2. Estimate foreground RGB for partially transparent pixels by uncompositing the source composite against the reconstructed plate, `F=(C-(1-alpha)*B_est)/alpha`, with safe handling near zero alpha and clamp to 8-bit range. Fully opaque source pixels remain exactly the observed source RGB. Extend quantized foreground depth to antialiased matte support from the nearest source pixel with alpha >= 0.5; do not consult per-layer ground truth.
3. Keep the reconstructed far-background plate stationary, forward-splat the separated foreground RGB/alpha by the quantized per-pixel depth and signed shift, resolve collisions with nearest-depth wins, then composite foreground over the plate. At 0 px return the source image byte-for-byte as the identity control. The candidate may synthesize only hidden background pixels in its plate; report that estimate area separately.

P4 numeric gates are fixed before candidate execution: (a) exact identity at 0 px; (b) full output coverage and finite output values; (c) no use of evaluator-only/hidden-layer inputs by the candidate API; (d) all 32 nonzero scene/shift pairs must strictly improve both full-frame and oracle-disocclusion RGB MAE over no-fill; (e) target foreground IoU and edge-match precision/recall must be no worse than the no-fill baseline in any pair; (f) report synthesized plate area, per-region RGB errors, per-pair runtime, and method/code hashes. A candidate failing any hard gate is rejected. These are proxy screening gates only.

Blind visual gate is separate: inspect all 36 randomized 1:1 ROI comparisons before opening the answer key. At |shift| <= 4 px, no new visible foreground color fringe, silhouette halo, or changed visible texture is allowed; no-fill dark holes must be reduced without visible texture seams. At 8/16 px, no new high-severity edge/texture artifact may be introduced. If all candidates fail, record the failures and continue to another explicitly registered surface model; do not weaken gates.

Fixed candidate order is randomized per card among oracle, no-fill, and the five methods above. Script and OpenCV version are recorded. All crops use the baseline's exact ROI rectangle and are shown at 1:1. Numerical results must be frozen before the blind pack is reviewed.

### P4 first surface-separation result (2026-11-17)

- `captures/rd7_surface_separation/` contains 180 candidate frames (5 methods × 4 scenes × 9 shifts), decomposition plates, per-frame metrics, gate results, and provenance. OpenCV 4.13.0; candidate script SHA-256 `1debce84a598323a0a4f3ab28a70bd66436042be9cd7f2c17478b8c4e8fdc075`. The rendering function receives only source RGB, union foreground alpha, source depth, shift, and fixed method parameters. It does not receive hidden layer images or oracle targets. The surrounding measurement harness reads baseline/oracle metrics for scoring, but those values are not passed to or used by the candidate rendering function.
- All five methods pass identity, full finite coverage, and strict full-frame/disocclusion MAE improvement in all 32 nonzero pairs. Mean full-frame/disocclusion MAE over those pairs (no-fill baseline: 1.706 / 61.337) is: nearest plate 0.176 / 2.908; Telea r16 0.163 / 2.884; Telea r32 0.157 / 2.909; NS r16 0.152 / 2.708; NS r32 0.152 / 2.714. Mean reconstructed-plate area is 26.494% of the frame. Combined candidate render time was 158.684 s for 180 frames on this Python/OpenCV setup; this is not a product budget.
- Every method fails the preregistered geometry gate: in `stacked_shapes` at -4/-8/-16 px, the union matte/depth warp slightly degrades foreground IoU and/or 1 px edge precision versus the no-fill projection. The maximum listed edge-precision deltas are -0.0061 at -8 and -0.02024 at -16; foreground IoU deltas are -0.00012 and -0.00040. Gate remains unchanged. The five methods therefore all fail hard gates despite their large RGB error reduction.
- The randomized 7-panel pack `reviews/rd7_surface_separation_blind_review/` was reviewed at 1:1 for all 36 trials before opening its answer key. `flat_disc` holes are mostly filled cleanly; `thin_branches` retain more strands than no-fill. `soft_glass` shows colored cross/streak artifacts from unmixing the translucent source against an estimated plate, especially under larger shifts. `stacked_shapes` has occasional dark edge fringes and cannot reproduce a rear shape's hidden pixels from the single union matte/depth map. No method passes the visual gate.
- P4 first-set conclusion: an estimated plate plus a single union alpha/depth surface reduces RGB error but does not preserve all visible geometry or translucent-edge appearance. This supports testing a richer per-surface input contract and separating opacity/overlap cases before claiming 2.5D reconstruction. It does not prove that every surface-separation method will fail. No product algorithm is selected.

### P4 source-observability audit (registered before execution, 2026-11-17)

Before another algorithm set, quantify how much target-visible surface content is (1) directly observed as an opaque foreground pixel in the source, (2) visible only through partial alpha and therefore mixed with its source background, or (3) fully occluded/outside the source view. This is a diagnostic upper-bound analysis on the synthetic oracle, not a candidate renderer and not a quality gate.

- Reuse the fixed seed and scene/layer geometry from `parallax_lab.py`. For each of the 36 signed scene/shift pairs, map target-visible layer pixels back to their source coordinates using the fixed integer layer disparity. Compare the target layer ID to the source-visible layer ID and source-layer alpha.
- Classify target-visible foreground pixels as directly observed only when the corresponding source pixel is visible and layer alpha is at least 254/255; classify partially mixed when it is visible with alpha 1/255..253/255; classify unobserved when the source coordinate is outside the frame or a different layer occludes it. Alpha <=0 has no target-visible foreground contribution and is excluded.
- Report pixel counts/fractions per scene, shift, and layer. Export a three-class diagnostic mask for visual sanity. Do not use hidden RGB or these classes to render any candidate.
- The result may guide input-contract design, but cannot justify claiming a single image can reconstruct those hidden pixels. Preserve per-direction/worst-case results; do not aggregate away asymmetric occlusion.

### P4 source-observability audit result (2026-11-17)

- `captures/rd8_surface_observability/observability.json` and the two CSVs record 36 scene/shift summaries and per-layer classifications; 36 three-class masks are saved alongside them. The audit uses fixture matte/visibility only to classify observability and does not render a candidate.
- Fractions are of target-visible foreground pixels, not the full frame. `flat_disc` has 96.70% directly observed opaque color, 3.30% mixed-alpha, and 0% fully unobserved at every shift. `thin_branches` has 37.09% direct opaque, 62.91% mixed-alpha, and 0% fully unobserved. `soft_glass` is 100% mixed-alpha and has no fully opaque source samples. `stacked_shapes` has 0.15%, 0.38%, 0.90%, and 1.86% fully unobserved target-visible foreground at +2/+4/+8/+16 px respectively; the corresponding negative shifts have 0% in this fixture. This confirms strong directional asymmetry.
- At the largest tested shift, most target-visible foreground color is still sampled from a source-visible surface, even though the P4 union-matte candidates failed edge/visual gates. Thus RGB errors and translucent cross artifacts are not explained only by a large unknown-pixel area: surface identity, alpha unmixing, depth-edge association, and hidden geometry placement also matter.
- These are exact synthetic observability labels, not a real-image estimator or a universal bound. The per-pixel category mask is a diagnostic only; no hidden color was passed to any candidate.

### P4.1 oracle-surface metadata diagnostic (registered before execution, 2026-11-17)

This diagnostic isolates geometry/association from color completion by providing the exact per-surface alpha mattes and depth values from the synthetic fixture while withholding every layer's hidden RGB. Because exact per-surface mattes include occluded shape extent and cannot be inferred from one image with certainty, these runs are **oracle-input diagnostics only**; they are not candidates for adoption and do not support a product claim.

- Candidate code may read only the source composite plus exact per-surface alpha/depth metadata. It must not read any `layer_*.png` or hidden RGB arrays. For each surface, seed visible RGB only from source pixels where that surface is source-visible and alpha is >=254/255; estimate other visible partial-alpha RGB by unmixing against the candidate's estimated background plate. Reconstruct hidden RGB inside the known matte using either nearest visible surface color or fixed Telea radius 16 px. Use the same method to reconstruct the far-background plate. No parameter tuning after output inspection.
- Render each recovered surface independently at its registered depth, composite in the fixture's back-to-front order, and return source RGB exactly at 0 px. Hold all other settings to the P4 first surface-separation protocol.
- Measure same per-frame RGB, foreground geometry, edge metrics, generated-area, and runtime as P4. Compare against no-fill and the source-only P4 candidates, while labeling exact matte/depth access as an oracle advantage. A numeric or visual improvement is descriptive only; no pass/fail acceptance gate applies because the input contract is deliberately unattainable from a single source image without estimation.
- Generate a new randomized 1:1 pack for all 36 pairs and inspect it before opening its answer key. Record separately whether geometry improved and whether hidden-color/alpha artifacts remain. The finding will determine whether subsequent work should target surface estimation, hidden RGB completion, or both.

### P4.1 oracle-surface metadata diagnostic result (2026-11-17)

- `captures/rd9c_oracle_surface_metadata/diagnostic_metrics.json` records 72 frames for two diagnostic fills (nearest and Telea r16), all 36 disparities in four scenes. Candidate rendering receives the source composite and exact per-surface alpha/depth arrays only; hidden layer RGB is stripped from the metadata passed into the renderer. The exact matte includes occluded surface extent, so this is a deliberately unattainable oracle-input condition.
- Both variants produced exact target foreground geometry on all 32 nonzero cases: minimum IoU, 1 px edge precision and recall were 1.0, with zero foreground false-positive/false-negative pixels. Mean full-frame/disocclusion MAE was 0.1473/1.5727 for nearest and 0.1439/1.5469 for Telea r16, versus 1.7058/61.3367 for no-fill. Both improved full-frame MAE in 32/32 cases.
- The randomized four-panel blind pack `reviews/rd9c_oracle_surface_metadata_blind_review/` was inspected at 1:1 for all 36 pairs before opening the answer key. Correct per-surface matte/depth largely removes the overlap-boundary displacement seen with a union matte. Telea r16 avoids the conspicuous colored cross left by nearest-color completion on `soft_glass`; residual differences remain, including estimated translucent foreground color and hidden RGB. The result supports the need for per-surface geometry, but does not validate a source-only way to obtain it.
- Conclusion: surface identity/geometry is a major cause of the previous hard-gate failure. The diagnostic's exact hidden extent cannot be inferred with certainty from the source image. The next study should assess the actual per-surface matte/depth estimation route and separately score hidden-color completion; do not promote these diagnostic renders to product candidates.

## Required limitations and deferred checks

- Known synthetic depth/matte are oracle inputs; upstream AI model error, real-photo generalization, and licensing are not evaluated here.
- P4.7 source-only surface-representation audit (registered before execution, 2026-11-17)

The audit tests information retained by the source-only P4 input contract, not estimator quality. Use only the fixed `stacked_shapes` source RGB, saved 8-bit foreground alpha, and saved scalar depth map as candidate-visible files; keep exact layer identities/mattes and counterfactual renders evaluator-only.

- Assert that regenerated source RGB and baseline artifacts match byte-for-byte. Compare scalar depth codes to exact source-visible surface/depth labels; separately report opaque and mixed-alpha pixels, adjacent identity boundaries with equal stored depth, and per-surface visible/fully hidden opaque support.
- Attempt an evaluator-only swap of the two rear surface depth labels while holding surface RGB/alpha/geometry fixed. Rebuild source RGB and scalar depth and compare every allowed candidate input. Score target ownership disagreement at ±8/±16 only if all three saved input files are byte-identical; otherwise record the failed condition and do not score ownership.
- Save allowed inputs under `candidate_inputs/` and all labels/diagnostics under `evaluator_only/`. No candidate ranking, parameter tuning, or natural-image claim is allowed.
- This quantifies representation loss for one deterministic synthetic fixture only; it is not a natural-photo frequency estimate or a product acceptance gate.

### P5a CC0 photo motion-proxy review (registered before execution, 2026-11-17)

Purpose: expose visual failure modes when a single image is assigned a simple scalar depth and forward-splatted, using two locally available CC0 photographs. This is an input/renderer stress preview only. It does not evaluate an AI depth or matte model, reconstruct ground-truth motion, or accept a product method.

- Sources: `experiments/GlowLab/assets/cc0-neon-streets-1536.jpg` and `cc0-street-light-night.jpg`, using the attribution/license/hash records in `experiments/GlowLab/assets/SOURCES.md`. Assert source hashes against that ledger before processing. Apply EXIF orientation, decode to 8-bit RGB, preserve native pixel dimensions, and record ICC presence/hash without color-managing or claiming calibrated sRGB.
- Candidate controls, fixed before inspection: (1) constant depth 0.5 (rigid-plane control); (2) the existing `DepthMapLab.baseline_luma` definition—Gaussian-blurred BGR grayscale normalized so brighter is nearer; (3) `baseline_vertical`—top far to bottom near. All use full-image opaque coverage. These controls are intentionally weak and are not model candidates. Do not download weights or add manual/object masks in this diagnostic.
- Render no-fill z-buffered forward splats at identity and signed horizontal displacements `±0.5%, ±1%, ±2%` of native image width, rounded to nearest integer pixel. Nearer depth wins collisions; uncovered target pixels remain black and are reported as holes. Keep source boundaries and out-of-frame holes in the totals; do not inpaint.
- Record per source/control/offset: input and output hashes, resolution, depth percentiles, displacement, covered/hole/collision pixel counts and fractions, largest 4-connected hole component, and runtime. There is no image ground truth after camera motion, so RGB MAE/PSNR/SSIM and pass/fail quality gates are not applicable.
- Save full-size output and hole masks for every condition, plus fixed 1:1 crops: neon junction/building boundary `[560,360,1120,880]`; streetlight head/pole/wire `[48,240,528,840]`; lower scaffold `[0,760,576,1280]`. Out-of-range ROI coordinates are clipped and recorded.
- Produce randomized method/offset-blinded ROI cards and a full-frame overview. Review visible hole placement, depth-order inversions, tearing, loss of thin structures, and whether apparent movement follows the assigned prior. Reviewer is the assistant's visual inspection; independent human review remains pending. The review may reject these controls qualitatively but cannot select a production method.
- This pilot covers two night photographs only, with no depth/matte truth, no model inference, no alpha/translucency, and no product renderer. CC0 status permits this research use per the local source ledger; it does not establish subject/property releases or product suitability.
- Orthographic horizontal motion is a proxy, not a physical camera reconstruction. Perspective, vertical motion, rotation, camera intrinsics, and parallax time sequences require a later preregistered round.
- Single-image hidden content is unknowable. Any fill is a hypothesis; report synthesized-area fraction separately and never call it recovered ground truth.
- The current application depth map is 8-bit grayscale and the mesh is a regular grid. Product mesh topology, UV interpolation, rasterization, camera conventions, GPU backends, saved projects, and Render Queue parity are not tested by this lab.
- Color/alpha starts at 8-bit sRGB and straight alpha. Premultiplied GPU surfaces, HDR, and alternate transfer functions are deferred and unverified.
- Source-only per-surface estimation is not accepted. P4.7 measures source representation on one synthetic fixture only; it cannot replace rights-cleared real-image evaluation or justify claims about the frequency of ambiguity in natural images.

### P5a result and blinded visual review (2026-11-17)

- Authoritative capture: `captures/rd16d_cc0_photo_motion/`; 42 conditions (2 photographs × 3 controls × 7 offsets), 63 randomized ROI cards, native-resolution outputs and hole masks, two full-frame overviews, source hashes, and per-condition metrics in `photo_motion_metrics.json`. Earlier `rd16`, `rd16b`, and `rd16c` captures are superseded; `rd16c` had overlapping overview labels, corrected in `rd16d`.
- No local depth/matte model weights were available, so this run did not perform model inference or acquire weights. The controls are constant depth, existing luma depth, and a vertical depth ramp; they are not proposed production methods.
- Maximum ±2% shifts: luma produced 16.46% / 16.41% hole coverage on the neon city photo and 6.40% / 6.41% on the streetlight photo. Collision target counts were 258,803 / 257,887 and 43,345 / 40,168 respectively. Constant and vertical controls had about 1.04% border holes and zero collisions. At ±1%, luma holes were about 8.82% for the city and 3.25–3.26% for the streetlight. These are geometric coverage observations, not RGB quality scores.
- Visual review coverage is recorded in `captures/rd16d_cc0_photo_motion/visual_review_record.json`, with a SHA-256 for each card. Assistant inspected P0001–P0025 and P0027–P0063 in randomized A/B/C presentation before accessing the key; P0026 was inspected afterward to complete image coverage. The 63 cards are repeated method/offset/ROI comparisons, not independent samples. In reviewed city junction/building ROIs, luma depth bends road markings, roof edges, and building detail into wavy tears; reviewed streetlight ROIs show distortion in the lamp head, pole, wires, and scaffold. Hole masks expose gaps around these structures. Constant/vertical controls mostly translate the full frame rigidly and therefore provide little useful relative parallax. All 63 cards were seen, but the preregistered all-card blind review was not fully achieved because P0026 was viewed after key access. Independent human review also remains pending.
- This is a two-image, night-only stress preview with no depth/matte ground truth, model inference, alpha treatment, or product renderer. It rejects these simplistic controls for these images only; it does not estimate natural-image failure frequency or determine real model quality. No RGB metric, pass/fail gate, or method adoption is claimed.

### P5b model-depth CC0 photo motion proxy (registered before execution, 2026-11-17)

Purpose: extend P5a's two documented CC0 night-image motion proxy with the repository's already pinned monocular depth estimator. This is a no-ground-truth descriptive stress preview; it cannot measure depth accuracy or establish a production renderer result.

- Inputs are fixed to `experiments/GlowLab/assets/cc0-neon-streets-1536.jpg` and `cc0-street-light-night.jpg`, using the SHA-256 values in `assets/SOURCES.md` and rechecking them before the run. Their CC0 source records are prerequisites, not proof that two night images represent photographs generally.
- Candidate is only Depth Anything V2 Small int8 ONNX already pinned in `experiments/DepthMapLab/MODELS.md`: revision `4472b7362082ad9968fee890ca0f1e5aca36b93d`, expected SHA-256 `01aa7a23de3f4a0ee1a2bb9997e6918104c85a9f95dea46d27b9b3fb0c6b9001`, `da2_small` preprocessing, CPUExecutionProvider, and 2/98 percentile near-bright normalization. Do not add another model, tune per-image polarity, or change normalization after seeing results.
- Compare the model map against the three already registered P5a controls (`constant`, `luma`, `vertical`) at the same opaque nearest-depth forward-splat rule and signed horizontal disparities 0, ±0.5%, ±1%, and ±2% of source width. Keep source image, orientation, color decode, camera displacement, output dimensions, and renderer fixed. Score coverage/hole and collision statistics descriptively; there is no target image or gate.
- Reuse the same P5a ROIs. Generate all 84 cards (2 sources × 4 methods × 7 offsets × source-specific ROI count) in deterministic randomized order with neutral A/B/C presentation. Inspect every card before opening the answer key; record review-card SHA-256 and blind-review status. Save model raw depth, near-bright map, inference metadata, source hashes, outputs, metrics, review-card/overview hashes, script hash, and environment manifest in a new `captures/rd18_model_cc0_photo_motion/` directory. A repeated run is only required if a code/provenance inconsistency is found; no stability claim is made otherwise.
- No depth GT exists for the CC0 photographs. Report visual observations and warp geometry only; do not score model accuracy, label the model better than controls as depth estimation, set thresholds, choose a product method, or claim real-photo generalization. No model acquisition, package installation, GPU/app execution, or product parity occurs without the required explicit authorization and dependencies.
- Reproduction commands after explicit authorization: install the pinned optional runtime with `python -m pip install -r experiments/GlowLab/requirements-depth.txt`; run `flash_depth_estimate.py` on each source at default 2/98 percentiles, passing `--download-model` on the first run only; then pass each matching `depth-near-bright.png` and `depth-estimation-metrics.json` to `preview_model_photo_motion.py --model-output IMAGE=DEPTH_PNG=METADATA_JSON`. The runner requires the map and metadata sidecar to share the expected output path; it rejects mismatched source paths/dimensions, model revision/hash/license, runtime/provider, orientation, and normalization, and copies raw and normalized depth inputs into the capture.

### P6a depth-map-to-mesh sample-retention diagnostic (registered before execution, 2026-11-17)

Purpose: quantify which narrow depth features are present at the vertex samples generated by the current `DepthMeshGenerator` formula. This is a deterministic source-code sampling audit; it is not a rasterizer/rendering evaluation, depth-estimation evaluation, or image-quality acceptance test.

- Implement only the inspected source contract: input depth values are 8-bit grayscale; for grid node `(x,y)`, read `sx=min(mapWidth-1, x*mapWidth/columns)`, `sy=min(mapHeight-1, y*mapHeight/rows)`. Do not invent UV interpolation, mesh rasterization, camera projection, occlusion, or GPU behavior.
- Generate synthetic maps at 384×256 and 1536×1024. Place constant-depth narrow line segments (near value 192, background 64) at widths 1, 2, 4, 8, and 16 source pixels; test orientations 0°, 22.5°, 45°, 67.5°, and 90° and eight fixed normal offsets spanning one projected mesh-cell interval. Quantize to 8-bit before applying the exact integer sample formula.
- Test square grids 64, 128, 256, and 512 vertices per axis. The 64 grid is the generator default; 512 is the serialized setting clamp. Other grids are diagnostic comparison points, not proposed defaults.
- Per condition report whether any sampled vertex lands on the line, number/fraction of vertices that land on it, minimum distance from a sampled vertex to the geometric segment, map dimensions, grid dimensions, width, angle, phase, and exact formula/source hash. Summarize detection fraction across the eight phases per width/orientation/resolution/grid; do not aggregate away minimum/worst phase.
- Save exact source maps and 1:1 diagnostic overlays for selected line/grid cases, plus metrics and a manifest. Visually check those overlays against the recorded samples. The diagnostic's only binary observation is whether the source-encoded feature reaches a mesh vertex; no pass/fail threshold or method adoption is permitted.
- No color, alpha, motion, texture, depth-model, real-photo, reference-difference, timing, memory, or GPU metric is applicable to this sampling-only question. Mesh triangle interpolation, perspective, backface/occlusion, final image pixels, and actual render cost remain unverified and require a later product-path evaluation.

### P6a source-sampling diagnostic result (2026-11-17)

- Capture: `captures/rd17_mesh_sample_retention/`. The run has 1,600 metric rows (2 map sizes × 4 grids × 5 line widths × 5 orientations × 8 phases), 200 phase-summary rows, six 1:1 overlays with matching depth maps, source/script hashes, and a JSON manifest. All six overlays were visually checked against the recorded hit count; green markers are non-hit vertices, red markers are vertices inside the bright line feature.
- On a 1536×1024 map with the default 64×64 grid, tested phase-detection fraction averaged over the five orientations was 0.47 for 1 px lines, 0.53 for 2 px, 0.65 for 4 px, 0.78 for 8 px, and 0.93 for 16 px. The worst orientation's phase fraction was 0.12, 0.12, 0.12, 0.38, and 0.62 respectively. Phase fraction is over eight sampled normal offsets, not an image-quality or natural-image rate.
- At 1536×1024 with 512×512 vertices, the corresponding mean/worst-orientation phase fractions were 0.80/0.38 (1 px), 0.95/0.75 (2 px), and 1.00/1.00 for 4, 8, and 16 px. At 384×256, the default 64 grid was denser relative to source pixels and reached 1.00/1.00 for widths 8 and 16; the 512 grid oversamples the map and hit every tested line. These are expected lattice-versus-feature-scale effects; the 512 comparison is not a recommendation to increase product grid density.
- This confirms only that a narrow, quantized source feature may or may not land on a generated mesh vertex under the current integer lookup. It does not establish whether triangle interpolation, texture sampling, perspective, visibility, or the final renderer preserves or loses the feature. No threshold, acceptance decision, or product change follows from this diagnostic.

### P6b mesh-to-renderer source-path audit (2026-11-17)

Purpose: trace source-defined topology and vertex attributes from `DepthMeshGenerator` through render-data expansion and the image-layer draw call. This is a read-only source audit, not a GPU execution or image-quality test.

- Confirm the depth generator's quad vertex order and verify the renderer's actual polygon-to-triangle expansion rule; do not infer backend interpolation results beyond the shader inputs that are explicit in source.
- Check whether depth mesh generation creates UVs, how missing UVs are represented in render data and uploaded vertex buffers, and whether the image-layer draw call explicitly binds a per-image texture view.
- Record only source facts and exact unknowns. Do not write a software rasterizer or claim GPU texture-sampling/parity based solely on source inspection.

### P6b source-path audit result (2026-11-17)

- `DepthMeshGenerator` emits each grid cell as `[top-left, top-right, bottom-right, bottom-left]`; `Mesh::generateRenderData()` fan-triangulates polygons using `(v0, vj, vj+1)`, so the cell is split along the top-left to bottom-right diagonal. It copies any present vertex attributes per expanded triangle vertex.
- The depth generator creates only `position` attributes, no `uv`. `generateRenderData()` therefore leaves `uvs` empty; renderer conversion initializes the UV buffer to `(0,0)` for absent UVs. For the file-backed image path, the image layer sets a base-color texture path to the source file and calls `drawMesh` without an explicit `ITextureView`; renderer source resolves the material base-color path into `MeshRenderer` texture state, which is bound for the mesh shader. The shader forwards UV varyings and samples the base-color texture using transformed `In.UV`/`In.UV1`.
- The Composition controller's active depth-image branch obtains the current frame's GPU SRV and passes it as `drawMesh`'s `baseColorTextureView`, with a default `Material`. Repository-wide call-site inspection found this to be the only call that supplies that optional texture-view argument. The public wrapper forwards it, but the implementation never reads it; instead it sets the mesh renderer texture from `material.baseColorTexture()`. For a default material this path sets an empty path; `MeshRenderer::setBaseColorTexture` clears to its 1×1 white fallback. Thus the source code shows the intended frame SRV is ignored in this path and white fallback selected. The shader receives zero UVs as well. This is a source-level binding defect indication; no GPU image was captured to confirm the final pixels.
- A separate `ArtifactImageLayer::draw` file-backed route sets the source path on the material before calling `drawMesh`; this avoids the empty-texture-path condition, but its depth mesh still has no image UV attributes. That route is distinct from the Composition controller branch and is not proof of correct image mapping.
- Exact source locations: `Artifact/src/Widgets/Render/ArtifactCompositionRenderController.cpp:9181-9193`, `Artifact/src/Render/ArtifactIRenderer.cpp:1790-1798,2714,8071-8078`, `ArtifactCore/src/Graphics/MeshRenderer.cpp:6116-6129,6211-6246`, `Artifact/src/Layer/ArtifactImageLayer.cpp:2620-2631`, `ArtifactCore/include/Geometry/DepthMeshGenerator.ixx:19-38`, and `ArtifactCore/src/Mesh/Mesh.cpp:957-1012`.
- This does not establish backend raster interpolation, the final displayed pixels, depth test/occlusion, or GPU parity. No candidate, acceptance decision, or product edit follows from this audit.
- Remaining product parity requires an explicitly authorized application/GPU capture and a reference comparison; builds, tests, CMake, and GUI execution were not performed here.

### P6c piecewise-linear mesh-local depth-retention proxy (registered before execution, 2026-11-17)

Purpose: quantify how the current sampled vertex depths are reconstructed between vertices on the mesh's normalized local plane. This deterministic CPU proxy extends P6a's vertex-hit count using the source-defined triangle split; it is not an actual rasterizer, camera projection, image-texture mapping, or GPU render.

- Reuse P6a's two resolutions (384×256 and 1536×1024), 8-bit hard line maps (background 64, line 192), widths 1/2/4/8/16 px, angles 0/22.5/45/67.5/90 degrees, eight phases, and grids 64/128/256/512 (1,600 conditions). Use the same fixed segment length, center, phase calculation, and line geometry from `measure_mesh_sample_retention.py`.
- For each grid, sample vertex values with `sx=min(mapWidth-1, x*mapWidth/columns)` and corresponding `sy` exactly. Place vertices at the generator's normalized regular XY coordinates, map those parameter coordinates linearly to the map's pixel domain, and evaluate every pixel center using the exact `[TL,TR,BR]` / `[TL,BR,BL]` affine triangle split found in source. Values are the source grayscale value normalized by 255; no filtering, depth normalization, perspective, camera transform, visibility, UV, or color sampling is added.
- Report all-pixel normalized depth MAE; mean and peak line contrast retention relative to background; precision/recall/IoU after a fixed midpoint threshold of 128 (halfway between code values 64 and 192); false-positive area outside the source line; exact vertex-hit fraction; and worst/mean across the eight registered phases. These are descriptive diagnostics, not pass/fail gates or grid recommendations.
- Save a full condition CSV, phase summary, script and source hashes, manifest, and six 1:1 source-vs-reconstructed overlays for selected 1536×1024 default/max-grid cases. Confirm overlays match the recorded formula before interpretation.
- Explicit limitations: this only measures piecewise-affine vertex z reconstruction in normalized object-plane coordinates. It does not reproduce GPU perspective interpolation, projection, depth testing, texture UV mapping, shading, disocclusion, final pixels, render cost, natural-photo depth, or model error. A feature can be retained in this local surface proxy while still being absent from the product texture path identified by P6b.

### P6c mesh-local interpolation result (2026-11-17)

- Authoritative capture: `captures/rd19e_mesh_interpolation_retention/`. It contains 1,600 conditions, 200 groups of eight phase summaries, six 1:1 source/reconstruction/error overlays, six selected source/interpolated map pairs, and a manifest with the generator/depth-map/mesh source hashes, current diagnostic-script SHA-256, and both CSV SHA-256 values. All six overlay hashes match the previously inspected render, so the existing 1:1 visual review remains applicable.
- On 1536×1024 maps, averaging the five orientations and eight phases, the default 64 grid retained line contrast 0.053/0.168/0.531 and midpoint-threshold IoU 0.015/0.087/0.433 for 1/4/16 px lines. At 512 grid these values were 0.370/0.791/0.947 and 0.279/0.753/0.928. The minimum contrast retention / IoU among tested angles and phases was 0/0 for all three default-grid widths and for 1 px at 512; at 512 it was 0.500/0.399 for 4 px and 0.875/0.823 for 16 px. These summarize the registered synthetic fixture only, not natural image rates or output quality.
- A post-hoc exact-key join with P6a's 1,600 sample-audit rows shows why “any vertex hit” is insufficient as a retention proxy. For 1536×1024, 64-grid, 1 px lines, one or more vertex hits occurred in 47.5% of angle/phase cases, while mean interpolated contrast retention and midpoint IoU were only 0.053 and 0.015. At 512 grid, any-vertex detection was 80.0%, versus 0.370 contrast and 0.279 IoU. At 384×256 the respective hit rates were 70%→100% (64→512), with contrast 0.204→0.876 and IoU 0.116→0.879. These matched synthetic conditions are descriptive, not independent validation or quality thresholds; map-resolution/grid ratio materially changes the results.
- The initial capture `rd19_mesh_interpolation_retention/` preceded addition of CSV hashes to the manifest. `rd19b` added those hashes. Code review then removed an unused full-vertex distance calculation and changed the per-row Python interpolation loop to 32-row blocks. `rd19e` is the authoritative current-code run; both CSVs and the complete overlay hash map are byte/hash-identical to `rd19d`. Keep prior captures as audit artifacts; use `rd19e` as authoritative.
- This proxy adds interpolation between grid vertices to P6a's sample-hit count, but it is not a GPU raster test. It cannot close the P6b source-level image-texture binding issue, and it supports no grid recommendation or product acceptance decision.

## Completion criteria for this R&D round

1. Deterministic fixtures and exact layer-rendered targets reproduce byte-identically for the fixed seed.
2. The no-fill renderer emits per-scene/per-offset metrics and visual evidence; repeated runs agree on all non-timing values.
3. Baseline failures are reviewed and documented before any fill candidate or threshold is introduced.
4. Adoption, rejection, and later product-integration acceptance conditions are recorded separately; unverified production behavior remains explicit.
