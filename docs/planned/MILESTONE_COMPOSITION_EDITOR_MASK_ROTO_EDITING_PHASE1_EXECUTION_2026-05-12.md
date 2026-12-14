# Composition Editor Mask / Roto Editing - Phase 1 Execution

**ステータス:** In Progress

**最終更新:** 2026-08-15
**Date**: 2026-05-12

**Source**: The original design note referenced below is absent from the current inventory; this execution memo is tracked against the live `ArtifactCompositionEditor` / `ArtifactCompositionRenderController` implementation.

**Status**: Phase 1 entry/routing implemented; substantial mask/path editing and undo paths are present, while full roto quality and runtime verification remain pending
**Order**: 3 of 3

---

## Phase 1 Goal

`Mask` tool の入口と mode routing を先に固定する。

この段階では path editing の完成度よりも、入力優先順位と edit mode の切り替えを安定させる。

---

## Scope

### In

- entry bridge
- mode routing
- selection / gizmo / playhead の優先順位
- current layer と active composition の整合

### Out

- full vertex editing
- bezier handle 完全対応
- inspector の完全整備

---

## Current Boundary Note

- この Phase 1 は `Mask` tool の入口と mode routing に絞る
- path editing の本体は次段で扱う
- `selection / gizmo / playhead` と競合しない入力優先順位を先に決める
- `FrameDebugSnapshot` と report text の観測は編集 UI の外側で維持する

---

## First Files

1. `Artifact/src/Widgets/Render/ArtifactCompositionEditor.cpp`
2. `Artifact/src/Widgets/Render/ArtifactCompositionRenderController.cpp`
3. `Artifact/src/Widgets/Render/ArtifactRenderLayerWidgetv2.cppm`
4. `ArtifactCore/src/UI/RotoMaskEditor.cpp`
5. `Artifact/src/Widgets/ArtifactInspectorWidget.cpp`

---

## First Move

1. `ArtifactCompositionEditor.cppm` で entry bridge を確認する
2. `ArtifactCompositionRenderController.cppm` で mode routing を整理する
3. `ArtifactRenderLayerWidgetv2.cppm` で selection / gizmo / playhead の優先順位を詰める
4. `RotoMaskEditor.cppm` は state sync の確認に使う

---

## Tasks

### 1. Entry Bridge

- toolbar / shortcut / menu の入口を統一する
- `Mask` tool の起点を1つに寄せる

### 2. Mode Routing

- `EditMode::Mask` の遷移を整理する
- gizmo / pan / playhead と衝突しない優先順位を決める

### 3. State Sync

- current layer / selected layer / composition の状態を壊さない
- mode 切替時に古い editing state を残さない

---

## Recommended Order

1. entry bridge の入口をまとめる
2. `EditMode::Mask` の routing を固める
3. selection / gizmo / playhead の優先順位を確認する
4. state sync の後始末を整える
5. 次の path editing に渡す

---

## Done Criteria

- `Mask` tool の入口が迷わない
- edit mode が安定して切り替わる
- 次の path editing に入る準備ができる

## Static audit follow-up (2026-07-29)

`ArtifactCompositionEditor` と `ArtifactCompositionRenderController` を静的に確認した。Mask tool の入口、ガイド表示、MaskPath/MaskHandle の hit test、頂点・接線編集、undo 反映、quick preset、状態表示が存在する。ビルド・実機操作は未実施。

### 判定

Phase 1 の entry bridge / mode routing / state sync は実装済みとしてマークする。現行コードでは mask vertex / tangent の hit test、drag、delete、proportional edit、mask overlay、path vertex / tangent 編集、transactional Undo まで確認できるため、単なる入口実装という旧記述は更新する。ただし full Roto の品質、入力競合、保存・再読込 parity、runtime parity は未検証として残す。

### 2026-08-15 現行コード監査

- `ArtifactRenderLayerWidgetv2.cppm` に `EditMode::Mask`、mask/display mode、mask handle hit test、vertex/tangent drag、proportional drag、delete、mask overlay、Undo transaction が存在する。
- 同ファイルには shape/custom path の vertex/tangent 編集と `PathVertexEditCommand` もあり、Phase 1 の「full path editing は次段」という前提を部分的に超えている。
- `ArtifactCompositionRenderWidget.cppm` から Mask tool、Rotation、Anchor Point の入力 routing と mode 切替が確認できる。
- ただし実機での pointer priority、複数 mask/path の編集、保存後の再読込、フレーム変化中の編集整合性はコード検索だけでは証明できない。
