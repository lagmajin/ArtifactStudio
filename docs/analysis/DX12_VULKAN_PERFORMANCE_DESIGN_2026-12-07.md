# DX12 / Vulkan パフォーマンス改善 設計メモ（多レイヤー合成・再生）

**最終更新:** 2026-12-08

**状態:** Phase 1（層境界 flush のバッチ化）のみ実装済み・オプトイン。対象 TU のコンパイル確認までで、リンク・実機計測・Phase 0 baseline は未実施。
**対象場面:** 多レイヤー合成・再生（ユーザー体感ベース、定量未計測）。
**前提確認:** ユーザー回答「設計メモだけ先に作る」「実装のみ可・ビルドなし」。本メモの範囲は設計のみで、実装フェーズでもビルド・テストは実行しない。

## 1. 方針

- バックエンド境界は現行通り **Diligent のみ**。生 D3D12 / 生 Vulkan へは置き換えない。D3D12 と Vulkan は peer lane として、同じ変更を両方で検証する。
- 画質・解像度・効果を落とす改善はしない。既定動作の意味論を変えない。
- 一手ずつ、同一ワークロードでの A/B 計測を挟む。計測値がない候補は「改善した」と断定しない（`docs/technical/HOT_PATH_RULES.md` の診断ルールに従う）。
- ロールバックは env ゲートで旧経路へ戻せる形を基本とする。

## 2. 現行コードで確認した事実（2026-12-07 時点の静的トレース）

### 既に実装済みのため着手不要なもの（2026-09-09 監査の Phase 1/2）

| 項目 | 現行根拠 |
|---|---|
| 診断文字列・RenderGraph compile の毎フレーム実行 | `continuousRenderDiagnosticsEnabled()` ゲート背後（既定オフ）。`ArtifactCompositionRenderControllerFrameExecution.cpp:1098, 3015, 7860` |
| `RenderCostCaptureGuard` の heap 確保 | スタック配置に変更済み。同 `:1002-1239` |
| prev-frame camera 評価の無条件実行 | motion blur / velocity channel 条件付きに変更済み。同 `:1756-1772`（ただし 3.5 の死に評価が残る） |
| GPU frame query の常時実行 | `ARTIFACT_ENABLE_GPU_FRAME_QUERY` オプトイン。同 `:630-644` |

### 残存するボトルネック候補（優先順）

| # | 事象 | 主な箇所 | 影響範囲 |
|---|---|---|---|
| 1 | GPU blend パスで層ごとに全画面 `convertLayerToFloat` + `blendLayers`（2N+1 パス） | `ArtifactCompositionRenderControllerGpuPasses.cpp:1792, 2378`、`ArtifactCore/src/Graphics/LayerBlendPipeline.cpp:653, 893` | 多層・非 Normal / 効果・matte あり。D3D12/Vulkan 共通 |
| 2 | 層ごとの `renderer_->flush()`（記録 + `ctx->Flush()`）。提出境界が層数に比例 | `GpuPasses.cpp:777, 1499`（調整系は `:1299, 1339, 1352`）、`ArtifactIRenderer.cpp:5764` | GPU blend パスの全層。CPU submit + Vulkan のフレーム回収頻度 |
| 3 | 調整レイヤーの settled フレーム同期 readback（GPU pointwise/spatial が外れた場合のみ） | `ArtifactCompositionViewDrawing.cpp:3232`、`ArtifactIRenderer.cpp:4248`（Copy→Flush→Fence Wait→Map） | 調整レイヤー含む comp の停止直後。操作中は回避済み |
| 4 | prev-camera の死に評価。`goToFrame(N-1)` 往復と stereo prev 計算が、直後の viewport-orientation ブロックによる無条件上書きで下流へ渡らない | `FrameExecution.cpp:1765-1772, 1786-1791` → 上書き `:1893-1895`、使用 `:5522` | camera + motion blur / velocity 有効時のみ。CPU 評価 2 回/frame の無駄 |

補足（確認済みの前提）:

- `convertLayerToFloat` / `blendLayers` は `ArtifactIRenderer` 側で既に `submitQueuedDraws()` を呼ぶため、記録順序の担保はそちらでも成立する。`flush()` の追加要素は `ctx->Flush()`（提出境界）のみである。
- Diligent の SwapChain `Present()` は両バックエンドで `Flush()` する（`libs/DiligentEngine/.../SwapChainD3D12Impl.cpp:150`、`SwapChainVkImpl.cpp:711`）。よってフレーム末の提出は Present が保証する。
- blend 用 PSO は初期化時に全モード分が eager build される（`LayerBlendPipeline.cpp:219-252`）。共通ヘッダへの分岐追加は PSO 数を増やさない。
- 累積系テクスチャ（accum/temp/layerFloat）は RTT-via-`format`（RGBA16F 系）、layer 本体は `RenderConfig::MainRTVFormat`（RGBA8_UNORM_SRGB 系、HDR ラスタ時のみ float）。`ArtifactRenderLayerPipeline.cpp:3538-3587`。
- retained composite による pan/zoom 再利用は、pan/zoom が完全一致する場合のみ有効。今回の対象（多層合成・再生）では主候補にしない。

