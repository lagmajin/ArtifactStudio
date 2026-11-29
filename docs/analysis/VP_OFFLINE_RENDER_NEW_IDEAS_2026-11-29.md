# VP とオフラインレンダリングでできそうな新機能（2026-11-29）

**最終更新:** 2026-11-29

対象: Composition Viewport（VP）の操作／描画品質、`ArtifactRenderQueueService` を中心とするオフラインレンダリングと書き出し、および両者の一致。
方法: 静的読解のみ。**子リポジトリのコード変更・ビルド・テスト・GUI 操作は未実施**（AGENTS.md に従う）。
成果物: 本稿＋ `docs/planned/MILESTONE_VP_OFFLINE_RENDER_INDEX_2026-11-29.md`（VPO01〜VPO17、1 機能 1 ファイルの設計案）。本稿は選定根拠の正本。

## 1. 結論

VP とオフラインのギャップは「機能が無い」よりも、**プレビュー側だけに実装され、書き出し側へ渡されていない**ことが大半だった。

- プレビューは GPU テクスチャキャッシュの有効期限 600 フレームを設定するが、オフラインは既定 0（=VPO14）。
- プレビューはレイヤーサーフェス key に `generation` と remap blend を含むが、オフラインの key は別実装で欠落（VPO15）。
- プレビューは 3D プリコンポを GPU resolver で描くが、オフラインはサムネイル QImage に落ちる（VPO17）。
- プレビューは環境マップ／シーンライト／最終エフェクトを適用するが、オフラインの一部経路では落とされる（VPO06/07/08）。
- Render Queue 側では「失敗フレーム再描画」「完了履歴からの再キュー」「バージョン付与」「外部レンダラ後のエンコード」に設定の不整合が集中する（VPO09〜VPO12）。

したがって最初に価値が出るのは **S コストの VPO01/02/03/04/05/10/11/12/14** である。派手な新パスより先に、既存設定と既存 API を両経路へ揃えるのが安全。

## 2. 領域別の現状

### 2.1 VP 操作

- `Artifact/include/Widgets/Render/ArtifactCompositionRenderController.ixx:600-601`: `setGizmoScale()` / `gizmoScale()` を宣言するが、定義も呼び出しもゼロ。`Artifact3DGizmo.cpp:1917-1919` のサイズは `72.0f / zoom` と `distance * 0.14f` で固定。
- 同 `.ixx:283-284,345-348`: `ViewportRulerUnit { Pixels, Percent }` と `ViewportOriginMode { TopLeft, Center, BottomLeft }` を持つが、`ArtifactCompositionRenderControllerViewportSettings.cpp:89-113` が状態を更新するだけで、`ArtifactCompositionRenderControllerOverlays.cpp:3112-3117` は `"px"` と固定原点を描画する。
- 同 `.ixx:877-885`: `ViewportCullingStats` と getter があり、`ArtifactCompositionRenderControllerLayerDrawing.cpp:1627-1631` がカウンタを更新するが、getter の呼び出しゼロ。
- `ArtifactCompositionRenderControllerImpl.cpp:571-572` に `kMinimumViewportZoom=0.05` / `kMaximumViewportZoom=64` があり、Navigation 側の 4 箇所と Editor の spinbox に重複定義。設定 API なし。

### 2.2 VP 描画品質

- `Artifact/include/Render/ArtifactRenderLayerPipeline.ixx:274` の `resetScreenSpaceGlobalIlluminationHistory()` は `ArtifactRenderLayerPipeline.cpp:3399-3403` で実装済みだが呼び出しゼロ。`FrameExecution.cpp:4578-4585` は temporal accumulation を有効にして dispatch する。
- `ArtifactRenderQueueService.cpp:8642-8644` は `requiresChannels` のとき FXAA をスキップし、`:8736-8752` では最終エフェクトを非チャンネル側の `else` だけで適用する。Deep/Beauty AOV に grade が入らない。
- `FrameExecution.cpp:1550-1572` は環境マップを解決し `:3409` で skybox を描くが、RenderQueue 側に `setEnvironmentMap` 系の呼び出しが無い。
- 同 `:1542` の `setSceneLights()` も RenderQueue 側に呼び出しが無く、`:3886,7849,8445` の LightLayer 参照は software/fog 用だけ。

### 2.3 オフラインレンダリング／書き出し

