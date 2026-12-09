# MILESTONE: 独立ノイズレイヤー（ArtifactNoiseLayer）

**最終更新:** 2026-12-09

**ステータス:** In Progress（コア実装・詳細設定付き作成導線・プリセット選択 UI・Automation API・GPU compute 経路を実装済み。アニメーション、runtime parity は未完了）

## Update 2026-12-09（続編2）— Ridged/Billow生成型 / マルチストップカラーランプ

- **Ridged / Billow 生成型**: `ProceduralTextureGeneratorKind::Ridged=7` / `Billow=8` を追加。どちらも FBM の Perlin octave 列を再利用し、`1-|2v-1|`（ridged）/ `|2v-1|`（billow）で変換してから gain/lacunarity で畳む。CPU/GPU 両経路（HLSL `kind==7/8` 分岐）。kind 文字列 `ridged`/`billow`、signature、dialog の Type 選択肢（Gradient までの列挙を Billow まで拡張）へ接続。
- **マルチストップカラーランプ**: `ProceduralTextureColorStop{position, color[4]}` と `settings.colorRampEnabled/colorRamp` を追加。生成後の scalar 値をランプで RGBA 化する（空=従来のグレースケール出力のまま、後方互換）。ストップは位置昇順で評価し範囲外は端ストップで飽和。CPU 生成経路（`fillOutputs`）で float32/RGBA8 両方に適用。レイヤー側は JSON persist（`colorRamp` 配列）、signature、行 `noise.colorRampEnabled`（animatable、stop 編集は JSON/API 経由の注記付き）へ接続し、有効時は legacy 2色マッピングの二重適用と GPU 経路を回避（CPU 強制）。
- **テスト追加**: `NoiseLayerContractTest` に Ridged/Billow の相違と決定性、カラーランプのマッピング（赤ピーク→白）と無効時グレースケール、JSON round-trip を追加（未実行）。
- **未検証**: ビルド・テスト・実機すべて未実行。要確認: GPU shader compile（kind 7/8 分岐）、ランプ有効時の CPU 描画、round-trip、dialog の新 Type 表示。

## Update 2026-12-09（続編）— normalize統一 / NoiseEffect実体化 / dialog preview実生成器化 / 専用テスト

- **normalize 統一**: CPU は実績 min/max の全体統計（post-pass）であり per-pixel post ではないため、GPU では normalizeMin/Max remap として誤解釈していた乖離を解消。GPU CB の normalize flag は passthrough（常に0）とし、`ArtifactNoiseLayer::draw()` で normalize 有効時は CPU 経路へ強制して preview/final の一致を保証。Clouds preset の normalize は CPU で評価される。
- **NoiseEffect 実体化**: `include/Effects/Noise/NoiseEffect.ixx` + `src/Effects/Glow/NoiseEffect.cpp` のスタブ（apply なし）を Rasterizer 実エフェクトとして実装。Amount/Size/ColorNoise/Monochrome/Seed/Evolution サーフェス、CPU impl（AddNoise と同一ハッシュ oracle、Evolution は seed 位相）、factory `noise` 登録、Inspector catalog 登録。CPU のみ明示（GPU は将来 oracle に対して追加）。
- **作成ダイアログ preview**: 疑似ハッシュ近似（48×48 自前サンプリング）から実 `ProceduralTextureGenerator::generate`（48×48、kind/seed 連動）へ置換。preview が生成結果と一致する。
- **専用テスト新設**: `tests/Artifact/NoiseLayerContractTest.cpp`（ArtifactAppRuntime リンク、`tests/Artifact/CMakeLists.txt` 登録）。Evolution の変化と決定性、NonSeamless の変化と offset 連続性、secondary/warp evolution の影響、normalize の全域スパン、JSON round-trip（evolution/seamlessMode/parallel/outputFormat）、secondary/warp 行の存在と routing を検証（未実行）。
- **未検証**: ビルド・テスト・実機すべて未実行。要確認: NoiseEffect の module 名 `NoiseEffect` と factory の import、catalog 登録、dialog preview の実描画、normalize 有効時の CPU 強制、テストのリンク（ArtifactAppRuntime に Noise layer が含まれるか）。

## Update 2026-12-09 — 拡充第1弾（Evolution / SeamlessMode / secondary・warp行露出 / FractalNoiseGenerator実体化）