## 3. 候補設計

### 3.1 Phase 0: 計測ベースライン（コード変更なし、最初に実施）

- 同一プロジェクト・同一解像度で、backend を `ARTIFACT_RENDER_BACKEND=d3d12` / `vulkan` に切り替えて比較（既定 auto は D3D12 優先フォールバック構成。`DiligentDeviceManager.cpp:325-335`）。
- 診断は既存 env のみで有効化する: `ARTIFACT_ENABLE_GPU_FRAME_QUERY=1`、`ARTIFACT_ENABLE_CONTINUOUS_RENDER_DIAGNOSTICS=1`、必要に応じて `QT_LOGGING_RULES="artifact.compositionview.debug=true"` の `[CompositionView][Perf]`。
- 比較構成: Solid 1 / 静止画 10 Normal / 静止画 30 Normal / 静止画 30 Mixed / Text 10 / 調整 1 / 効果 (pointwise + spatial) あり。
- 見る値: `frameMs`, `layerPassMs`, `flushMs` / flush 回数, `presentMs`, `layerToFloatConvertCount`, `blendDispatchCount`, GPU frame time, adjustment readback 回数。
- 注意: 現在の `Present()` に vsync 制御は見当たらないため、present-paced な行は shader-bound と混同しない。フレーム時間が表示リフレッシュに張り付く場合は uncapped/offscreen 計測レーンの新設が先行課題になる（既知の検証ギャップとして切り分ける）。

### 3.2 Phase 1: per-layer Flush のバッチ化（最小変更、両 lane 共通）

変更案:

1. `ArtifactIRenderer` に「記録のみ（Flush なし）」の公開 API を追加する。命名は既存の意味論（記録 = `submitQueuedDraws`）に寄せる。既存 `flush()` は互換のため残す。
2. GPU blend 経路の層境界 flush（`GpuPasses.cpp:777` 背景 seed、同 `:1499` 層描画完了）を記録のみへ置換する。順序担保は後段の `convertLayerToFloat` / `blendLayers` が呼ぶ `submitQueuedDraws()` と同一 immediate context 上の記録順で成立する。
3. 調整レイヤー系の flush（`:1299, 1339, 1352`）は個別判定。snapshot copy 前の順序も記録順で成立するが、readback を伴う経路は現行の同期待ちを維持し、対象外とする。
4. env ゲート（起動時 1 回読み、`static const` の既存パターン）で旧来の層ごと Flush と A/B できるようにする。フレーム末の提出は Present 内 Flush が保証する（2. 補足参照）。

実装状況（2026-12-08）:

- 新しい公開 API は追加していない。層境界の直後（背景 seed は `popRenderTarget()`、層描画後は `resolveOffscreenMultisampleTexture()` 以降の convert/blend）が既に `submitQueuedDraws` するため、`renderer_->flush()` を**呼ばない**だけで記録順が保たれる。
- 対象は `ArtifactCompositionRenderControllerGpuPasses.cpp` の 2 箇所（背景 seed と層描画完了）。調整レイヤー系の flush（同ファイル `:1299, :1339, :1352` 相当）は readback を伴うため変更していない。
- ゲートは既定オフ。`ARTIFACT_BATCH_LAYER_BOUNDARY_FLUSH=1` または `ArtifactStartup.json` の `Render/BatchLayerBoundaryFlush: true` で有効化する（JSON 優先、`[StartupFlags]` 警告は既存パターンどおり）。
- 検証: `x64-Debug-Agent` で対象 `.obj` のコンパイル成功のみ。リンク、D3D12/Vulkan 実機、画像一致、flush 回数の実測は未実施。

リスクと確認項目:

- RT → SRV/UAV 遷移は `unbindColorTargetsForCompute()` と dispatch 時の `RESOURCE_STATE_TRANSITION_MODE_TRANSITION` が担う。D3D12 と Vulkan でバリア生成を実地確認する（Vulkan validation、D3D12 debug layer）。
- RAM preview の非同期 readback（`EnqueueSignal`）は記録順序が保たれるが、完了通知のタイミングが遅れる可能性がある。generation 拒否の既存契約と合わせて確認する。
- 期待効果: 提出回数が層数 N → フレームあたり 1 回前後。CPU 側 submit と Vulkan のフレーム回収（`FinishFrame`）頻度が下がる。GPU 帯域律速の構成では効果が小さい場合があり、Phase 0 の内訳で判断する。

