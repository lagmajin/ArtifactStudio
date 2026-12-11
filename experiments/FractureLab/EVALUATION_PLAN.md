# FractureLab Image Evaluation Plan

**最終更新:** 2026-12-11

**Status:** Planned; no image evaluation has been run.

## Objective and scope

Evaluate whether ImageLayer fracture preserves source texture coverage and alpha edges while producing distinct Radial, Voronoi, and Splinter patterns. Evaluate the relative-speed impact response, shard motion, and frame-to-frame stability through the ImageLayer GPU path. VideoLayer and software fallback are separate paths and remain out of scope for this plan.

The attached concept images communicate feature intent only. They are not pixel references or authoritative physical fracture shapes.

## Baseline and materials

The baseline is the same source image rendered with fracture disabled, using the same layer transform, crop, opacity, color pipeline, output resolution, GPU backend, and display transform.

Create three deterministic synthetic RGBA fixtures under `experiments/FractureLab/fixtures/` before candidate comparison:

1. Opaque image with fine strokes, small text, and high contrast edges.
2. Image with a transparent silhouette and thin alpha boundary.
3. Image with semitransparent edges, saturated colors, and highlights above display white when the source format supports HDR.

The fixtures, their generating script, source conditions, usage terms, version, and SHA-256 hashes are not registered yet. Record them in a manifest before evaluation. No external image will be treated as ground truth.

## Fixed conditions and cases

Record the source dimensions and format, RGBA and alpha association, color space and transfer function, crop, output resolution, display transform, GPU/backend, frame rate, deterministic seed, impact point, source body mass, collision friction and restitution, and fracture settings.

Run Radial, Voronoi, and Splinter with 16, 64, and 256 shards. For each pattern, compare impacts below, near, and above the authored shatter threshold. Capture the baseline and the impact frame plus consecutive frames before and after impact. Use the same fixture and conditions for every candidate.

## Evaluation and acceptance

- Inspect the full frame and crops of fine strokes, alpha boundaries, and highlights at 1:1 and enlarged display scale. Missing regions, UV displacement, holes, duplicate coverage, alpha fringe, and temporal flicker are critical defects.
- Record RGB and alpha minima, maxima, quantiles, and non-finite sample counts for the full image and selected regions. Measure alpha leakage in a boundary band and source UV coverage by mapping output shard regions back to source coordinates.
- Pixel difference from the fracture-disabled baseline is descriptive only because the intended result changes the image. Derive the numerical UV coverage tolerance from repeated baseline and rasterization measurements, and freeze it before inspecting candidate output.
- Confirm that sub-threshold impacts do not shatter, threshold-crossing impacts change body topology once, and seeking to a captured frame restores the same visible shard state. Record body and shape creation counts and verify the 256-body cap.
- Record frame time and GPU time/memory on the same machine and backend for baseline and candidates. If a backend, output path, or metric cannot be measured, mark it unverified rather than passing it.

## Execution and evidence

Required evidence includes the fixture manifest and hashes, exact settings, baseline and candidate captures, full frames and region crops, metric outputs, GPU/backend and application revision, execution date, reviewer, findings, and known limitations. Keep generated captures and arrays ignored by default; only individually selected final evidence may be force-added with a manifest entry.

This plan was recorded after implementation work had begun. No fixture, capture, metric, runtime, GPU, performance, or visual acceptance check has been completed. The repository instructions currently prohibit builds, tests, and Windows GUI operation without an explicit user request, so those checks remain pending.
