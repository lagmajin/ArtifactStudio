# MILESTONE: レイヤーサーフェス key の共通化（VPO15）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/VP_OFFLINE_RENDER_NEW_IDEAS_2026-11-29.md` §2.4
**優先度:** 効果 高 / コスト M

## 1. 目的

プレビューとオフラインで別々に作っているレイヤーサーフェス cache key を 1 つに統合し、古いサーフェスの誤再利用／有効サーフェスの無駄な再生成を防ぐ。

## 2. 現状（静的事実）

- プレビュー `Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerLayerDrawing.cpp:570-627`: key に `|generation=%1`（`:601`）と `timeRemapFrameBlendAmount`（`:618-619,625`）を含む。
- オフライン `Artifact/src/Render/ArtifactCompositionViewDrawing.cpp:1128-1176`: `generation` が無く、`sourceTime` 節（`:1169-1176`）に blend 量が無い。
- 両者は同じ `QHash<QString, LayerSurfaceCacheEntry>` に対して別々の `buildLayerSurfaceCacheKey()` を使う（preview `:1772`、offline `:2214/2606/3343`）。
- `MILESTONE_COMPOSITION_LAYER_SURFACE_CACHE_TEST_2026-10-16.md` は preview の opt-in テスト、`MILESTONE_TGFX_INSPIRED_RENDER_REUSE_2026-09-22.md` は再利用判定で、key の共通化は未計画。

## 3. スコープ

### 対象

- 1 つの `buildLayerSurfaceCacheKey()` を exported 関数へ集約
- `generation` / mask revision / timeRemapFrameBlendAmount を両経路で含める
- 旧 key 形式との互換（再生成して正しくなること）

### 非対象

- cache の格納先／容量の変更
- レイヤー描画そのものの最適化

## 4. 実装フェーズ

### Phase 1: 差分の確定

1. 2 つの key builder を並べて比較表を作る
2. 欠けている項目を列挙（generation, blend amount, mask revision 等）
3. 含めるべき項目の順序を固定

### Phase 2: 共通化

1. exported な key 関数を 1 つ用意
2. preview / offline の両方から呼ぶ
3. 旧 key で作られた entry は再利用せず再生成

### Phase 3: 検証

1. generation 変更で cache が無効化される
2. remap blend 変更で再生成される
3. 画像差分が出ない（同じ key なら同じ絵）

## 5. 受入条件

- [ ] key builder が 1 つになる
- [ ] 両経路で同一の key が作られる
- [ ] ホットパスで文字列を何度も構築しない（事前バッファ）
- [ ] 既存 cache テストが回帰しない

## 6. リスク

- key に項目を増やすと hit rate が下がり、逆に遅くなる
- 文字列 key の結合がフレーム中のアロケーション源になる

## 7. 見積

Phase 1: 3h / Phase 2: 8–12h / Phase 3: 6h → 合計 17–21h

## 8. 未検証・要確認

- `generation` が preview 専用の概念かどうか（offline で何を使うか）
- key を構造体にする選択肢（文字列結合を避けるため）
