# Active Implementation Triad / May 2026

**Date**: 2026-05-12

**最終更新:** 2026-08-15
**Status:** Project Health／Timeline Keyframe は完了扱い、Mask／Roto は Phase 1 超の実装済み・runtime 検証待ち

This note grouped the three implementation slices that were once ready for direct work.

The goal is to make the next starting point obvious and keep the work order stable across sessions.

---

## Active Slices

Status:

- Project Health / Problem View Wiring: done
- Timeline Keyframe Editing: done
- Composition Editor Mask / Roto Editing: follow-up remains

### 1. Project Health / Problem View Wiring

- Goal: connect `DiagnosticEngine` and `ProjectDiagnostic` into the app-side validation flow
- Status: done
- Phase 1 memo: [`../done/MILESTONE_PROJECT_HEALTH_PROBLEM_VIEW_PHASE1_EXECUTION_2026-05-12.md`](MILESTONE_PROJECT_HEALTH_PROBLEM_VIEW_PHASE1_EXECUTION_2026-05-12.md)
- Best for: load / save / render preflight validation wiring

### 2. Timeline Keyframe Editing

- Goal: make selected layer keyframes visible and readable on the timeline
- Status: done
- Phase 1 memo: [`../done/MILESTONE_TIMELINE_KEYFRAME_EDITING_PHASE1_EXECUTION_2026-05-12.md`](../done/MILESTONE_TIMELINE_KEYFRAME_EDITING_PHASE1_EXECUTION_2026-05-12.md)
- Best for: marker visibility, lane emphasis, header summary

### 3. Composition Editor Mask / Roto Editing

- Goal: stabilize `Mask` tool entry and mode routing before deeper path editing
- Status: follow-up remains
- Phase 1 memo: 親文書へ統合済み
- Best for: entry bridge, edit-mode routing, state sync

---

## Recommended Order

1. Project Health / Problem View Wiring
2. Timeline Keyframe Editing
3. Composition Editor Mask / Roto Editing

This order keeps the work moving from app-wide validation, to timeline readability, to composition editing entry stability.

## 2026-07-25 実装監査

Project Health と Timeline Keyframe Editing は本書の記載どおり完了扱いでよい。Composition Editor Mask / Roto は、Mask tool の入口、ショートカット、`EditMode::Mask` 相当の routing、mask path／handle の hit test・編集・undo、表示ガイドまで実装が広がっていることを確認した。ただし、full vertex／Bezier editing の操作品質、複数マスク・モード競合、runtime の状態同期は未検証である。したがって Triad 全体は「1・2完了、3は Phase 1 以上の実装ありだが follow-up 継続」と整理する。

---

## Why This Order

- `Project Health` gives a safer validation loop for the other two slices
- `Timeline Keyframe Editing` improves the core animation workflow before deeper editor work
- `Mask / Roto Editing` is easiest to advance once the entry routing is stable

---

## First Move

If starting now:

1. Open `../done/MILESTONE_PROJECT_HEALTH_PROBLEM_VIEW_2026-04-14.md`
2. Fix the `DiagnosticEngine` / `ProjectDiagnostic` result path first
3. Then move to `../done/MILESTONE_TIMELINE_KEYFRAME_EDITING_2026-03-27.md`
4. Leave `Composition Editor Mask / Roto Editing` for after the validation path is stable

---

## Working Notes

- `Project Health` is the safest slice to start with because it improves validation for the other two slices
- `Timeline Keyframe Editing` is the animation-facing slice and should follow once validation is stable
- `Mask / Roto Editing` is an editor-routing slice and benefits from the first two being clear
- if a session stalls, return to the Phase 1 memo instead of jumping to the broader milestone

## Static audit follow-up (2026-07-25)

- Project Health / Problem View Wiring and Timeline Keyframe Editing remain correctly classified as completed in the referenced done memos.
- Composition Mask/Roto has materially advanced beyond the original entry-only scope: mask-tool routing, shortcuts, path/segment/vertex/tangent hit tests, Bezier helpers, guide visibility, mask creation, and undo command paths are present in the composition editor/controller.
- Full interaction quality for vertex/Bezier editing, multiple-mask/mode conflicts, and runtime state synchronization remains unverified. The triad status therefore stays “1-2 complete; 3 implemented beyond Phase 1 with follow-up remaining.”
- No build or runtime verification was performed under the repository policy.

## Update 2026-08-15

現行コードと参照先を追加照合した。Project Health／Problem View Wiring と Timeline Keyframe Editing は完了済みの扱いを維持できる。Composition Editor Mask／Roto は mask tool routing、shortcuts、path／segment／vertex／tangent hit test、Bezier helper、guide、mask creation、Undo経路まで Phase 1を超えて実装されている。

未完了・未検証なのは、full vertex／Bezier操作品質、複数maskとmodeの競合、runtimeでの状態同期である。Triadの判定は「1・2は完了、3は実装進展済みだがfollow-upとruntime受入れがpending」とする。

---

## Related Docs

- [`MILESTONE_HARNESS_ENGINEERING_2026-05-12.md`](../archived/MILESTONE_HARNESS_ENGINEERING_2026-05-12.md)
- [`MILESTONE_APP_DEBUGGER_GOAL_FIRST_SUMMARY_2026-05-12.md`](../archived/MILESTONE_APP_DEBUGGER_GOAL_FIRST_SUMMARY_2026-05-12.md)
- [`MILESTONE_FRAME_DEBUG_GOAL_FIRST_SUMMARY_2026-05-12.md`](../archived/MILESTONE_FRAME_DEBUG_GOAL_FIRST_SUMMARY_2026-05-12.md)
- [`MILESTONE_COMPOSITION_EDITOR_MASK_ROTO_EDITING_2026-03-28.md`](../done/MILESTONE_COMPOSITION_EDITOR_MASK_ROTO_EDITING_2026-03-28.md)
- [`../done/MILESTONE_TIMELINE_KEYFRAME_EDITING_2026-03-27.md`](../done/MILESTONE_TIMELINE_KEYFRAME_EDITING_2026-03-27.md)
- [`../done/MILESTONE_PROJECT_HEALTH_PROBLEM_VIEW_2026-04-14.md`](MILESTONE_PROJECT_HEALTH_PROBLEM_VIEW_2026-04-14.md)
