# MILESTONE: シーンライトのオフライン伝播（VPO08）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/VP_OFFLINE_RENDER_NEW_IDEAS_2026-11-29.md` §2.2
**優先度:** 効果 高 / コスト M

## 1. 目的

VP で見ているライト／シャドウの設定を最終レンダリングにも渡す。現在はオフライン側で `setSceneLights()` が呼ばれず、仮想ライトのフォールバックで描かれる。

## 2. 現状（静的事実）

- `Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerFrameExecution.cpp:1542`: `renderer_->setSceneLights(rendererSceneLights)` を呼ぶ。
- 同 `:1577-1603`: shadow caster を選択。
- `Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerLayerDrawing.cpp:1644-1669`: レイヤーごとのフィルタライトを適用。
- `Artifact/src/Render/ArtifactRenderQueueService.cpp`: `setSceneLights()` の呼び出しゼロ。`ArtifactLightLayer` は `:3886,7849,8445` で software / fog 用に選ばれるだけ。
- Setter/consumer は `Artifact/src/Render/ArtifactIRenderer.cpp:6855,2864-2868` に存在。

## 3. スコープ

### 対象

- ライト解決と影 caster 選択を preview / offline で共有
- Render Job スナップショットへのライト情報追加（欠損許容）
- オフライン renderer への設定と shadow map の準備

### 非対象

- 新しいライト種別／影アルゴリズム
- fog の post 処理（`MILESTONE_DEPTH_LINKED_EFFECTS_2026-11-28.md` の範囲）

## 4. 実装フェーズ

### Phase 1: 共有化

1. `rendererSceneLights` 構築を純粋関数へ抽出
2. preview / offline から同じ関数を呼ぶ
3. ライト 0 個のときは従来の仮想ライト挙動を維持

### Phase 2: オフライン適用

1. job スナップショットへライト配列と caster を追加
2. renderer 生成後に setter を呼ぶ
3. shadow map のライフサイクルをフレーム境界で管理

### Phase 3: 検証

1. 同じライト設定で preview と final が近い
2. ライトを消すと既定ライトに戻る
3. D3D12 / Vulkan で影の有無が一致

## 5. 受入条件

- [ ] `setSceneLights()` がオフラインから呼ばれる
- [ ] 影 caster が伝播する
- [ ] ライトなしで回帰しない
- [ ] フレーム中にライト配列を再確保しない

## 6. リスク

- ライト参照がコンポジションの寿命に依存し、オフラインでダングリングになる
- shadow map の解像度が preview と異なり、品質がズレる

## 7. 見積

Phase 1: 6h / Phase 2: 12–16h / Phase 3: 8h → 合計 26–30h

## 8. 未検証・要確認

- `ArtifactLightLayer` と `rendererSceneLights` の型差
- オフラインで shadow map を事前準備する既存 API の有無