### 3.3 Phase 2: convert + blend の融合（効果が最も大きい候補）

数学的な同一性（現行シェーダから導出）:

- convert shader（`LayerBlendComputeShader.ixx:94-107`）は premultiplied を `saturate(rgb / alpha)` で straight 化し `.bgra` で書く。
- blend header（同 `:41-63`）は `.bgra` で読み戻して straight として使い、 premultiply し直す。二重のスワップは相殺される。
- よって、blend shader 内で生の premultiplied RGBA を読み `saturate(rgb / alpha)`（alpha <= 1e-6 のとき 0、alpha は `saturate`）としてから既存の blend 式へ渡せば、中間 float テクスチャへの全画面 write/read が消え、結果は同一になる。sRGB 変換は convert にも blend にも含まれていない（符号化の扱いは既存の RT フォーマットとサンプリング側の契約のまま）。

実装案:

1. `LayerBlendPipeline::BlendParams` の `_displayPad` フィールドを、この用途では「入力 premultiplied RGBA フラグ」として流用する（レイアウト・サイズ不変。HLSL 側は blend 用ヘッダの宣言名だけ変更し、display 系シェーダの宣言には触れない）。
2. blend 共通ヘッダの `LOAD_BLEND_PIXELS` / `LOAD_NORMAL_BLEND_PIXELS` に、フラグ時の premul→straight 分岐を追加する。全モード共通の 1 箇所の変更で、PSO 数は増えない。
3. `LayerBlendPipeline::blend` にフラグ付き overload を追加し、契約チェックを分岐する: フラグ時、src は RGBA8_UNORM_SRGB / RGBA8_UNORM / RGBA16_FLOAT / RGBA32_FLOAT を許可し、dst == out の float 契約は維持する。フラグ無効時は現行の canonical 契約のまま。
   - `currentParams_` は共有可変状態のため、フラグは毎呼び出しで明示設定する（crossfade が `_pad0/_pad1` を流用する既存パターンと同様、stale 値を持ち越さない）。
4. `ArtifactIRenderer::blendLayers` に同等の overload を追加する（既存通り `submitQueuedDraws()` 込み）。
5. Controller 側の適用条件は `prepareGpuLayerForBlend` の後段消費有無で判定する。融合してよいのは、convert 後の層がそのまま blend へ渡る場合のみ:
   - raster 効果 plan なし（pointwise/spatial を layerFloat へ適用しない）
   - temporal 履歴記録なし（`GpuPasses.cpp:1925-1942` が layerFloat を読むため、時間系効果は従来経路）
   - reveal 無効（同 `:1944` が layerFloat を書き換える）
   - external matte なし（同 `:1980` 以降が layerFloat へ合成する）

   条件を満たさない層は現行の canonical 経路のまま。背景 seed（同 `:750` 付近、Normal 固定・後段なし）も融合対象に含める。
6. damage region（部分再合成）併用時も、既存の `copyTextureOutsideRegion` + region dispatch の形のまま融合できる（blend シェーダ群は dispatchOrigin/Extent を遵守済み）。

検証項目:

- 融合 on/off で基準画像のピクセル比較（Render Queue のオフライン出力など、同一 fixture）。差分が出る場合はシェーダ式の不一致として切り分ける。
- BGRA8 系の layer フォーマットが現れる構成がないこと（現れる場合は canonical へフォールバックする条件に含める）。
- 期待効果の概算: 層あたり全画面の中間 float の write + read（1080p RGBA16F で約 16MB write + 16MB read、4K で約 4 倍）と dispatch 1 回を削減。帯域律速の多層構成で効く想定だが、数値は Phase 0 で確認後に断定する。

### 3.4 Phase 3: 調整レイヤー readback の撤去（優先度低、設計のみ）

- 現状は GPU pointwise/spatial が適用できない場合に settled フレームだけ同期 readback へ落ちる。操作中・ドラフト時は回避済み。
- 有効な調整効果の GPU 対応範囲を広げるか、既存の非同期 readback ring（`m_asyncReadbackRing`）へ寄せて次フレーム以降に反映する形が候補。表示が 1 フレーム遅れる意味論変更を伴うため、着手前に設計レビューが必要。

### 3.5 小物: 死に評価の除去（prev-camera）

