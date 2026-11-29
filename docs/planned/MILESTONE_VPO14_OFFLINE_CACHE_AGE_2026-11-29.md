# MILESTONE: オフライン GPU キャッシュの経年退休（VPO14）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/VP_OFFLINE_RENDER_NEW_IDEAS_2026-11-29.md` §2.4
**優先度:** 効果 高 / コスト S

## 1. 目的

プレビューと同じ「N フレーム古いリソースを退休させる」ポリシーをオフラインレンダリングにも適用し、長いジョブでの VRAM 増加と eviction 判断の差をなくす。

## 2. 現状（静的事実）

- `Artifact/src/Widgets/Render/ArtifactCompositionRenderController.cpp:1480-1492`: preview は `setResourceExpirationFrames(600)` と 1 フレームあたり 8 件の eviction を設定。
- `Artifact/src/Render/ArtifactRenderQueueService.cpp:4350-4352`（worker 別キャッシュ）と `:5267-5268`（単一フレーム）は `setDevice()` のみ。
- `Artifact/include/Render/GPUTextureCacheManager.ixx:253`: 既定 `resourceExpirationFrames_ = 0`（経年退休なし）。
- `Artifact/src/Render/GPUTextureCacheManager.cpp:739-760`: 退休はこの設定で動く。
- オフラインは `beginFrame()` を `:7681` で呼ぶが、予算ポリシーは未適用。
- 関連ドキュメントの grep は 0 件（NFP01/02/05 は AA／sampler の話）。

## 3. スコープ

### 対象

- オフライン Render Job 起動時にプレビューと同じ退休設定を適用
- 設定値を 1 か所の共通定数／ジョブ設定から取得
- 退休による再アップロードがフレーム境界で起きることを確認

### 非対象

- キャッシュ階層そのものの再設計（`MILESTONE_HIERARCHICAL_CACHE_SYSTEM_2026-07-21.md`）
- 预算バイト数の変更

## 4. 実装フェーズ

### Phase 1: 共通設定

1. 退休フレーム数と eviction 上限を 1 か所で定義
2. preview と offline の両初期化から参照
3. ジョブ設定で上書き可能にする（既定は preview と同じ）

### Phase 2: 適用

1. worker 別／単一フレームの両キャッシュへ設定
2. `beginFrame()` 後に退休が走ることを確認
3. `endFrame()` で eviction がフレーム中に起きないようにする

### Phase 3: 検証

1. 1000 フレーム描画で VRAM が増え続けない
2. preview と offline の hit/miss 傾向が近い
3. 通常在庫の描画時間が悪化しない

## 5. 受入条件

- [ ] オフラインでも退休が有効
- [ ] フレーム中に再確保が起きない
- [ ] 既定値で preview と同じ
- [ ] 設定が保存／再読込される

## 6. リスク

- 退休が早すぎると毎フレーム再アップロードで遅くなる
- worker 別キャッシュでフレーム番号が共有されない

## 7. 見積

Phase 1: 2h / Phase 2: 3h / Phase 3: 3h → 合計 8h

## 8. 未検証・要確認

- オフラインの `beginFrame()` に渡すフレーム番号が通し番号か
- worker 数が多いときの eviction 合計上限
