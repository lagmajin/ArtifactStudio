# MILESTONE: SVG インポートの clip/mask/use 対応（#07）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §3-7
**優先度:** 効果 高 / コスト M

## 1. 目的

Illustrator / Figma 由来の SVG に含まれる `clip-path` / `<mask>` / `<use>` を Shape レイヤーへ正しく取り込む。現在は黙って無視され、絵柄が欠ける。

## 2. 現状（静的事実）

- `Artifact/src/Layer/ArtifactShapeLayer.cpp:9004-9009`: コンテナとして `g` / `svg` / `defs` / `symbol` のみを扱う。
- 同 `:9015-9209`: `path` / `rect` / `circle` / `ellipse` / `polygon` / `polyline` / `line` のみを処理。
- `clip-path` / `<mask>` / `<use>` の分岐が存在しない。
- 同 `:9233-9244`: パーサ結果をそのまま追加するだけで、欠落の通知もない。
- `MILESTONE_WEB_EXPORT_SVG_CSS_2026-06-16.md` は書き出し側、`MILESTONE_VECTOR_LAYER_IMPORT_2026-03-25.md` はベクタ取込全般で、clip/mask/use の読込は未計画。

## 3. スコープ

### 対象

- `<defs>` 内の `clipPath` / `mask` / `symbol` の参照解決
- `<use>` のインスタンス展開（再帰上限つき）
- 取りこぼした要素の診断（Problem View 経由、新規シグナル禁止）

### 非対象

- アニメーション付き SVG の時間軸取り込み
- フィルタ効果（`feGaussianBlur` 等）の取り込み
- SVG 書き出し側の改善

## 4. 実装フェーズ

### Phase 1: 参照解決の基盤

1. `<defs>` の id テーブルを事前に構築
2. `clip-path` / `mask` 属性の参照を解決する純粋関数を追加
3. 未解決参照は既定で「無視＋診断」とし、クラッシュしない

### Phase 2: Shape への変換

1. クリップ／マスクを既存のマスク契約へ変換できるか調査
2. 難しい場合は「クリップ領域でパスを分割」する方針を検討
3. `<use>` は再帰上限（例 8）で展開し、循環参照を検出

### Phase 3: 検証

1. 代表 SVG（Figma 書き出し、Illustrator 書き出し）の取り込み比較
2. 欠落要素が 0 件であること、診断が出ること

## 5. 受入条件

- [ ] `clip-path` 付き SVG の見た目が元と一致する
- [ ] `<mask>` の半透明が保持される
- [ ] `<use>` の参照先が展開される
- [ ] 未対応要素は診断として報告され、黙って消えない
- [ ] 再帰／循環でハングしない

## 6. リスク

- Shape レイヤーのマスク契約が SVG のマスク意味論と一致しない可能性
- 既存のパス描画を変えると、既存 SVG の見た目が回帰する

## 7. 見積

Phase 1: 6h / Phase 2: 16–24h / Phase 3: 6–8h → 合計 28–38h

## 8. 未検証・要確認

- 既存の Shape マスク API が複数パスの合成に対応しているか
- `<use>` の style 継承をどこまで再現するか