- `FrameExecution.cpp:1765-1772` の `goToFrame(N-1)` 往復と stereo prev 計算結果は、同 `:1893-1895` で無条件に `previous = current`（viewport orientation）へ上書きされ、下流（`:5522`）へは影響しない。
- 対応は 2 択に分ける:
  1. 死に評価の除去のみ（現行の意味論「prev は viewport 現在行列」を変えず、無駄な評価 2 回を消す）。前提: `goToFrame` のキャッシュ温め・シミュレーション副作用に依存していないことの確認。
  2. viewport の前フレーム行列を実際に保持し、カメラ移動の motion blur として使う（意味論変更を伴うため別案件）。
- 推奨は 1 を Phase 1 と同梱せず単独で扱い、2 は要否をユーザー判断に委ねる。

## 4. 変更ファイル見込み（実装フェーズ）

| フェーズ | ファイル | 備考 |
|---|---|---|
| Phase 1 | `Artifact/src/Render/ArtifactIRenderer.cpp` + `Artifact/include/Render/ArtifactIRenderer.ixx` | 記録のみ API の追加 |
| Phase 1 | `Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerGpuPasses.cpp` | 層境界 flush の置換 + env ゲート |
| Phase 2 | `ArtifactCore/include/Graphics/Shader/Compute/LayerBlendComputeShader.ixx` | blend 共通ヘッダへ分岐追加（ArtifactCore は子リポジトリ） |
| Phase 2 | `ArtifactCore/src/Graphics/LayerBlendPipeline.cpp` + `ArtifactCore/include/Graphics/Shader/Compute/LayerBlendPipeline.ixx` | フラグ付き blend overload と契約分岐 |
| Phase 2 | `Artifact/src/Render/ArtifactIRenderer.cpp` | `blendLayers` overload |
| Phase 2 | `Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerGpuPasses.cpp` | 融合可否判定と配線 |
| Phase 3.5-1 | `Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerFrameExecution.cpp` | 死に評価の除去 |

注意: Artifact / ArtifactCore は submodule（子リポジトリ）。実装時は AGENTS.md の親子手順（子を先にコミットし、親の gitlink を更新）に従う。本メモ時点では未着手。

## 5. リスクとロールバック

- Phase 1/2 ともに env ゲートで旧経路へ即時復帰できる形にする。永続化データ・プロジェクト形式の変更はない。
- Phase 2 のシェーダ変更は PSO 再ビルドを伴う（起動時コストはモード数ぶん不変。分岐追加のみ）。
- ハザード・遷移の不具合は backend 固有に現れうるため、「片方だけ直す」ことをしない。D3D12 / Vulkan の両方で Phase 0 の同一 fixture を再計測するまで完了扱いにしない。

## 6. 報告項目（必須フィールドへの対応）

| 項目 | 内容 |
|---|---|
| Active backend / Diligent layer | Diligent 抽象層。既定は D3D12 優先・Vulkan フォールバック（auto）、両 lane とも peer として扱う |
| 対象ファイル / モジュール | 4. 表のとおり。中心は `ArtifactIRenderer`、`LayerBlendPipeline`、CompositionRenderController の GpuPasses |
| 観測されたボトルネック | 静的トレースで確定した候補のみ（2.）。**実測値なし（未検証）** |
| D3D12/Vulkan 移植性 | 変更はいずれも Diligent 境界内のため両 lane 共通。ただし遷移・ハザードの実挙動は backend ごとに要確認 |
| キャッシュ / 資源寿命への影響 | Phase 1: 提出頻度のみ。Phase 2: layerFloat の中間利用が融合層で消える（確保自体は維持し、再利用契約は不変） |
| 未実施の検証 | ビルド・テスト・実機計測のすべて（ユーザーの「ビルドなし」指定による） |
| ビルド / テスト許可の要否 | 実装時もビルドはしない方針。検証実行が必要になった時点で改めて確認する |

## 7. 次のアクション（ユーザー判断待ち）

1. Phase 0 の計測をどちらで取るか（ユーザーが実機で env 有効化して `[CompositionView][Perf]` を取得する / 既存のキャプチャ手段を使う）。
2. ~~Phase 1（Flush バッチ化）から実装に入るか、Phase 2（融合）の設計を先に固めるか。~~ Phase 1 はオプトインで実装済み（2026-12-08）。次は Phase 0 の計測で有効化の是非を判断する。
3. 3.5 の prev-camera は「死に評価除去のみ」でよいか、viewport 前フレーム履歴まで踏み込むか。

## 関連文書

- `docs/analysis/COMPOSITION_VIEWPORT_PERFORMANCE_AUDIT_2026-09-09.md`（前回監査。Phase 1/2/5 の実装メモを含む）
- `docs/analysis/DILIGENT_PREVIEW_BOTTLENECK_MEMO_2026-08-27.md`
- `docs/technical/HOT_PATH_RULES.md`
- `Insight.md` 2026-12-07 の項目
