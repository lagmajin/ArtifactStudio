# MILESTONE: オフスクリーン EffectContext へのサンプラー配線（#05）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §3-5
**優先度:** 効果 高 / コスト M

## 1. 目的

時間系エフェクトが最終書き出しでもプレビューと同じフレーム履歴を参照できるようにする。現状はヌルサンプラーが渡され、クラッシュまたは無言の no-op の恐れがある。

## 2. 現状（静的事実）

- `Artifact/src/Render/ArtifactCompositionViewDrawing.cpp:982,1004`: オフスクリーン用コンテキストで `ctx.sampler = nullptr` を設定。
- 同 `:1426,1930`: そのコンテキストを `effect->setContext()` へ渡す。
- `Artifact/src/Effects/Rasterizer/EchoEffect.cpp:77`: `context_.sampler->sampleCurrentLayerFrameRelative(...)` をヌルチェックなしで呼ぶ。
- 実サンプラーは対話経路 `Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerRasterEffects.cpp:143` にのみ存在。
- `MILESTONE_TEMPORAL_EFFECT_HOST_FOR_TIME_DISPLACEMENT_2026-07-01.md` は sampler 導入、`MILESTONE_TEMPORAL_EFFECTS_RD_2026-11-12.md` は契約とテストのみで、オフスクリーン配線は未計画。

## 3. スコープ

### 対象

- オフスクリーンのレイヤー／コンポジション両コンテキストへのサンプラー供給
- `EchoEffect` をはじめとする時間系エフェクトの契約統一
- サンプラーが無い環境での明示的なフォールバック（no-op またはエラー）

### 非対象

- 時間系エフェクトのアルゴリズム変更
- 汎用 `EffectContext` への深度入力追加（別件）

## 4. 実装フェーズ

### Phase 1: 契約の防御

1. `EchoEffect` にヌルチェックを追加し、クラッシュを止める
2. サンプラー未設定時の挙動を列挙値で返す（文字列は UI 側で生成）

### Phase 2: サンプラー配線

1. オフスクリーン描画の呼び出し側から実サンプラーを渡す
2. レイヤーHistory とフレーム番号の整合を確認（#03 と関連）
3. プレビュー／最終で同じ参照フレームになること

### Phase 3: 検証

1. Echo / FrameBlend / TimeWarp を最終書き出ししてプレビューと比較
2. Render Queue 経路でクラッシュしないこと

## 5. 受入条件

- [ ] オフスクリーンで `sampler != nullptr` が渡る
- [ ] ヌル時にクラッシュしない
- [ ] プレビューと最終出力の時間エフェクトが一致する
- [ ] ホットパスで新規アロケーションがない

## 6. リスク

- サンプラーが保持するフレーム履歴の寿命がオフスクリーンでは短い可能性
- 呼び出し側が多数あり、1 箇所の配線漏れで特定経路だけ壊れる

## 7. 見積

Phase 1: 2h / Phase 2: 8–12h / Phase 3: 5–6h → 合計 15–20h

## 8. 未検証・要確認

- `ArtifactCompositionViewDrawing.cpp:982` と `:1004` の 2 コンテキストの呼び出し元を全て洗い出す必要がある
- Render Queue のオフラインフレームで履歴をどう保持するか
