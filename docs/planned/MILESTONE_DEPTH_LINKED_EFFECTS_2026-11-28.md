# MILESTONE: Depth-Linked Effects（深度連動の演出） (2026-11-28)

**最終更新:** 2026-11-28
**ステータス:** Not Started（設計・評価計画のみ）
**関連:** `docs/planned/MILESTONE_FOG_ATMOSPHERIC_SCATTERING_RD_2026-11-12.md`, `docs/planned/MILESTONE_DOF_PROFESSIONAL_EFFECT_RND_2026-11-10.md`, `docs/planned/MILESTONE_DEPTH_MAP_AI_RD_2026-11-16.md`, `docs/technical/IMAGE_EFFECT_RND_EVALUATION_RULES.md`

## 1. 目的

シーンの深度を「DOF のためだけの内部バッファ」から、**演出に使える共通入力**へ昇格させる。
2.5D では、奥行きに応じた霞み・色調・マット・ブラーがあるだけで立体感が大きく変わる。現状は fog / DOF / depth bokeh が個別経路で、しかも一部は 3D モデルレイヤーや CPU サンプラに依存している。

本マイルストーンは、深度を一貫した契約で取得し、**Depth Fog / Depth Matte / Depth Tint** を安定して使えるようにする。

## 2. 現状（静的事実）

### 2.1 既にあるもの

- カメラ DOF: `ArtifactDepthOfFieldPass`（`Artifact/include/Render/ArtifactDepthOfFieldPass.ixx`）。`ArtifactCompositionRenderController.cpp:46890` 付近で scene color + depth から適用。
- Fog 計算: `ArtifactIRenderer::applySceneLocalFog` / `applyLocalFog` / `applyHeightFog`（`Artifact/include/Render/ArtifactIRenderer.ixx:365-375`, 実装 `ArtifactIRenderer.cpp:6679-6808`）。
- Composition fog 設定: `CompositionLocalFog`（`Artifact/include/Composition/ArtifactAbstractComposition.ixx:58`、getter/setter は `:413-414`）。
- Fog の適用箇所: `ArtifactCompositionRenderController.cpp:46558` 付近、および `ArtifactRenderQueueService.cpp:8261` 付近。
- 深度ブラー: `DepthBokehEffect`（`builtin.depth_bokeh`）が `IEffectFrameSampler::sampleNamedInput("depth", ...)` で深度を取得し、無い場合は輝度フォールバック（`Artifact/src/Effects/Blur/ApertureShapeBlurEffect.cpp:225-260`）。
- Scene depth SRV: `liveDepthShaderResourceView()`、`previewRenderSlot.depthTargetView` の SRV 化などが既存。
- 2.5D レイヤー局所の深度（`layer.2_5d.*`）と DOF 近似。

### 2.2 足りないもの

- **Composition スコープの深度入力契約がない。** `makeCompositionEffectContext()` は `ctx.sampler = nullptr` を設定しており（`Artifact/src/Render/ArtifactCompositionViewDrawing.cpp`）、Composition Effect は深度をサンプルできない。
- **Composition Effect は CPU ラスタライザ経路が主。** `applyCompositionFinalEffectsToBufferWithEffects()` は `EffectPipelineStage::Rasterizer` のみを `applyToCpuSurface()` で処理する。GPU depth を直接読む経路がない。
- **Fog は 3D モデルレイヤーにアンカーされる。** `ArtifactRenderQueueService.cpp:7638` の `fogModel` は `Artifact3DLayer` を選ぶ実装で、2.5D カードだけのシーンでは発火しない可能性が高い（要確認）。
- **Depth Matte / Depth Tint に相当する効果がない。**
- 深度の値域・near/far の解釈が経路ごとに異なる（DepthMapLab でも near 値の解釈が未確定と記録されている）。

## 3. 提案する契約

### 3.1 Depth Source

Composition ポスト段で、次のいずれかを明示的に選ぶ。

| Source | 内容 | 用途 |
|---|---|---|
| `Scene3D` | 3D シーンの共有 depth（R32F、view-space depth） | 3D カード／モデルがあるシーン |
| `Layer2_5D` | レイヤー局所 2.5D の深度マップ（正規化 0–1） | 1 枚画像の疑似奥行き |
| `Constant` | 全画面一定深度 | 2D のみのシーンでフォールバック |
| `ExternalMap` | 外部深度マップアセット | 制御されたルック作り |