- `ArtifactRenderQueueService.cpp:7592-7597`: `rerenderFailedFrames()` はジョブを `SelectedFrames` に変え、`:6654-6708` の `expandSelectedFrameRanges()` が出力パスを `<base>_f<start>-<end><suffix>` に書き換える。元シーケンスの欠損フレームを埋められない。
- 同 `:1641-1657` の `FailedFrameDetector::generateFramePath()` は末尾の `_<digits>` を落とすが、writer（`:10286-10291`）は `completeBaseName()` をそのまま使う。検出と書き込みで名前が食い違う。
- 同 `:11392-11408` の `completedJobHistory()` は 10 フィールドのみを保存し、`:11452-11463` の再キューはエンコーダ／ビットレート／解像度等を既定に戻す。生ジョブの `toJson()`（`:11305-11388`）は約 70 項目を書く。
- `ArtifactRenderQueueJob.ixx:117-119` の `autoVersionOutput` はコメントで「ジョブが従うべき」とされるが、`versionedOutputPath()` の呼び出しは外部レンダラ経路（`:4220-4221`）だけ。Render-All（`:1718-1757`）と selective start（`:6021-6038`）で経路が割れる。
- `encodeSequenceToVideo()`（`:4014-4068`）は mp4/mov/mkv と既定で `h264` / `libx264` をハードコードし、job の codec/profile/bitrate を読まない。通常経路の `ArtifactRenderQueueEncoder.cpp:740-785,834-913` は完全に扱う。
- `:10960-10992` の `effectiveOutputSize()` が実サイズを計算するのに、`:10940-10944` は未修正の job を backend へ渡し、HTML player（`:11119-11124`）も元の resolution を宣言する。

### 2.4 プレビュー／オフライン一致

- プレビューは `ArtifactCompositionRenderController.cpp:1480-1492` で `setResourceExpirationFrames(600)` と per-frame eviction 8 を設定。オフライン（`:4350-4352`, `:5267-5268`）は `setDevice()` のみで、`GPUTextureCacheManager.ixx:253` の既定 `resourceExpirationFrames_ = 0` のまま。
- サーフェス key はプレビュー `ArtifactCompositionRenderControllerLayerDrawing.cpp:570-627`（`generation`, `timeRemapFrameBlendAmount` を含む）とオフライン `ArtifactCompositionViewDrawing.cpp:1128-1176`（含まない）で別実装。
- `DataMoshEffect.cpp:33` は `std::mt19937 rng_{42}` を永続保持し、`EffectContext` から再シードしない。同じフレームをプレビュー／オフラインで評価すると結果が違う（`GlitchEffect.cpp:39` はフレームから再シードしている）。

## 3. 既存計画と重複して除外したもの

| 候補 | 既存文档 |
|---|---|
| オフライン FXAA／MSAA | `MILESTONE_NFP01_OFFLINE_FXAA_2026-11-29.md`, `MILESTONE_NFP02_OFFLINE_MSAA_2026-11-29.md` |
| オフライン EffectContext sampler | `MILESTONE_NFP05_OFFSCREEN_EFFECT_SAMPLER_2026-11-29.md` |
| 最終書き出しの `isInteractive` | `MILESTONE_NFP06_FINAL_RENDER_QUALITY_2026-11-29.md` |
| カメラフラスタム表現 | `MILESTONE_NFP20_CAMERA_FRUSTUM_STYLES_2026-11-29.md` |
| SSGI の albedo/emission／GI 設定公開 | `MILESTONE_NFP21`, `MILESTONE_NFP22` |
| Collapse Transformations のフラグ | `MILESTONE_COLLAPSE_TRANSFORMATIONS_2026-11-28.md`（VPO17 は resolver のオフライン共有のみ） |
| キャッシュ階層・再利用可否 | `MILESTONE_HIERARCHICAL_CACHE_SYSTEM_2026-07-21.md`, `MILESTONE_TGFX_INSPIRED_RENDER_REUSE_2026-09-22.md` |
| ルールベース定規マネージャ | `SPEC_VIEWPORT_RULER_SCALE_OVERLAY_2026-07-31.md`（既存 2 enum の配線は未計画） |
| クラッシュ復旧／farm チェックポイント | `MILESTONE_OUT_OF_PROCESS_RENDER_CRASH_RECOVERY_2026-11-20.md` |
| 形式検出／writer 一覧の不一致 | `docs/analysis/MINOR_FORMAT_IMPORT_EXPORT_AUDIT_2026-11-20.md` |

## 4. 採択した 17 件

