# MILESTONE: マルチチャンネル／Deep Beauty への最終効果（VPO06）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/VP_OFFLINE_RENDER_NEW_IDEAS_2026-11-29.md` §2.2
**優先度:** 効果 高 / コスト M

## 1. 目的

Deep EXR／マルチチャンネル出力の Beauty AOV にも、通常 PNG と同じ最終エフェクトと AA を適用する。現在はチャンネル出力側で黙ってスキップされる。

## 2. 現状（静的事実）

- `Artifact/src/Render/ArtifactRenderQueueService.cpp:8642-8644`: `requiresChannels` のとき FXAA をスキップ。
- 同 `:8686-8689`: チャンネルを直接 readback。
- 同 `:8736-8752`: `applyCompositionFinalEffectsToBuffer/Image()` を非チャンネル側の `else` だけで呼ぶ。
- ヘルパは `Artifact/src/Render/ArtifactCompositionViewDrawing.cpp:1946,1960` に存在。
- `Artifact/src/Render/ArtifactFinalPostProcess.cpp:123-138`: LUT stack の検証はあるが、`updateFromEffectStack()` の呼び出し箇所ゼロ。
- `MILESTONE_CINEMATIC_LOOKS_RND_2026-11-16.md:50` は欠落を記録するだけで実装段階が無い。

## 3. スコープ

### 対象

- Beauty AOV を通常 finalize と同じポストチェーンへ通す
- チャンネル／Deep 書き出しでも FXAA を選択可能に
- `ArtifactFinalPostProcess::updateFromEffectStack()` を描画経路へ接続
- 補助 AOV（normal / depth / cryptomatte）は無加工のまま維持

### 非対象

- AOV の種類追加
- 新しい LUT アルゴリズム

## 4. 実装フェーズ

### Phase 1: 適用順の確定

1. Beauty と他 AOV のどれをポスト対象にするかを 1 か所で定義
2. 既存 finalize と同じ順序で適用する経路を作る
3. AOV は元のまま書き出すことをテストで固定

### Phase 2: 接続

1. `requiresChannels` 分岐を再構成し、Beauty だけを共通ポストへ渡す
2. `updateFromEffectStack()` に実際の stack を渡す
3. Deep のサンプル構造を壊さないことを確認

### Phase 3: 検証

1. PNG と Deep Beauty が同じ grade／AA になる
2. depth / normal AOV が変わらない
3. D3D12 / Vulkan で一致（許容差付き）

## 5. 受入条件

- [ ] Beauty AOV に最終効果が入る
- [ ] 補助 AOV が無加工
- [ ] 通常 PNG 出力が回帰しない
- [ ] フレーム中に大きなバッファを複製しない

## 6. リスク

- Deep はサンプル単位のデータなので、ピクセル単位ポストを誤ると構造が壊れる
- FXAA をかけると AOV のエッジと Beauty が不一致になる

## 7. 見積

Phase 1: 4h / Phase 2: 12–16h / Phase 3: 8h → 合計 24–28h

## 8. 未検証・要確認

- Deep EXR の Beauty がポスト前にどのバッファに格納されるか
- `ArtifactFinalPostProcess` の LUT stack が Deep と互換か
