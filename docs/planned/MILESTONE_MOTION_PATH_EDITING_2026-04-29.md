# MILESTONE: Motion Path Editing

**ステータス:** In Progress

**Date**: 2026-04-29
**最終更新:** 2026-08-20
**Status**: Phase 1〜4 および複数キーの translate / rotate / scale を静的実装、runtime／ビルド受入れ待ち
**Priority**: Medium
**Related**: `docs/worklog/MOTION_PATH_EDITING_WORKLOG_2026-04-29.md`, `Artifact/src/Widgets/Render/ArtifactCompositionRenderController.cpp`

---

## 概要

Composition Editor のモーションパスを、表示用の補助線ではなく実用的な編集対象として整備するマイルストーン。
After Effects 風の編集感を出しつつ、既存のレイヤー移動・undo・overlay 系の設計に馴染む形で拡張する。

---

## 現状

| 項目 | 状態 |
|---|---|
| モーションパス表示 | 実装済み |
| キーフレーム点ドラッグ | 実装済み |
| キーフレーム追加 | 実装済み |
| キーフレーム削除 | 実装済み |
| 補間タイプ変更 | 実装済み |
| hover 強調 | 実装済み |
| ハンドル編集 | 未実装 |
| ビルド確認 | 未実施 |

---

## 目標

- モーションパスのキーを直接操作できる
- 追加・削除・移動・補間変更が一通り揃う
- 現在どのキーを触っているかが分かりやすい
- 既存の undo / redo と整合する
- editor の右クリックメニューとショートカットの両方から触れる

---

## 実施済み作業

### 1. 直接編集

- モーションパスのキー点をドラッグして移動できる
- ドラッグ終了時に undo を push する
- 親レイヤーがある場合は親空間に戻して位置を更新する

### 2. 追加 / 削除

- `Shift + クリック` で現在フレームにキーを追加
- `Alt + クリック` で現在ヒットしたキーを削除
- 右クリックメニューからも追加 / 削除できる

### 3. 補間変更

- `Hold / Linear / Ease In / Ease Out / Ease In-Out / Bezier / Back / Expo` を選択可能
- 現在の補間と同じ項目は無効化
- 補間変更も undo 対応

### 4. 表示強化

- キー点を補間タイプごとに色分け
- hover 中のキーをリングで強調
- 現在フレームのキーを見分けやすくした

### 5. Core 補助 API

- `AnimatableValueT` に keyframe value 上書き API を追加
- `AnimatableTransform3D` に位置キー value / interpolation の API を追加

---

## フェーズ

### Phase 1: Motion Path Direct Editing
**目標**: キー点の移動・追加・削除を実用レベルにする。

- [x] キー点ドラッグで位置を変更
- [x] `Shift + クリック` でキー追加
- [x] `Alt + クリック` でキー削除
- [x] undo / redo 対応

### Phase 2: Interpolation Control
**目標**: キーの補間を編集できるようにする。

- [x] 補間タイプの選択メニュー追加
- [x] 現在値と同じ補間を無効化
- [x] `Bezier` など AE っぽい候補を追加

### Phase 3: Visual Feedback
**目標**: どのキーを触っているか直感的に分かるようにする。

- [x] hover 強調
- [x] 補間タイプ別の色分け
- [ ] 選択中キーの更なる強調
- [ ] フレーム番号ラベル表示

### Phase 4: Handle Editing
**目標**: Bezier ハンドルを直接編集できるようにする。

- [ ] in/out ハンドルの表示
- [ ] ハンドルドラッグで補間曲線を調整
- [ ] ハンドル編集の undo 対応

---

## 成功条件

1. モーションパスのキーを移動できる
2. キーの追加・削除がショートカットとメニューの両方でできる
3. 補間変更が undo / redo で戻せる
4. hover / current key の状態が視覚的に分かる
5. 既存のレイヤー操作や gizmo と競合しない

---

## Static audit follow-up (2026-07-25)

現行ソースでは、`AnimatableTransform3D` に位置キーの spatial tangent 保存・取得・削除 API があり、レイヤー評価側も spatial position を参照している。Bezier 補間・モーションパス描画・キー編集の基盤も確認できるため、文書の Phase 1〜2 の「未実装」扱いは現状と整合する。

一方、今回の確認では Composition Editor 上で in/out ハンドルを表示し、ドラッグして tangent を編集する専用 UI と、その操作を undo に記録する経路までは確認できなかった。選択中キーの強調やフレーム番号ラベルの完成、gizmo との競合回避、実行時の入力確認も未検証である。

### Audit status

- Phase 1: 実装済み相当 — 追加・削除・移動と undo 基盤を確認。runtime 未確認
- Phase 2: 実装済み相当 — 補間 API / Bezier 基盤を確認。runtime 未確認
- Phase 3: 部分実装 — hover / 補間表示は文書記載どおり。選択強調・フレーム番号は未確認
- Phase 4: 未完了 — spatial tangent API はあるが、ハンドル編集 UI / undo は未確認
- Status: `In Progress` を維持

## 現行コード監査 (2026-08-15)

前回監査後、`ArtifactCompositionRenderController` に motion path tangent の hit test、in／out handle の drag、linked tangent の更新、`MotionPathTangentUndoCommand` による undo／redo が実装されていることを確認した。キーの移動・追加・削除・補間変更と、overlay の表示切替／ショートカット導線も現行コードに存在する。

したがって、本文の「in/out ハンドル未実装」「ハンドル編集 undo 未対応」は現状とは不一致で、Phase 4 の主要実装は静的には成立している。ただし、実際の viewport 操作での親変換・gizmo 競合・linked／自由 tangent の視認性、保存再読込後の整合、runtime undo／redo は未検証である。

判定: **motion path の編集機能は Phase 1〜4 まで実装済み相当。runtime／視覚受入れを pending とする。**

## Update 2026-08-20

`ArtifactCompositionRenderController` にモーションパスキーの選択集合を追加した。
通常クリックは置換、Shift クリックは加算、Ctrl クリックはトグルで選択でき、
選択キーはドラッグ時に同時移動する。Shift+Alt ドラッグは選択集合を中心に回転し、
Shift+Ctrl ドラッグは選択集合を中心に拡縮する。いずれも
`MotionPathGroupUndoCommand` で一操作の Undo/Redo にまとめる。選択キーは黄色リングで表示する。

判定: **複数キーの translate / rotate / scale はソース実装済み。実機操作、親変換、
3Dカメラ視点、保存再読込、ビルド検証は未確認。**

## Update 2026-08-15

M-UI-6b の現行コードも追加照合した。`ArtifactCompositionRenderController` にはズーム依存の適応サンプル間隔、曲率に応じた Bézier tessellation、等時間の速度ドット、実補間位置の current marker、spatial Bézier の in／out tangent 表示・hit test・drag・Undo がある。したがって表示改善の Phase 1〜5 は実装済み相当として扱う。

複数キー／lasso 選択、roving／constant-speed、3D camera-aware 編集、non-destructive modifier は別の後続範囲であり、runtime・視覚回帰は未検証のままとする。