| ID | 機能 | 領域 | コスト |
|---|---|---|---|
| VPO01 | Gizmo 表示スケール | VP | S |
| VPO02 | 定規単位／原点モードの描画反映 | VP | S |
| VPO03 | Frustum culling 統計オーバーレイ | VP | S |
| VPO04 | ズーム上限／フィット余白の設定化 | VP | S |
| VPO05 | SSGI 履歴のカット／シーク時リセット | VQ | S |
| VPO06 | マルチチャンネル／Deep Beauty への最終効果 | VQ | M |
| VPO07 | HDRI／skybox のオフライン伝播 | VQ | M |
| VPO08 | シーンライトのオフライン伝播 | VQ | M |
| VPO09 | 失敗フレームの元シーケンスへの再描画 | OR | M |
| VPO10 | 完了履歴再キューの設定忠実性 | OR | S |
| VPO11 | 全開始経路で統一した非上書きポリシー | OR | S |
| VPO12 | 外部レンダラ後の codec／bitrate 反映 | OR | S |
| VPO13 | 実解像度のエンコーダ／HTML への伝播 | OR | M |
| VPO14 | オフライン GPU キャッシュのフレーム経年退休 | PA | S |
| VPO15 | レイヤーサーフェス key の共通化 | PA | M |
| VPO16 | フレーム／ジョブ key による RNG 決定性 | PA | M |
| VPO17 | オフライン 3D プリコンポの GPU resolver | PA | M |

推奨順: VPO01 → VPO02 → VPO03 → VPO05 → VPO10 → VPO11 → VPO12 → VPO14 → VPO04 → VPO09 → VPO15 → VPO16 → VPO06 → VPO07 → VPO08 → VPO17 → VPO13。

## 5. 候補プール（今回はファイル化しない 7 件）

| 候補 | 根拠 | 見送り理由 |
|---|---|---|
| 2D スプライトの mip chain | `GPUTextureCacheManager.cpp:589,992` の `MipLevels=1` | 描画品質の評価計画が先 |
| Snap 距離ラベルの表示切替 | `TransformGizmo.ixx:89-90,128` の setter に呼び出しゼロ | S だが VPO01 と同じ表示設定領域 |
| VP コマンドパレットのページング | `ArtifactCompositionRenderOverlay.ixx:249-264` の 8 件固定 | M。UI 状態の設計が必要 |
| オフラインへの GPU raster effect plan | `ArtifactCompositionRenderControllerGpuPasses.cpp:1384-1500` vs `RenderQueueService.cpp:7923-7927` | M。NFP05 の完了後に扱う |
| カメラモーションブラーの sample count 共有 | `FrameExecution.cpp:4726-4727` の 4/8 と `RenderQueueService.cpp:8579` の 8 | 2 エージェントで重複。`MILESTONE_PHYSICAL_MOTION_BLUR_2026-06-07.md` の品質 split と調整が必要 |
| レンダジョブへの GPU キャッシュテレメトリ | `ArtifactCompositionRenderControllerDiagnostics.cpp:1322-1346` と `RenderQueueService.cpp:1536-1567` | S だが NFP23 の profiler 側とまとめる方が良い |
| 書き出し時のフレームレート変換 | `RenderQueueEncoder.cpp:841` が job.frameRate をそのまま使用 | L。drop/duplicate/blend の契約設計が必要 |

## 6. 共通の設計制約

- 新規シグナル／スロット、`QImage`/`QPainter` の本流採用、QtCSS、`QColorDialog` は禁止。
- ホットパス（フレーム更新・GPU コマンド構築）で文字列・コンテナ・テクスチャの再確保を行わない（`docs/technical/HOT_PATH_RULES.md`）。
- キャッシュ key やジョブ設定の追加フィールドは、既存 JSON に欠損許容で追加し、旧ファイルを開けるようにする。
- 画像品質に触れる候補（VPO06/07/08/13）は、実装前に比較条件と許容差を固定する。
- 子リポジトリ（Artifact / ArtifactCore / ArtifactPr）の実装にはユーザーの明示許可が必要。

## 7. 未検証・注意

- 本稿は静的読解のみ。画像差分・性能・実レンダーの挙動は未検証。
- 「呼び出しゼロ」の判定はリポジトリ内 grep に基づく。動的ロード／リフレクション経由の利用は取りこぼす可能性がある。
- `docs/planned/` は膨大なため、着手前に該当テーマの文書を再確認すること。
