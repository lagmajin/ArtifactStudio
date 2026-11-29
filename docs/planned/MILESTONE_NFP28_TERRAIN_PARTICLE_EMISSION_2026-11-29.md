# MILESTONE: 地形駆動パーティクル放出（#28）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計・評価計画のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §2.2
**優先度:** 効果 中 / コスト M

## 1. 目的

手続き地形の稜線をパーティクルの放出源として使えるようにし、霧／灰／花びらなどの雰囲気を 1 クリックで構成できるようにする。

## 2. 現状（静的事実）

- `tools/ParticleMirPlayground/README.md:5-9,18-28,83-85`: 64 個の ridge Point エミッタ（2D）、3D では `setEmissionTriangles()` による Surface emission、D3D12 / Vulkan の capture 比較まで実施済み。
- `Insight.md:1045-1050`: seed の非相関化で周期的アーティファクトが消えたと記録。
- `Artifact/include/Generator/ArtifactParticleGenerator.ixx:845-887`: プリセットは ash / ember 等で、地形／稜線プリセットは無い。
- `Artifact/src/Layer/ArtifactParticleLayer.cpp:2979-3100`: `loadPreset()` / `availablePresets()` に地形ソースの結びつきが無い。
- `MILESTONE_PROCEDURAL_3D_GENERATORS_MIR_TAO_2026-06-26.md:59` はパーティクルレイヤーを先例として言及するのみ。

## 3. スコープ

### 対象

- 地形レイヤー→パーティクルレイヤーのソース参照（新規シグナル禁止、既存サービス経由）
- ridge / surface の 2 モードと seed 非相関
- プリセット追加と既存プリセットの回帰防止

### 非対象

- 地形生成アルゴリズムの変更
- 流体／Pyro の放出源追加（`MILESTONE_SMOKE_EMITTER_AND_VIEWPORT_INTERACTION_2026-09-27.md` の範囲）

## 4. 実装フェーズ

### Phase 1: ソース契約

1. 地形から稜線点列／三角形列を取得する値型を定義
2. パーティクル放出側がその値型を受け取る API を追加
3. ソースが無い場合は既存エミッタへフォールバック

### Phase 2: UI とプリセット

1. 既存のパーティクル設定にソース選択を追加
2. ridge / surface、seed、密度をプリセット化
3. 保存／再読込でソース参照が復元される

### Phase 3: 検証

1. 稜線に沿って粒子が出る
2. seed 変更で周期模様が消える
3. 地形を動かすと放出源が追従する

## 5. 受入条件

- [ ] 地形をソースに選べる
- [ ] 2 モードが動作する
- [ ] 保存／再読込が往復する
- [ ] フレーム中に地形を再生成しない
- [ ] 既存プリセットが回帰しない

## 6. リスク

- 地形メッシュの座標系とパーティクルレイヤーの座標系が異なる
- 高密度稜線でエミッタ数が増え、 GPU 負荷が跳ねる

## 7. 見積

Phase 1: 8–12h / Phase 2: 8–12h / Phase 3: 6h → 合計 22–30h

## 8. 未検証・要確認

- `ParticleMirPlayground` の capture が製品の単位系でそのまま使えるか
- 地形レイヤーとパーティクルレイヤーの親子関係をどう表現するか
