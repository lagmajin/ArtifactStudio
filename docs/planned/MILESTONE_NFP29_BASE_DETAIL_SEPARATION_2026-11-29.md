# MILESTONE: Base/Detail 分離による質感と色調の独立編集（#29）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計・評価計画のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §2.2
**優先度:** 効果 中 / コスト M

## 1. 目的

静止画を低周波の base（色・トーン）と高周波の detail（質感）へ分離し、それぞれを独立して補正できるようにする。

## 2. 現状（静的事実）

- `experiments/MaterialSeparationLab/README.md:4,47-57`: 5 つの分離候補、premultiplied / alpha-division の provenance 修正、RD0（fixture 11・baseline 30）と RD1（候補 5）まで実施。**gate 未設定・人手レビュー未実施・製品経路未実施**。
- `Insight.md:1032-1037`: 200 の RD1 出力、中立再構成誤差 ≤6e-8。製品コード／UI 未実施と明記。
- `Artifact/include/Effects/Sharpen/SharpenEffect.ixx:18-22`: amount / sigma / threshold による増幅のみ。
- `ArtifactCore/include/ImageProcessing/StructureTensor.ixx:9-24`: 方向／コヒーレンスのみで 2 層分解 API は無い。
- `MILESTONE_NEW_IMAGE_RND_IDEAS_2026-11-16.md:48-53` は候補段階で「製品実装の優先判断ではない」と明記。

## 3. スコープ

### 対象

- 分離 API（コールドパス、premultiplied 契約を明文化）
- base / detail の 2 出力をエフェクトとして公開
- 再構成時に元画像へ中立（誤差許容内）で戻ること

### 非対象

- 既存 Sharpen / Blur のアルゴリズム変更
- 人手による候補順位付けの代行（gate 設定はユーザー判断が必要）

## 4. 実装フェーズ

### Phase 0: 評価計画の固定（必須）

1. `docs/technical/IMAGE_EFFECT_RND_EVALUATION_RULES.md` に従い、比較対象・fixture・閾値・判定者を先に固定
2. 現状 README の「gate 未設定」を解消しない限り、候補選択を製品判断に使わない

### Phase 1: Core API

1. 分離／再構成を 1 組の純粋関数として追加（コールドパス）
2. premultiplied alpha の入出力をテストで固定
3. 中立再構成誤差を fixture で確認

### Phase 2: エフェクト化

1. 既存エフェクト基盤で base / detail のゲインを公開
2. 保存／再読込の往復
3. プレビューで再構成結果が中立であること

## 5. 受入条件

- [ ] 評価計画が候補比較前に固定されている
- [ ] 中立再構成が許容誤差内
- [ ] premultiplied alpha が破綻しない
- [ ] ホットパスで分離処理を走らせない

## 6. 画像評価計画（実装前に固定）

| 項目 | 内容 |
|---|---|
| 比較対象 | 元画像（identity）、5 候補、合成 ground truth（fixture のみ） |
| 素材 | 高周波繰り返し、半透明境界、HDR ハイライト、文字。出所・hash を記録 |
| 条件 | 1920x1080、linear、表示変換固定、alpha は black/white/checker の 3 背景 |
| ゲート | 中立再構成 MAE、境界 alpha 差、HDR クリップ率を fixture ごとに事前登録 |

## 7. リスク

- R&D の数値（≤6e-8）をそのまま製品 gate に使うと、知覚品質を無視した判定になる
- 分離 API をホットパスへ入れると重い

## 8. 見積

Phase 0: 6h / Phase 1: 10–14h / Phase 2: 10–16h → 合計 26–36h（gate 確定前は着手不可）
