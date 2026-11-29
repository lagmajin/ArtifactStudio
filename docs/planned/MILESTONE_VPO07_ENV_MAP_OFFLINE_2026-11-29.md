# MILESTONE: HDRI／skybox のオフライン伝播（VPO07）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/VP_OFFLINE_RENDER_NEW_IDEAS_2026-11-29.md` §2.2
**優先度:** 効果 高 / コスト M

## 1. 目的

VP で見えている環境マップ／背景を最終書き出しにも反映する。現在はプレビュー側だけで解決され、Render Queue では落とされる。

## 2. 現状（静的事実）

- `Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerFrameExecution.cpp:1550-1572`: 環境レイヤーを解決し `setEnvironmentMap()` / `setEnvironmentRotation()` / `setEnvironmentBackgroundVisible()` を呼ぶ。
- 同 `:3409`: skybox を描画。
- `Artifact/src/Render/ArtifactRenderQueueService.cpp:4236,5243`: 新しい renderer を作るが、環境系 API の呼び出しがファイル内にゼロ。
- API と MeshRenderer の公開は `Artifact/src/Render/ArtifactIRenderer.cpp:6895-6956,2853-2868` に存在。
- `MILESTONE_ENVIRONMENT_MAP_2026-03-28.md` は preview／skybox／IBL アセットを扱い、最終経路の配線は無い。

## 3. スコープ

### 対象

- 環境レイヤー解決を preview と offline で共有
- 解決結果（テクスチャ／回転／背景表示）を Render Job のスナップショットへ渡す
- オフライン描画前に renderer へ設定し、skybox を描く

### 非対象

- 環境マップ生成／変換ツール
- IBL アルゴリズムの変更

## 4. 実装フェーズ

### Phase 1: 共有化

1. 環境解決を 1 つの純粋関数へ切り出す（新規 signals 禁止）
2. preview と offline の両方から呼ぶ
3. 環境レイヤーが無い場合は何も設定しない

### Phase 2: スナップショット

1. 解決結果を Render Job スナップショットに追加（欠損許容）
2. オフライン renderer 初期化時に適用
3. skybox を final target へ描画

### Phase 3: 検証

1. HDRI 背景が PNG 出力に出る
2. 回転が一致する
3. 環境なしで既存出力と一致

## 5. 受入条件

- [ ] オフラインでも環境が効く
- [ ] 回転／可視設定が一致
- [ ] 保存／再読込が往復する
- [ ] フレーム中にテクスチャを再生成しない

## 6. リスク

- オフライン renderer の寿命が短く、環境テクスチャが先に解放される
- D3D12 / Vulkan で skybox の色が異なる

## 7. 見積

Phase 1: 5h / Phase 2: 10–14h / Phase 3: 7h → 合計 22–26h

## 8. 未検証・要確認

- 環境レイヤーが `RenderJob` にどの ID で保持されるか
- `MILESTONE_DESIGN_3D_IBL_SHADOW_ENHANCEMENT_2026-11-13.md` の IBL 契約との境界
