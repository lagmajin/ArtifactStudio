> **SUPERSEDED** — 2026-08-04: 統合先 [MILESTONE_SHORTCUT_CONTEXT_MAP_2026-04-21.md](../planned/MILESTONE_SHORTCUT_CONTEXT_MAP_2026-04-21.md)

# M-SC-2 Phase 3 Preset / Editor Integration

**最終更新:** 2026-11-10
**作成日:** 2026-04-21

## Goal

context 別 keymap を preset / editor UI から扱えるようにする。

## Tasks

- `Blender / Default / Custom / Workspace` preset を context ベースで保存する
- `ArtifactShortcutEditorDialog` から widget / region ごとの keymap を編集する
- 競合表示と revert を入れる
- `loadPreset()` の適用単位を明確にする

## Output

- context 別 shortcut editor
- preset の保存/読み込みルール
- workspace 単位の keymap 差し替え手順
