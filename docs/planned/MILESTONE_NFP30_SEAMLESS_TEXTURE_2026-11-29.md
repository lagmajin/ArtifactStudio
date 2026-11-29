# MILESTONE: 写真からシームレステクスチャ生成（#30）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計・評価計画のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §2.2
**優先度:** 効果 中 / コスト M

## 1. 目的

1 枚の静止画から継ぎ目のないタイル画像を作り、マテリアル／3D のアセットとして使えるようにする。

## 2. 現状（静的事実）

- `experiments/SeamlessTextureLab/README.md:4,40-48`: mirror / min-cost quilt / periodic-torus の 3 候補、premultiplied linear 契約、縫い目指標を整備。RD0（fixture 10・素の反復 baseline）と RD1（候補 3）まで。**gate 未設定・人手レビュー未実施・製品経路未実施**。
- `ArtifactCore/include/ImageProcessing/ProceduralTexture.ixx:109-118`: `seamless=true` は合成ノイズにのみ適用で、入力画像をタイリングする API は無い。
- `MILESTONE_NEW_IMAGE_RND_IDEAS_2026-11-16.md:4,52` は候補 17 として掲載するが「Status Not Started・製品承認ではない」。
- `docs/analysis/MINOR_FORMAT_IMPORT_EXPORT_AUDIT_2026-11-20.md` は形式経路のみで、画像生成は扱わない。

## 3. スコープ

### 対象

- タイリング生成 API（コールドパス、premultiplied linear）
- 既存アセット取り込み経路への「シームレス化」操作
- 縫い目指標を評価計画として先に固定

### 非対象

- 新しいデコーダ／エンコーダ
- 3D マテリアルシステムの変更

## 4. 実装フェーズ

### Phase 0: 評価計画の固定（必須）

1. gate（縫い目の許容差、目視条件）を候補比較前に確定
2. 現状 README の「gate 未設定」を解消しない限り、候補選択を製品判断に使わない

### Phase 1: Core API

1. 3 候補を 1 つの API のモードとして実装（コールドパス）
2. 入出力を premultiplied linear に統一
3. fixture で縫い目指標を計測

### Phase 2: UI

1. 既存アセットのコンテキスト操作から実行
2. 生成結果を新規アセットとして登録
3. 保存／再読込でアセットが残る

## 5. 受入条件

- [ ] 評価計画が比較前に固定されている
- [ ] 3 モードが選択できる
- [ ] タイル継ぎ目が gate 内
- [ ] premultiplied alpha が破綻しない
- [ ] ホットパスで生成処理を走らせない

## 6. 画像評価計画（実装前に固定）

| 項目 | 内容 |
|---|---|
| 比較対象 | 素の反復 baseline、3 候補、目視 gate |
| 素材 | テクスチャ / 写真 / 高コントラスト境界 / 半透明。出所・hash を記録 |
| 条件 | 512x512 タイル、linear、2x2 反復表示、3 背景 |
| ゲート | 境界列の輝度差、目視 crop（全体＋境界）を事前登録 |

## 7. リスク

- R&D の記述的測定を合格基準に転用できない
- 生成画像がアセットとして自動登録され、意図しない容量を消費する

## 8. 見積

Phase 0: 5h / Phase 1: 10–14h / Phase 2: 6–10h → 合計 21–29h（gate 確定前は着手不可）
