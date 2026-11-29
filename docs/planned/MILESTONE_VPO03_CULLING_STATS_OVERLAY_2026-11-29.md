# MILESTONE: Frustum culling 統計オーバーレイ（VPO03）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/VP_OFFLINE_RENDER_NEW_IDEAS_2026-11-29.md` §2.1
**優先度:** 効果 中 / コスト S

## 1. 目的

3D レイヤーが「視錐台外で描かれないのか、エラーなのか」を VP 上で説明できるようにする。既に計測しているカウンタを表示するだけ。

## 2. 現状（静的事実）

- `Artifact/include/Widgets/Render/ArtifactCompositionRenderController.ixx:877-885`: `ViewportCullingStats` と `viewportCullingStats()` getter を宣言。
- `Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerImpl.cpp:1823`: 状態を保持。
- `Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerLayerDrawing.cpp:1627-1631`: tested / culled / drawn カウンタを更新。
- `Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerFrameExecution.cpp:936`: フレーム開始時にリセット。
- getter の呼び出し箇所ゼロで、オーバーレイも存在しない。
- `docs/technical/GPU_CULLING_DESIGN_2026-10-18.md:90` は「診断カウンタのみ」と明記し、VP 表示は計画していない。

## 3. スコープ

### 対象

- 既存カウンタを読む VP オーバーレイ（renderer の DTO / GPU API 経由、`QPainter` 禁止）
- 表示のオン／オフを既存のオーバーレイ設定に追加
- tested / culled / drawn と cull 率の表示

### 非対象

- カリング判定自体の変更
- GPU カリングの新規実装

## 4. 実装フェーズ

### Phase 1: 読み取り

1. `viewportCullingStats()` をオーバーレイ描画経路から呼ぶ
2. カウンタを固定容量の値型へコピー（参照の寿命に依存しない）
3. フレーム外でのリセット順を確認

### Phase 2: 表示

1. 既存の `ArtifactCompositionRenderOverlay` 系に描画関数を追加
2. 既存のステータス／情報チップのスタイルを流用（QtCSS 禁止）
3. オーバーレイ切替は既存設定に追加

### Phase 3: 検証

1. カメラを動かすと culled 数が変わる
2. 3D レイヤーが無いときは 0
3. オフで描画が消える

## 5. 受入条件

- [ ] 3 カウンタが表示される
- [ ] リセットが効く
- [ ] 新規 `QPainter` / QtCSS なし
- [ ] フレーム中に文字列を生成しない

## 6. リスク

- カウンタ更新スレッドと描画スレッドが異なる場合、読み取りが tearing を起こす
- 表示が常時だと VP が clutter する（既定オフ）

## 7. 見積

Phase 1: 2h / Phase 2: 3h / Phase 3: 2h → 合計 7h

## 8. 未検証・要確認

- `ViewportCullingStats` のフィールド名と型
- 既存オーバーレイ設定の追加箇所