- **死にパラメータ解消**: `noise.seamless` は従来 persisted/animated/signature のみで生成に未使用（生成は常時 periodic）だった。`ProceduralTextureSeamlessMode`（0=Seamless / 1=NonSeamless）を新設し、legacy bool は派生値として残して互換維持。NonSeamless では lattice index を wrap せず offset/負座標が連続になり、端がタイルしない。CPU/GPU 両経路で同一（GPU は head1 flag bit6）。
- **Evolution**: `ProceduralTextureGeneratorParams::evolution`（周期数）を追加。勾配角を `rotation + evolution*2π` で回転させてパターンを morph させる。0 のとき従来出力と一致。primary/secondary/warp の各々に `noise.evolution` / `noise.secondary.evolution` / `noise.warp.evolution` 行を露出（animatable、persist 対象）。
- **secondary / warp 行露出**: 従来 preset/JSON/C++ API のみで変更可能だった sub-generator 全項目（kind/voronoiMode/gradientMode/seed/scale/offset/rotation/amplitude/octaves/lacunarity/gain/cellJitter/evolution）を `Noise Secondary` / `Noise Warp` グループとして animatable 行で露出。評価（`evaluatedNoiseSettings`）・setter routing・animated suffix（persist）・signature に接続。
- **outputFormat / parallel 行露出**: persisted のみだった2項目を `noise.outputFormat`（1=RGBA8/2=Float32/3=Both）/ `noise.parallel` として露出（animatable とした経路から評価対象）。
- **FractalNoiseGenerator 実体化**: フィールドのみのスタブ（apply なし、Inspector catalog に登録済み）を、`ProceduralTextureGenerator` を FBM kind で駆動する Generator effect として実装（seed/octaves/frequency/amplitude/evolution/seamless/width/height を getProperties/setPropertyValue で露出、CPU のみ明示）。`frequency` は scale×8 への写像。
- **GPU parity 修正（あわせて）**: warp seed 未pack（`secondary3.w` に warp.seed を入れて shader の warp サンプリングで使用、jitter は warp.cellJitter に修正）、warp 変位の中心化（`(w-0.5)*2*amp` でCPUと一致）、FBM の octave period スケーリング（seamless時のみround×lacunarity）、post 順の CPU 一致（invert→remap→clamp→gamma）。normalize は CPU が値域実績で正規化する post-pass であり GPU と意味が異なるため、normalize 有効時は CPU 経路優先の注記を残した（layer 側の強制は今回未実施）。
- **未検証**: ビルド・テスト・実機すべて未実行。要確認: module import（FractalNoiseGenerator の ProceduralTexture import）、GPU shader compile（CB 構造は無変更）、Evolution/NonSeamless の見え、保存再読込、Inspector 行表示。NoiseLayer 専用テストは現行ゼロ。

**識別子:** M-NOISE-LAYER

> **経緯:** `MILESTONE_SOLID_LAYER_NOISE_FILL_2026-08-18.md`（M-SOLID-NOISE）の「平面 Fill 拡張」方式を 2026-08-24 に方針変更し、独立レイヤー方式へ移行。平面側実装は revert 済み。`resolveLayerSourceOverride()` 経由の生成アーキテクチャはソースコンポーネント化（Insight.md 2026-08-24 参照）と整合する。

## 目的

`ProceduralTextureGenerator`（ArtifactCore）をソースとして手続きノイズ画像を生成する独立レイヤーを実装する。ノイズ生成アルゴリズムは新規実装せず、既存資産の露出に責務を限定する。

## 実装済み（2026-08-24）

