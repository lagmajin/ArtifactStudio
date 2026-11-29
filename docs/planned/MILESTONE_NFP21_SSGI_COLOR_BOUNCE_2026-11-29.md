# MILESTONE: SSGI の albedo/emission を使用した色付き間接光（#21）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §2.2
**優先度:** 効果 高 / コスト L

## 1. 目的

現在 AO マスクしか返していない SSGI に、既にバインド済みの albedo / emission SRV を実際にサンプリングさせ、色付きの間接光（bounced light）を得る。

## 2. 現状（静的事実）

- `Artifact/include/Render/ArtifactRenderLayerPipeline.ixx:28-45`: `GlobalIlluminationInputs::albedo` と `::emission` を宣言。
- `Artifact/src/Render/ArtifactRenderLayerPipeline.cpp:3081-3084`: 両 SRV を実際に埋める（`emissionSRV()` は `:3084`）。
- 同 `:3151-3157`: シェーダ変数として `g_Depth` / `g_Normal` / `g_Albedo` / `g_Output` のみを登録。
- 埋め込みシェーダ `:203-206`: `g_Albedo` を宣言するがサンプリングせず、emission 入力は存在しない。
- 同 `:269-271`: `float4(ao, ao, ao, 1.0)` のみを書き出す。
- `MILESTONE_GI_POINTWISE_FOUNDATION_2026-07-17.md:7,9,65` は基盤と部分実装を記録するが、albedo/emission の消費は提案していない。

## 3. スコープ

### 対象

- SSGI compute シェーダでの albedo / emission サンプリング
- AO と colored bounce の合成方法（乗算／加算の契約）
- 既存 `GlobalIlluminationInputs` の契約維持

### 非対象

- depth pyramid / bilateral denoise の新規実装
- DDGI / probe 系の GI
- PBR lighting への最終合成（`MILESTONE_GI_POINTWISE_FOUNDATION_2026-07-17.md` の範囲）

## 4. 実装フェーズ

### Phase 1: シェーダ入力の確定

1. `g_Emission` をシェーダ変数として登録
2. `g_Albedo` のサンプリング座標と mip 選択を確立
3. 両 SRV が null のときの no-op 契約を明文化

### Phase 2: 色付きバウンスの実装

1. AO に albedo tint を乗算する最小経路を実装
2. emission からの加算項を追加（強度パラメータで 0 に設定可能）
3. 出力を `float4(color, ao)` に変更しても既存消费者が壊れないか確認

### Phase 3: 検証

1. 赤い壁の隣に白い球を置いた synthetic fixture で赤みが出ること
2. emission=0 / albedo=白 で従来の AO と一致すること
3. D3D12 / Vulkan で一致（許容差付き）

## 5. 受入条件

- [ ] albedo / emission が実際にサンプリングされる
- [ ] 中立設定で既存 AO 出力と一致する
- [ ] HDR 値が 0–1 に丸められない
- [ ] フレーム中のテクスチャ再確保がない

## 6. リスク

- 既存の消费者が alpha を AO として読んでいるため、出力形式変更で回帰する
- colored bounce と直接光が二重に加算され、過曝になる

## 7. 見積

Phase 1: 5h / Phase 2: 18–26h / Phase 3: 8h → 合計 31–39h

## 8. 未検証・要確認

- `GlobalIlluminationInputs` の albedo / emission がどの AOV から供給されるか
- 既存の SSGI 出力を読む箇所（preview / render queue）の全数