- 値域は **0 = near、1 = far** に正規化し、near/far はカメラ（または明示設定）から供給する。
- `invert`、`gamma`、`feather` を共通パラメータに持たせる。
- 深度が取得できない場合は **no-op**（黒マットや全画面ブラーにしない）。UI に理由を表示する。

### 3.2 効果

1. **Depth Fog**（Phase 1）
   - 既存 `applyLocalFog` / `applyHeightFog` を Composition ポストへ昇格
   - `fogModel` への依存を外し、`Scene3D` 深度だけで動作
   - パラメータ: near/far、density、height falloff、tint、light scattering の有無
   - 既存 `CompositionLocalFog` の保存互換を維持
2. **Depth Matte**（Phase 2）
   - 深度レンジを alpha に変換（near/far、feather、invert）
   - premultiplied alpha で出力し、背景合成の縁を破綻させない
   - 用途: 奥だけ色を落とす、手前だけグロー、深度トランジション
3. **Depth Tint / Grade**（Phase 3）
   - near/far の 2 色（または 3 色ランプ）で色調を寄せる
   - 大気遠近、寒色の奥、暖色の手前
   - HDR を 0–1 に丸めない
4. **Depth Blur**（Phase 4、任意）
   - `DepthBokehEffect` の CPU サンプラ依存を、Composition 深度入力へ接続
   - 既存 DOF との役割分担を整理（DOF はカメラレンズ、Depth Blur は演出）

### 3.3 適用順

```
3D scene color + depth
  -> Depth Fog            (scene-space, 深度が必要)
  -> DOF / Motion Blur    (既存)
  -> Depth Tint / Matte   (display-space grade)
  -> 既存の Composition Effects
```

Fog を DOF より前に置く理由は、ボケた後だと深度境界がぼやけてフォグの前後関係が崩れるため。Tint/Matte は DOF 後でも成立する。順序は固定し、UI で並べ替えさせない（Phase 1–3）。

### 3.4 実装アーキテクチャ

- **Phase 1–3 は first-class な GPU ポストパス**として実装する（DOF / MotionBlur と同じ層）。汎用 Effect システムへ深度を流し込む改造を最初に行わない。
- パラメータは Composition の保存対象とし、Inspector の Composition Effect 面から編集できるようにする。既存の `ArtifactEffectService` の composition effect 操作と UI を再利用できる範囲に留める。
- 汎用 Effect の `EffectContext` に深度を追加するのは、契約が安定した後の別段階とする。
- ホットパスでは深度 SRV・カメラ行列・パラメータだけを渡し、文字列やコンテナを生成しない。

## 4. スコープ外

- 新しい霧・大気散乱アルゴリズムの研究（`MILESTONE_FOG_ATMOSPHERIC_SCATTERING_RD` の範囲）
- DOF のアルゴリズム変更（`MILESTONE_DOF_PROFESSIONAL_EFFECT_RND` の範囲）
- 深度推定モデルの実装（DepthMapLab）
- 汎用 Effect システムの全面 GPU 化
- レイヤーごとの深度ソートや 3D シーングラフの変更

## 5. 実装方針

### Phase 0: 契約と fixture

1. `DepthSource` と正規化契約を型で定義
2. 既知深度の fixture（画面を N 分割した一定深度、勾配、遮蔽境界）を作る
3. 既存 fog / DOF / depth bokeh の深度値域を実測し、差異を表にする
4. 画像評価の閾値を候補比較前に確定

### Phase 1: Depth Fog の Composition 昇格

1. `fogModel` 依存を外した Composition ポスト fog を追加
2. `CompositionLocalFog` の保存値を移行（既存シーンの見た目を変えない）
3. `Scene3D` 深度が無い場合は no-op
4. D3D12 / Vulkan で既存 fog との比較

### Phase 2: Depth Matte

1. 深度レンジ→alpha、feather、invert
2. premultiplied alpha の入出力契約
3. Composition の alpha 出力と Render Queue の透過出力で確認

### Phase 3: Depth Tint / Grade

1. near/far カラーランプ、強度、ブレンド
2. HDR / 露出 / 表示変換の扱いを固定
3. 既存の Color Correction との順序を文書化

### Phase 4: Depth Blur 接続（任意）

1. Composition 深度入力を `DepthBokehEffect` へ供給
2. CPU フォールバック（輝度）を製品経路で使わない
3. DOF との併用時の二重ブラーを防ぐ

## 6. 画像評価計画（実装前に固定）

`docs/technical/IMAGE_EFFECT_RND_EVALUATION_RULES.md` に従う。

### 6.1 目的と比較対象

