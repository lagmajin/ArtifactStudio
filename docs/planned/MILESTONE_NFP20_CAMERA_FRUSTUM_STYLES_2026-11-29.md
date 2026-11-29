# MILESTONE: カメラフラスタム表現モデルの切替（#20）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §3-20
**優先度:** 効果 中 / コスト M

## 1. 目的

カメラの多いコンポジションで、フラスタムオーバーレイの見せ方を用途に応じて切り替えられるようにする。レンズ由来の幾何は変えず、ボディ表現だけを選べるようにする。

## 2. 現状（静的事実）

- `experiments/CameraFrustumViewportLab/README.md:13-23,79` と `EVALUATION_PLAN.md:64-70`: Compact / Nuke-style / Cinema の 3 モデルを WebGL2 で目視比較。ファーゲート幅は 4.9152 で共通、有限頂点のスモークチェック済み。
- `Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerOverlays.cpp:1579-1587`: `showCameraFrustumOverlay_ && has3DCamera` のとき `buildCameraFrustumVisual()` による単一表現を描画。
- `Artifact/include/Widgets/Render/ArtifactCompositionRenderController.ixx:876`: スタイル設定なし。
- `MILESTONE_CAMERA_PROJECTION_2026-03-31.md`, `MILESTONE_CAMERA_OVERLAY_EXPERIMENT_2026-04-02.md:66-76`, `MILESTONES_BACKLOG.md:1124-1125` はトグル／オーバーレイ追加で、表現切替は未計画。

## 3. スコープ

### 対象

- 3 表現モデルの列挙と設定（Compact / Nuke / Cinema）
- `buildCameraFrustumVisual()` の出力へ表現スタイルを渡す
- 既存トグルとの共存

### 非対象

- レンズ／投影パラメータの変更
- プロトタイプの WebGL2 コードを製品へ持ち込むこと
- 新規 `QPainter` 描画（既存の renderer 経由 DTO を維持）

## 4. 実装フェーズ

### Phase 1: 表現データの分離

1. ファーゲート／ニア／far の幾何とボディ装飾を分離
2. 3 スタイルの装飾を既存 renderer DTO で表現
3. 幾何は従来どおりレンズから算出

### Phase 2: 設定の露出

1. 既存のオーバーレイ設定にスタイル列挙を追加
2. 保存／再読込の往復
3. 新規シグナル／スロットは追加しない

### Phase 3: 検証

1. 3 スタイルでファーゲート幅が同一
2. カメラを動かしても表現が崩れない
3. オーバーレイ Off で何も描かれない

## 5. 受入条件

- [ ] 3 スタイルが切替できる
- [ ] ファーゲート幅が 4.9152 で一致（fixture 条件）
- [ ] 既存オーバーレイの見た目が既定で変わらない
- [ ] 保存／再読込が往復する
- [ ] 新規 `QPainter` / QtCSS なし

## 6. リスク

- 装飾を増やすとオーバーレイが読みづらくなる（既定は Compact を維持）
- 既存のカメラオーバーレイ座標系とプロトタイプの座標系が異なる

## 7. 見積

Phase 1: 6–8h / Phase 2: 3–4h / Phase 3: 3h → 合計 12–15h

## 8. 未検証・要確認

- プロトタイプの 4.9152 が製品の単位系でも同じ意味か
- `buildCameraFrustumVisual()` が装飾の差し込みに対応する設計か
