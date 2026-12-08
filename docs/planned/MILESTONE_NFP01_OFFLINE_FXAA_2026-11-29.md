# MILESTONE: 最終レンダーへの FXAA 配線（#01）

**最終更新:** 2026-12-08
**ステータス:** 実装済み（2026-12-08 に実コードで確認。実装日は不明）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §3-1
**優先度:** 効果 高 / コスト S

## 1. 目的

プレビューで選択したアンチエイリアス設定（FXAA）を、最終書き出し（Render Queue）でも同じく適用する。現状は設定が書き出しで無視され、出力がプレビューよりジャギーになる。

## 2. 現状（静的事実）

> 2026-12-08 追記: 本項目は既に実装されている。`Artifact/src/Render/ArtifactRenderQueueService.cpp:8744` の `applyExportFxaa`（`compositionAntiAliasingMode() == 1` かつ可視 3D レイヤーあり、マルチチャンネル／Deep 出力時は除外）と、同 `:9621` の FXAA パスが `mainRenderTarget` へ戻す処理が存在する。以下は提案当時の記述として残す。

- `Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerFrameExecution.cpp:4805-4847`: `postPassMask.antiAliasingMode == 1` のとき `prepareFastApproximateAntiAliasing()` / `applyFastApproximateAntiAliasing()` を実行（deferred / immediate 両対応）。
- `Artifact/src/Render/ArtifactRenderQueueService.cpp:8506-8511`: `revealPipeline.tempSRV()` をそのまま `mainRenderTarget` へ描画し、同ファイル内に FXAA 呼び出しが存在しない。

## 3. スコープ

### 対象

- Render Queue の GPU finalize 経路へ FXAA prepare/apply を挿入
- プレビューと同一の `antiAliasingMode` 判定を共有化（判定ロジックの二重実装を避ける）
- D3D12 / Vulkan の両バックエンド

### 非対象

- FXAA 自体のアルゴリズム変更
- MSAA 4x の書き出し対応（#02 で扱う）
- FSR / アップスケール（`MILESTONE_FSR1_SPATIAL_UPSCALE_RD_2026-11-17.md` の範囲）

## 4. 実装フェーズ

### Phase 1: 判定の共通化

1. `antiAliasingMode == 1` の判定を 1 か所のヘルパへ切り出す
2. プレビュー／Render Queue の両方から利用する
3. 既存プレビュー出力が変わらないことを画像差分で確認

### Phase 2: Render Queue への挿入

1. finalize 後の SRV を FXAA 入力、出力を `mainRenderTarget` へ接続
2. 一時リソースはフレーム外で事前確保し、ホットパスで再確保しない
3. deferred 記録に対応（コマンド記録順をプレビューと揃える）

### Phase 3: 検証

1. 同一コンポジションのプレビュー／書き出し画像を比較
2. `antiAliasingMode = 0/1/2` の 3 通りで回帰確認

## 5. 受入条件

- [ ] `antiAliasingMode == 1` の最終出力に FXAA が効いている
- [ ] `antiAliasingMode == 0` の出力が従来どおり
- [ ] プレビューと最終出力のエッジが許容差内で一致
- [ ] D3D12 / Vulkan で同一結果
- [ ] フレーム中のテクスチャ再生成・大容量確保がない

## 6. リスク

- Render Queue の finalize が RTV を直接使うため、FXAA の中間 SRV の寿命とリソース遷移を誤ると黒画面になる
- deferred 記録では prepare/apply の順序がずれても例外にならず、画像だけが壊れる

## 7. 見積

Phase 1: 2h / Phase 2: 4–6h / Phase 3: 3–4h → 合計 9–12h

## 8. 未検証・要確認

- Render Queue の finalize が使用する `mainRenderTarget` の SRV 作成オプション
- deferred 経路と immediate 経路で同じ FXAA PSO を共有できるか