1. `LayerType::Noise = 30` 追加
2. `Artifact.Layers.Noise` モジュール（`include/Layer/ArtifactNoiseLayer.ixx` / `src/Layer/ArtifactNoiseLayer.cppm`）
3. `resolveLayerSourceOverride()` override による `ProceduralTextureGenerator::generate(settings, ImageF32x4_RGBA&)` 直生成（QImage 経由ゼロ）。パラメータ署名キャッシュ、グレースケール→colorA/B カラーマッピング付き
4. draw(): ソース override 経由でバッファオーバーロードの `drawSpriteTransformed` + cloner effect + fracture overlay。単一色 fast path の概念は無く常にテクスチャ経路
5. シリアライズ: `type=30` + `noiseWidth/Height` + `noise` オブジェクト（kind は安定文字列 `"perlin"` / `"simplex"` / `"fbm"` / `"voronoiDistance"` / `"voronoiCell"` / `"voronoiEdge"` / `"white"` / `"value"` / `"gradientLinear"` / `"gradientRadial"`、未知 kind は Perlin フォールバック）
6. プロパティ露出: レイヤー固有グループ `Noise`（`noise.*` パス、kind/seed/scale/offset/rotation/amplitude/octaves/lacunarity/gain/colorMapping/colorA/colorB）
7. ファクトリ `case LayerType::Noise` 登録、`cmake/ArtifactSources.cmake` 明示登録
8. Project View / Composition Editor の New メニューから `Noise Layer` を作成可能
9. Workspace Automation に `createNoiseLayer(compositionId, name, width, height, seed)` を追加
10. `createNoiseLayer` / `addNoiseLayer` の作成時 `kind` 指定（Perlin / Simplex / FBM / Voronoi / White / Value / Gradient）と既存プリセット指定（Marble / Clouds / Cellular / Fabric / Terrain / Metal）
11. 詳細設定付き作成 UI（2026-08-25）: `CreateNoiseLayerDialog`（`include/Widgets/Dialog/CreateNoiseLayerDialog.ixx` / `src/Widgets/Dialog/CreateNoiseLayerDialog.cppm`）。名前 / 種別 / シード / サイズを指定可能。Project View の `Noise Layer...` と Composition Editor の `New Noise Layer...` から使用。初期サイズはコンポジションサイズ
12. Project View / Composition Editor の New メニューから既存 procedural preset（Marble / Clouds / Cellular / Fabric / Terrain / Metal）を直接選択して Noise Layer を作成可能

## 未着手

- offset / rotation 等のキーフレーム駆動（流れるノイズ）
- タイムライン / アセット系アイコン・表示名の整備

## Update 2026-08-30 — Python workspace API exposure

`ArtifactPythonHookManager` の既存 `artifact.workspace` 登録へ `createNoiseLayer` と `addNoiseLayer` を追加した。Workspace Automation と同じ composition ID、name、width、height、seed、kind 引数を JSON 結果付きで渡し、composition ID 省略時は `current`、サイズ省略時は composition サイズ、kind 省略時は `perlin` を使う。Project View / Composition Editor の New メニューには procedural preset 6 種が既に存在する。さらに、Workspace Automation が受け取った kind／preset を実レイヤー設定へ反映していなかったため、factory と同じ設定生成を追加した。Python engine 実行と noise layer の runtime／round-trip は未検証である。

## GPU compute 経路の現状（2026-08-30 静的確認）

- `ArtifactNoiseLayer::draw()` は color mapping 無効時に
  `ProceduralTextureComputePipeline` で RGBA16F texture を生成し、既存
  `ArtifactIRenderer::drawSpriteTransformed()` の texture-view 経路へ直接渡す。
- レイヤー設定の署名と Diligent device を保持し、設定変更時のみ再生成する。
  device が切り替わった場合は pipeline／context／texture を破棄して再初期化する。
- pipeline 初期化・texture 作成・dispatch のいずれかが失敗した場合、または
  color mapping 有効時は、既存 `ImageF32x4_RGBA` の CPU 生成・描画経路へ戻る。
- D3D12／Vulkan の実機出力一致、device reset 後の再生成、GPU texture cache との
  統合は未検証であり、完了扱いにはしない。

## 対象ファイル

- `Artifact/include/Layer/ArtifactNoiseLayer.ixx` / `Artifact/src/Layer/ArtifactNoiseLayer.cppm`
- `Artifact/include/Widgets/Dialog/CreateNoiseLayerDialog.ixx` / `Artifact/src/Widgets/Dialog/CreateNoiseLayerDialog.cppm`
- `Artifact/src/Widgets/ArtifactProjectManagerWidget.cppm` / `Artifact/src/Widgets/Render/ArtifactCompositionEditor.cppm`
- `Artifact/include/Layer/ArtifactAbstractLayer.ixx`（enum）
- `Artifact/src/Layer/ArtifactLayerFactory.cppm`
- `Artifact/cmake/ArtifactSources.cmake`
