# Repository Audit: Editor Interaction

**最終更新:** 2026-06-11

## Purpose

Inspect viewport editing, gizmo interaction, inline editing, and shortcut handling as one interaction stack.

## Scope

- `Artifact/src/Widgets/Render/ArtifactCompositionEditor.cpp`
- `Artifact/src/Widgets/Render/ArtifactCompositionRenderController.cpp`
- `Artifact/src/Widgets/Render/TransformGizmo.cpp`
- `Artifact/src/Widgets/Render/ArtifactTextGizmo.cpp`

## Questions to Answer

- Which interactions are modal, and which should be non-modal?
- Where do hit tests or drag state overlap in surprising ways?
- Which editing flows are still split between dialog and in-canvas behavior?

## Deliverable

- A conflict map for mouse, keyboard, and edit-mode transitions.

