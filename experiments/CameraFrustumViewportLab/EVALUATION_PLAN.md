# Camera Frustum Viewport Lab — Evaluation Plan

**Last updated:** 2026-11-28

## Purpose and scope

Evaluate whether a Nuke-like camera representation is readable in a 3D viewport: camera body, lens axis, near/far gates, and four frustum sides. The target is display geometry only. This work does not alter or evaluate rendered image pixels, camera render output, or Artifact production code.

This is not an image-effect R&D task: no image-processing effect or output-image quality is being developed. The image-effect evaluation rules therefore do not apply. A separate viewport visual and geometry acceptance plan is used here.

## Reference and baseline

- Donor behavior: [Foundry's Nuke Camera reference](https://learn.foundry.com/nuke/Content/reference_guide/3dnew_nodes/camera.html) says focal length and horizontal aperture determine field of view; vertical aperture is separately available; near/far define clipping planes; camera display geometry affects only the 3D Viewer; display mode and world-scale representation are display controls.
- Current Artifact baseline: `CompositionRenderController` constructs near/far world corners by unprojecting clip-space corners and draws them through `drawGizmoLine`. The existing renderer source is the implementation baseline, but a matching runtime capture has not been obtained.
- The Nuke documentation is a behavior reference, not a pixel-perfect visual target or ground truth for Artifact's world-unit contract.
- This prototype uses procedural geometry only. No image fixtures or third-party assets are required.

## Fixed sample and conditions

- Prototype camera position/orientation: origin, looking down local `-Z`; observer camera uses the lab's orbit view.
- Camera model variants: `compact` (small body and short lens), `nuke` (camera proxy with lens and viewfinder), and `cinema` (larger body, lens rings, EVF, handle, tripod plate, and matte box). All variants share the same computed near/far frustum.
- Lens: 50 mm focal length, 24.576 mm horizontal aperture, 18.672 mm vertical aperture.
- Clip interval: near 0.1 and far 10 scene units. These are a readable lab sample, not claims about Artifact defaults.
- Viewport: record browser, GPU, WebGL2 implementation, CSS viewport dimensions, device-pixel ratio, and display mode for every capture.
- Color: UI colors are sRGB CSS values; the WebGL framebuffer is an SDR display preview. No HDR or alpha-image contract is evaluated.
- State changes: record lens/aperture/clip values and orbit state for every capture. Query parameters make states reproducible. No temporal image sequence is applicable; redraws are input-driven.

## Acceptance procedure

1. Compare all three camera models at the same lens, aperture, clip, and observer view in wireframe and solid + wireframe modes. Capture one full view and one close view for each model.
2. Confirm changing model style changes only the camera body details: near/far corner coordinates, gate dimensions, and side connections remain identical.
3. Sweep focal length through 18, 35, 50, 85, and 135 mm while holding both apertures and clip values fixed. Confirm the gate narrows monotonically as focal length increases for every model.
4. Change horizontal and vertical aperture independently. Confirm only the matching gate dimension changes and all far corners remain connected to their corresponding near corners.
5. Change near and far independently. Confirm both gate depths follow the entered values, `near > 0`, and `far > near` remain enforced.
6. Orbit through front, side, and rear-oblique views; pan and dolly from a full-scene view to a close view. Confirm each model stays readable and remains attached to the same camera origin.
7. Review the full viewport and a 2× crop around the camera body and near gate for edge overlap, clipping, and legibility. Record reviewer, date, browser/GPU, screenshots, and any defect coordinates.

## Native Artifact viewport evaluation

The native runtime check is the primary product-path evaluation. Use the existing `ArtifactCameraFrustumViewer` target and its MCP stdio controls; do not add UI event wiring for this evaluation.

- Fixture: one active perspective camera layer, 52° field of view, near clip 80, far clip 900, viewed from the fixture's oblique orientation.
- Geometry check: `viewport.verifyFrustum` must report four finite corners on each clip plane, plane distances matching the configured clips within `max(0.5 world units, 1% of clip distance)`, and corners aligned to the camera forward axis.
- Drawing check: `viewport.runChecks` must pass in both perspective and orthographic modes. In each mode, enabling the overlay must add at least 30 green overlay pixels over the disabled baseline; the geometry check must also pass.
- View check: inspect the default oblique view, a side view, and a rear-oblique view using `viewport.setView`; rerun geometry and pixel checks after each orientation change.
- Evidence: save a native viewport capture for the default oblique view and record the returned state, projection mode, capture dimensions, capture path, GPU/backend, driver, build preset, and date. Keep generated captures under this lab's ignored `captures/` directory.
- Scope: this confirms the current Artifact camera-frustum overlay in the tested runtime/backend. It does not establish focal-length/aperture parity, all GPU backends, application-wide camera behavior, or rendering output changes.

## Pass criteria

- Frustum topology is correct: 4 near edges, 4 far edges, 4 connecting sides, and a camera axis/body are visible in the intended views.
- All three camera body options remain distinguishable, and changing the body option does not change lens-derived frustum geometry.
- Gate width and height follow `distance * aperture / focalLength`; changing one aperture affects only its axis.
- Clip inputs remain finite and ordered, with positive near and far strictly greater than near.
- Orbit, pan, and dolly alter only the observer view; the camera geometry stays in its own coordinate frame.
- Wireframe and solid + wireframe modes remain readable without the fill obscuring gate edges or camera body.
- No severe clipping, missing edge, inverted corner order, NaN/Inf vertex, or stale geometry is present.
- Performance is recorded as redraw latency / frame time on the stated browser and GPU. No budget is declared until a baseline is measured; no performance pass can be claimed from static inspection.

## Evidence and status

Required evidence: full viewport captures, camera-body / near-gate crops, exact control values, browser and GPU details, reviewer/date, and defect log. Keep generated screenshots under this lab's ignored `captures/` directory. Only manually selected final evidence may be force-added with a manifest containing source, date, conditions, and hash.

**WebGL2 concept evidence:** Edge 157.0.4341.60 headless with WebGL2/SwiftShader; CSS viewport 1314×934. The close comparison used focal 50 mm, aperture 24.576×18.672 mm, near 0.1, far 1.5, yaw 0.8, pitch 0.48, distance 1.8, target Z 0.18. Solid + wireframe captures are `model_compact_detail.png`, `model_nuke_detail.png`, and `model_cinema_detail.png`; matching wireframe captures are `model_compact.png`, `model_nuke.png`, and `model_cinema.png`. `model_nuke_full.png` records the full 0.1–10 clip interval.

**Geometry smoke check:** all active vertices are finite and within fixed buffer capacity. The far gate width is 4.9152 scene units in all three models. Line/fill vertex counts are Compact 144/66, Nuke-style 168/102, and Cinema 240/210.

**Visual observation:** all three body silhouettes are distinct. The Cinema model has the most identifying parts and the most line density. At long clip ranges the camera body occupies much less screen space than the frustum, so a future product design should consider a representation scale independent of near/far geometry. Performance was not measured. These are browser concept captures, not Artifact renderer evidence.

**Status:** the three WebGL2 concept models have been visually reviewed. The native Artifact viewer has not been built or run; no Diligent backend has passed, and product integration remains unverified.

## Integration gate

If the native criteria pass, compare the tested behavior with the current app and library implementation before changing either. Preserve the camera/world-unit contract and overlay ordering, and only add behavior the native test shows is missing. Re-evaluate each supported backend before claiming backend parity. Do not add new UI/event wiring.