- 目的: 深度連動効果が、既知深度に対して正しく、境界・alpha・HDR・時間で破綻しないこと
- baseline:
  - 効果 OFF
  - 既存 `applyLocalFog`（3D モデルアンカー）
  - 既存 DOF
  - 合成 ground truth（深度から解析的に計算したフォグ／マット）
- ground truth が使えるのは合成 fixture のみ。実写は目視評価に限定する

### 6.2 素材

| Fixture | 内容 | 狙い |
|---|---|---|
| `depth_steps` | 画面を 4 つの一定深度に分割 | 深度→色／alpha の正しさ |
| `depth_gradient` | 滑らかな勾配 | banding、feather |
| `occlusion_edge` | 前景＋背景の遮蔽境界 | halo、にじみ |
| `transparent_smoke` | 半透明の煙 | alpha、premultiplied |
| `hdr_light` | 高輝度光源 | HDR クリップ、色にじみ |
| `text_over_depth` | 文字＋奥行き背景 | 細線の保持 |

### 6.3 画像条件

- 1920×1080 / 1280×720
- linear HDR float、表示変換固定、背景は黒・白・チェッカー
- 深度は R32F、near/far を fixture に明記
- D3D12 / Vulkan
- 静止＋カメラ移動 48 フレーム

### 6.4 評価項目と初期ゲート（候補比較前に確定）

| 項目 | 測定 | 初期ゲート案 |
|---|---|---|
| 深度マッピング | `depth_steps` の各帯の色／alpha vs 解析値 | 1/255 以内 |
| 境界 | `occlusion_edge` の境界帯 MAE、halo 画素率 | 事前登録値 |
| alpha | 3 背景合成後の縁の差 | 最大 2/255 |
| HDR | 光源ピークの保持、クリップ率 | baseline 比で悪化なし |
| banding | 勾配の階調段差 | 8bit 出力で検出されない |
| 時間安定性 | 静止時のフレーム間差、移動時の境界 flicker | 静止 0、移動は事前登録値 |
| 性能 | GPU 時間、VRAM、解像度スケール | baseline + 事前予算内 |
| backend parity | D3D12 vs Vulkan | 事前登録の許容差 |

## 7. 受入条件（Definition of Done）

- [ ] `DepthSource` の 4 種が明示的に選択でき、未取得時は no-op
- [ ] Depth Fog が 3D モデル無しの 2.5D カードシーンで動作
- [ ] 既存 `CompositionLocalFog` の保存シーンが見た目互換
- [ ] Depth Matte が premultiplied alpha を守る
- [ ] Depth Tint が HDR をクリップしない
- [ ] 効果の適用順が固定で、DOF との二重ブラーがない
- [ ] D3D12 / Vulkan で一致（許容差付き）
- [ ] Render Queue とプレビューで同じ結果
- [ ] ホットパスで新規の大容量アロケーションがない
- [ ] 画像評価の必須項目が実施済み、または未検証として明記

## 8. リスク

- 深度の値域が経路ごとに違う。最初に「view-space depth か NDC か」を固定しないと、Fog と DOF で違う絵になる。
- Composition Effect の既存 UI／保存形式と、first-class ポストパスのパラメータが二重管理になりやすい。保存の正本を 1 つに決める。
- Fog の既存挙動（3D モデルアンカー）を外す際、既存シーンの見た目が変わる可能性がある。移行テストを必須にする。
- 2D のみのシーンでは深度が存在しない。`Constant` を既定にすると「効かないのに有効」に見えるため、UI で明示する。
- HDR と alpha の扱いを誤ると、縁が出る／白飛びする。premultiplied 契約をテストで固定する。

## 9. 見積

| Phase | 目安 |
|---|---|
| 0 契約・fixture・閾値 | 8–12h |
| 1 Depth Fog 昇格 | 14–22h |
| 2 Depth Matte | 8–14h |
| 3 Depth Tint | 8–14h |
| 4 Depth Blur 接続（任意） | 10–18h |
| 画像評価・証跡 | 10–16h |
| 合計 | 58–96h |

## 10. 未検証・要確認

- 2.5D カードのみのシーンで `fogModel` が選ばれるか（`Artifact3DLayer` 限定の可能性）
- `previewRenderSlot.depthTargetView` が 2D レイヤーの深度を含むか、3D 描画時のみ有効か
- Composition Effect の GPU 経路が既に一部存在するか（`appendGpuPointwiseNodes` と composition の接続）
- Render Queue の透過出力で Composition 深度が利用できるか
- `DepthBokehEffect` の `depth` 入力が実際にどこから供給されているか（sampler 実装側の確認）
