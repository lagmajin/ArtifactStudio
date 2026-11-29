# MILESTONE: 深度連動フラッシュ／ストロボフィル（#18）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計・評価計画のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §3-18
**優先度:** 効果 中 / コスト L

## 1. 目的

被写体から前方へ光が当たるフラッシュ演出を、深度と露出に応じて制御できるようにする。GlowLab で検証済みの結果を製品エフェクトへ昇格させる。

## 2. 現状（静的事実）

- `experiments/GlowLab/README.md:83-103`: `flash_fill_lab` / `flash_video_lab` / `flash_video_preview.py`、JSON プリセット受け渡し、進行 front と距離減衰の独立調整。
- `experiments/GlowLab/RESEARCH_NOTES.md:543-557`: 60 フレーム・ネイティブ解像度の fill 指標、Depth Anything V2 による被写体優先フラッシュ。
- 製品側 `ArtifactCore/include/ImageProcessing/StrobeLight.ixx:11-27`: 時間的な ON/OFF のみで深度連動なし。
- `Artifact/include/Effects/ArtifactCreativeEffects.ixx:21-262`: Flash に相当するエフェクト登録なし。
- `MILESTONE_ATMOSPHERIC_GLOW_BLUR_RD_2026-11-12.md:37` は別文脈の観測、`MILESTONE_LAYER_EFFECT_ENVELOPE_2026-06-19.md:224` は既存エフェクトのプリセット名のみ。

## 3. スコープ

### 対象

- Depth Source（Scene3D / ExternalMap）と進行 front の制御
- 露出減衰、ハイライトレスポンス、クリッピング上限
- 既存 Creative Effects の登録経路への追加
- 画像評価計画（§6）

### 非対象

- 深度推定モデルそのもの（`MILESTONE_DEPTH_MAP_AI_RD_2026-11-16.md` の範囲）
- 新しい大気散乱アルゴリズム

## 4. 実装フェーズ

### Phase 0: 評価計画の固定

1. `docs/technical/IMAGE_EFFECT_RND_EVALUATION_RULES.md` に従い、比較対象・素材・画像条件・閾値を明示
2. 閾値は候補比較前に確定（GlowLab の指標をそのまま合否に使わない）

### Phase 1: エフェクト登録と CPU 経路

1. Creative Effects へ Flash を登録
2. パラメータを既存エフェクト基盤で保存／再読込
3. 中立設定で no-op

### Phase 2: GPU 経路と深度接続

1. 深度 SRV をComposition/ポストへ渡す（必要なら Depth-Linked Effects の契約を再利用）
2. front arrival と距離減衰をパラメータ化
3. HDR のクリッピングを回避

## 5. 受入条件

- [ ] 深度が無いとき no-op
- [ ] 深度ステップ fixture で期待どおりの輝度
- [ ] 高輝度で白飛びしない
- [ ] 時間方向にフリッカーがない
- [ ] 画像評価の必須項目が実施済み、または未検証として明記

## 6. 画像評価計画（実装前に固定）

| 項目 | 内容 |
|---|---|
| 比較対象 | 効果 OFF、GlowLab 出力、解析的 ground truth（合成 fixture のみ） |
| 素材 | depth_steps / occlusion_edge / hdr_light / text_over_depth。出所・hash を manifest に記録 |
| 条件 | 1920x1080、linear HDR、表示変換固定、D3D12 / Vulkan、48 フレーム |
| ゲート | 深度→輝度の誤差 1/255、境界 halo は事前登録値、alpha 差 2/255、静止フレーム差 0 |

数値は fixture 取得後に確定し、確定日と根拠を記録する。

## 7. リスク

- GlowLab の呈示は「研究出力」であり、製品の合格基準ではない（`RESEARCH_NOTES.md` の数値をそのまま使わない）
- 深度の値域が経路ごとに異なる（Scene3D は view深度、ExternalMap は 0–1）
- ホットパスで深度マップを毎フレーム生成しない

## 8. 見積

Phase 0: 6h / Phase 1: 10–14h / Phase 2: 18–26h → 合計 34–46h

## 9. 未検証・要確認

- `StrobeLight.ixx` を拡張するか、新規エフェクトとして独立させるか
- Depth-Linked Effects（`MILESTONE_DEPTH_LINKED_EFFECTS_2026-11-28.md`）との契約共有範囲
