# MILESTONE: 最終書き出しのエフェクト品質強制解除（#06）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §3-6
**優先度:** 効果 高 / コスト S

## 1. 目的

最終書き出しで `isInteractive = true` が強制され、エフェクトがプレビュー用の低品質経路を選ぶ問題を直す。出力設定どおりの品質で書き出す。

## 2. 現状（静的事実）

- `Artifact/src/Render/ArtifactCompositionViewDrawing.cpp:962,992`: オフスクリーンコンテキストで `ctx.isInteractive = true` をハードコード。
- 対話側 `Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerRasterEffects.cpp:92`: `interactivePreview` からフラグを導出。
- `Artifact/src/Effects/Blur/GauusianBlur.cpp:265` と `Artifact/src/Effects/Blur/BlurEffect.cpp:200`: このフラグで低品質経路へ分岐。
- `MILESTONE_VIEWPORT_DYNAMIC_RESOLUTION_2026-06-27.md`, `P0_DESIGN_NOTES_2026-09-22.md` はプレビュー側の話で、エフェクト個別の値は対象外。

## 3. スコープ

### 対象

- オフスクリーンコンテキストの `isInteractive` を呼び出し側から渡す
- プレビュー（対話）と最終（非対話）で値を分岐
- フラグ依存の全エフェクトを洗い出し、回帰確認

### 非対象

- 個別エフェクトの品質アルゴリズム変更
- レンダーキュー全体の品質プリセット再設計

## 4. 実装フェーズ

### Phase 1: フラグの渡し込み

1. オフスクリーンコンテキスト生成関数に `isInteractive` 引数を追加
2. デフォルトは `false`（最終書き出し側）とし、既存の呼び出しを明示的に更新

### Phase 2: 呼び出し側の整理

1. 対話プレビューは `true` を渡す
2. Render Queue / サムネイル生成は `false` を渡す
3. サムネイルは用途に応じて `true` のままにするか判断（§8）

### Phase 3: 検証

1. Gaussian Blur / Blur のプレビュー対最終の画質差を確認
2. その他のフラグ依存エフェクトを grep で洗い出し、一覧化

## 5. 受入条件

- [ ] 最終出力で `isInteractive == false` が渡る
- [ ] プレビュー出力が従来どおり
- [ ] ブラー系エフェクトの出力が設定どおりの品質
- [ ] 出力時間がプレビューより遅くなることが許容範囲内

## 6. リスク

- 低品質経路を前提にパフォーマンス予算を組んでいる箇所があると、最終書き出しが遅くなる
- サムネイル生成を `false` にすると、一覧の見た目が変わる

## 7. 見積

Phase 1: 2h / Phase 2: 2–3h / Phase 3: 3h → 合計 7–8h

## 8. 未検証・要確認

- サムネイル／タイムラインプレビューの扱い（中心的には最終出力以外は `true` を維持）
- `isInteractive` を読むエフェクトの全数
