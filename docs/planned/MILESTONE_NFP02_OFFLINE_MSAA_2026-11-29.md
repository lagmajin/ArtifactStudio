# MILESTONE: 最終レンダーへの MSAA 4x 配線（#02）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §3-2
**優先度:** 効果 高 / コスト M

## 1. 目的

`MSAA 4x` 設定をプレビューだけでなく最終書き出しにも反映し、プレビューと出力の見た目を一致させる。

## 2. 現状（静的事実）

- `Artifact/include/Render/ArtifactIRenderer.ixx:794-800`: MSAA オフスクリーン color/depth 生成と `resolveOffscreenMultisampleTexture()` が公開済み。
- `Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerGpuResources.cpp:596-598`: プレビュー slot にのみ MSAA ターゲットを確保。
- `Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerFrameExecution.cpp:4245-4254`: `antiAliasingMode == 2` で 3D レイヤー描画時に MSAA を使用。
- `Artifact/src/Render/ArtifactRenderQueueService.cpp:8506-8511`: シングルサンプルの sprite 描画。ファイル内に MSAA / OffscreenMultisample の使用なし。

## 3. スコープ

### 対象

- Render Queue 用の MSAA カラー／深度ターゲット確保と resolve
- `antiAliasingMode == 2` の書き出し分岐
- 3D レイヤーと 2D レイヤーが混在するコンポジション

### 非対象

- MSAA サンプル数の UI 拡張（固定 4x）
- FXAA との同時適用の意味論確定（#01 と合わせて別途設計）
- アップスケール系パス

## 4. 実装フェーズ

### Phase 1: 契約整理

1. プレビューの MSAA ターゲット生成／resolve を呼び出し側から追跡し、必須手順を表にする
2. Render Queue で同じ手順を再現できるか確認

### Phase 2: オフライン経路

1. Render Queue の finalize 前に MSAA RTV を用意
2. 3D 描画を MSAA ターゲットへ、resolve 結果を既存 finalize 入力へ渡す
3. リソースはシーン変更時のみ再確保（フレーム中は再做しない）

### Phase 3: 検証

1. `antiAliasingMode = 0/2` のプレビュー／最終出力比較
2. 3D + 2D 混在、半透明、深度を使うエフェクトの回帰

## 5. 受入条件

- [ ] `MSAA 4x` の最終出力がプレビューと同等のエッジ品質
- [ ] `antiAliasingMode = 0` が従来どおり
- [ ] resolve 後の depth が既存ポストエフェクトへ正しく渡る
- [ ] D3D12 / Vulkan で同一画像（許容差付き）
- [ ] フレーム中の RT 再生成がない

## 6. リスク

- MSAA resolve で depth を捨てると DOF / fog の入力が壊れる
- 既存の共有 depth attachment 契約とサンプル数が食い違う可能性

## 7. 見積

Phase 1: 3h / Phase 2: 12–18h / Phase 3: 6–8h → 合計 21–29h

## 8. 未検証・要確認

- `MILESTONE_DOF_PROFESSIONAL_EFFECT_RND_2026-11-10.md:147,154` の「MSAA resolve 契約未検証」を解消する必要がある
- 2D レイヤーのみのときに MSAA ターゲットを作る価値があるか
