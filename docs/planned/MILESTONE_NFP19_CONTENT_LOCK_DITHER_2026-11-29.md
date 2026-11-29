# MILESTONE: 動きに追従するディザ位相（content-lock）（#19）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計・評価計画のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §3-19
**優先度:** 効果 中 / コスト M

## 1. 目的

動く映像でもディザの模様が地面に張り付かず、コンテンツと一緒に動くようにする。画面固定位相による「模様の這い回り」を解消する。

## 2. 現状（静的事実）

- `experiments/PencilPrintLab/rd10_continuous_threshold.py:56-75`: content-lock の整列 MAE `0.00000000`、screen-lock は `0.125〜0.148`（`docs/analysis/INSIGHT_ARCHIVE_2026-11-20.md:7-12` も補正済み参照値を記録）。
- `IMAGE_RND_PRIORITY_PORTFOLIO_2026-11-16.md:43`: 整数移動 fixture で content-locked Bayer の MAE 0、screen-locked 約 0.0285〜0.0290。ただし「見た目の優劣や製品契約の承認ではない」と明記。
- 製品側 `Artifact/src/Effects/Dithering/DitheringEffect.cpp:58-59`: `dtid.xy` 由来の画面位相固定。
- `Artifact/include/Effects/Dithering/DitheringEffect.ixx:30-33,46-47`: algorithm / colorCount / amount / patternScale のみで lock 設定なし。

## 3. スコープ

### 対象

- `LockMode`（Screen / Content）とアンカー（レイヤー原点／指定点）のプロパティ追加
- 整数／サブピクセル移動の両方での位相追従
- 保存／再読込の往復

### 非対象

- ディザアルゴリズムそのものの変更（Bayer / Floyd–Steinberg の追加は既存範囲）
- 時間方向の Blue Noise 導入

## 4. 実装フェーズ

### Phase 0: 評価計画の固定

1. 整数移動・サブピクセル移動・回転の fixture を用意
2. 「偽陽性」を避けるため、 MAE ではなく目視 crop も必須にする
3. 閾値を候補比較前に確定

### Phase 1: プロパティと位相計算

1. `LockMode` とアンカーを追加
2. シェーダの位相入力を `dtid.xy` からアンカー基準座標へ切替
3. `Screen` モードは現状と完全同一

### Phase 2: 検証

1. 整数移動で模様がコンテンツに追従する
2. サブピクセル移動で許容範囲内
3. 静止画で従来と同じ出力

## 5. 受入条件

- [ ] `Screen` モードで既存出力が変わらない
- [ ] `Content` モードで整数移動の整列 MAE が 0
- [ ] 高コントラスト境界でチラツキが増えない
- [ ] ホットパスで追加確保がない

## 6. 画像評価計画（実装前に固定）

| 項目 | 内容 |
|---|---|
| 比較対象 | 現行 screen-lock baseline、content-lock 候補、理論座標 |
| 素材 | 格子／文字／高コントラスト境界／半透明。出所・hash を記録 |
| 条件 | 1920x1080、sRGB/linear 両方、整数移動と 0.25px 移動、D3D12/Vulkan |
| ゲート | 整列 MAE 0（整数）、サブピクセルは事前登録値、静止時フレーム差 0、目視 crop 必須 |

## 7. リスク

- 既存の MAE 値は座標位相の挙動であり、知覚品質の証明ではない
- アンカーが動くレイヤーで位相が跳ねる

## 8. 見積

Phase 0: 5h / Phase 1: 6–8h / Phase 2: 4h → 合計 15–17h

## 9. 未検証・要確認

- レイヤー座標系からシェーダの位相座標への変換を 1 か所で定義できるか
- `IMAGE_EFFECT_RND_EVALUATION_RULES.md` の必須項目のうち「時間安定性」の適用手順
