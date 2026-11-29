# 新機能提案 20 件（リポジトリ横断・証拠付き）

**最終更新:** 2026-11-29

対象: ArtifactStudio（親リポジトリ）配下の `Artifact/` / `ArtifactCore/` / `ArtifactWidgets/` / `ArtifactRenderer/` / `experiments/` / `tools/` / `tests/` / `docs/`。
方法: 現行ソースと既存ドキュメントの静的読解のみ。**ビルド・テスト・GUI 操作・実装は未実施**。
依頼: 「ひたすらリポジトリみてこのアプリに必要そうな新機能を提案する」（`ulw-loop` ゴール）。

> **実装案は 1 機能 1 ファイルへ分割済み**: `docs/planned/MILESTONE_NEW_FEATURE_IMPLEMENTATION_INDEX_2026-11-29.md`（全 33 件の索引）。各提案の詳細設計・受入条件・見積はそちらを参照。本稿は候補の選定根拠と証跡の正本。
>
> 2026-11-29 追加: §2.2 で見送った 13 件も `MILESTONE_NFP21` 〜 `MILESTONE_NFP33` として実装案ファイル化した（§2.2 の表は当時の見送り理由を記録したもので、現在は全件が個別案を持つ）。

---

## 1. 選定方法

1. 5 領域（Core / UI / Render / Effects・Audio・Plugin / R&D・tests・tools）を並列調査し、計 33 候補を収集。
2. 各候補を `docs/planned/`（約 700 件）、`docs/analysis/`、`docs/INDEX_GENERATED.md`（1541 件）と照合し、**既に計画・監査済みのものは除外**。
3. 残った候補のうち、現行コードのファイル:行で根拠を示せるものだけを採用。本稿では最終的に 20 件に絞った。
4. ギャップ種別は 4 類で分類する。

| 種別 | 意味 |
|---|---|
| 未実装 | API／型／設計はあるが実行経路が無い |
| 未配線 | 実装はあるが UI・サービス・呼び出し側へ接続されていない |
| 未露出 | 機能は動いているがユーザーが設定・確認できない |
| 未完成 | 経路はあるが一部条件で破綻・フォールバックに逃げている |

5. 優先度は **効果（ユーザー価値）／コスト（実装量・リスク）** の 2 軸で S/M/L を付け、トップ 5 を選定した（§4）。

> 重要な傾向: 33 候補のうち大半は「新規アルゴリズム」ではなく**既にコンパイルされている機能への配線漏れ**だった。まず §3 の S コスト項目を片付ける方が、新規 R&D を立ち上げるより費用対効果が高い。

---

## 2. 重複・見送りの判断

### 2.1 既存計画と重複したため除外

| 候補 | 既存文档 |
|---|---|
| オートキー生成／AI キーフレーム補助 | `MILESTONE_AI_ASSISTED_KEYFRAME_GENERATION_2026-04-11.md` ほか |
| 表現値の AE 標準関数互換 | `MILESTONE_EXPRESSION_STDLIB_COMPATIBILITY_2026-04-18.md`, `MILESTONE_EXPRESSION_ENGINE_COMPLETION_2026-08-08.md` |
| ビート検出・マーカー配置 | `MILESTONE_AUTO_SUGGESTION_2026-06-02.md`, `MILESTONE_AE_PLUGIN_FEATURES_2026-07-04.md` |
| 2D リグのボーン表示 | `MILESTONE_RIG2D_BONE_KEYFRAME_ANIMATION_2026-07-25.md` |
| リアルタイム時間シフト／TimeWarp | `MILESTONE_TEMPORAL_EFFECT_HOST_FOR_TIME_DISPLACEMENT_2026-07-01.md`, `MILESTONE_TEMPORAL_EFFECTS_RD_2026-11-12.md` |
| 深度入力のエフェクト共通化 | `MILESTONE_DEPTH_LINKED_EFFECTS_2026-11-28.md` |
| プレビュー品質プリセット／動的解像度 | `MILESTONE_VIEWPORT_DYNAMIC_RESOLUTION_2026-06-27.md`, `DESIGN_INTERACTIVE_RENDER_REGION_2026-09-22.md` |
| プラグインのサブプロセス実行基盤そのもの | `MILESTONE_PLUGIN_SYSTEM_COMPLETION_2026-07-25.md`, `MILESTONE_PLUGIN_PRODUCTION_HARDENING.md` |
| SVG 書き出しの clipPath/mask | `MILESTONE_WEB_EXPORT_SVG_CSS_2026-06-16.md` |
| 形式検出とインポート許可リストの不一致 | `docs/analysis/MINOR_FORMAT_IMPORT_EXPORT_AUDIT_2026-11-20.md` |
| モーション軌跡／モーション診断／意味差分 | `MILESTONE_MOTION_TRAIL_OVERLAY_2026-11-29.md`, `MILESTONE_MOTION_DOCTOR_2026-11-29.md`, `MILESTONE_SEMANTIC_DIFF_2026-11-29.md` |

### 2.2 今回は見送った有力候補（重複ではないが 20 件を優先）

| 候補 | 根拠 | 見送り理由 |
|---|---|---|
| SSGI の albedo/emission を実際にサンプリングして色付き間接光へ | `Artifact/src/Render/ArtifactRenderLayerPipeline.cpp:3151-3157,269-271` | 価値大だがシェーダ変更＋検証が必要で L。まず §3-7 の GI 設定公開から |
| パフォーマンスプロファイラの VRAM/Decode Cache 行を実測へ | `Artifact/src/Widgets/ArtifactPerformanceProfilerWidget.cpp:481-487,546-551` | 共通 snapshot API の設計が必要で L |
| Python `_native_create_layer` のレイヤー種別拡張 | `Artifact/src/Export/Python/ArtifactPythonAPI.cpp:208-215` | 既に 3 種で動いており、他候補より優先度が低い |
| RotationTurns（「2 周 + 45°」表記）の編集露出 | `ArtifactCore/include/Geometry/RotationTurns.ixx:38-63` | S だがニッチ |
| Composition Viewer フッター 6 つの setter 配線 | `Artifact/include/Widgets/Render/ArtifactCompositionViewerFooter.ixx:23-29` | S〜M だが表示改善のみ |
| ステータスバー Console 項目の誤配線 | `Artifact/src/AppMain.cpp:7706-7708` | S だが表示上の不具合に留まる |
| テライン駆動パーティクル放出 | `tools/ParticleMirPlayground/README.md:5-9,18-28` | R&D 成果はあるが既存プリセット追加で十分 |
| Base/Detail 分離エフェクト | `experiments/MaterialSeparationLab/README.md:4,47-57` | R&D は gate 未設定（`**gate（合否閾値）は未設定**`）。評価計画が先 |
| 写真→シームレステクスチャ生成 | `experiments/SeamlessTextureLab/README.md:4,40-48` | 同上。gate 未設定で製品判断不可 |
| 3D  FBX ボーン／ゴースト表示 | `experiments/BoneVisualizerLab/BoneGeometryBuilder.cpp:29-37,66` | L。3D ビューポートの描画契約に触れる |

---

## 3. 提案一覧（20 件）

### 3.1 レンダリング／出力

**1. 最終レンダーで FXAA を有効化する**
- 根拠: `Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerFrameExecution.cpp:4805-4847` は `antiAliasingMode == 1` で `prepareFastApproximateAntiAliasing` / `applyFastApproximateAntiAliasing` を実行。`Artifact/src/Render/ArtifactRenderQueueService.cpp:8506-8511` は `revealPipeline.tempSRV()` をそのまま `mainRenderTarget` へ描画し、FXAA 呼び出しがファイル内に存在しない。
- 種別: 未配線 / 効果: 高 / コスト: S
- 重複確認: `MILESTONE_RENDER_THREAD_SEPARATION_FEASIBILITY_2026-10-16.md`, `MILESTONE_FSR1_SPATIAL_UPSCALE_RD_2026-11-17.md` はディファード記録・アップスケールの話で、Render Queue への FXAA 配線は書かれていない。

**2. 最終レンダーで MSAA 4x 設定を反映する**
- 根拠: `Artifact/include/Render/ArtifactIRenderer.ixx:794-800` に MSAA オフスクリーン生成と resolve があり、`Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerGpuResources.cpp:596-598` がプレビューにのみ確保。`ArtifactRenderQueueService.cpp:8506-8511` はシングルサンプル描画で、ファイル内に MSAA 利用箇所なし。
- 種別: 未配線 / 効果: 高 / コスト: M
- 重複確認: `MILESTONE_DOF_PROFESSIONAL_EFFECT_RND_2026-11-10.md:147,154` は resolve 契約の未検証を記録するのみ。

**3. 時間履歴スロットの明示的な解放**
- 根拠: `Artifact/include/Render/ArtifactRenderLayerPipeline.ixx:292-302` が `invalidateLayerHistory()` / `invalidateAllLayerHistory()` を公開。`Artifact/src/Render/ArtifactRenderLayerPipeline.cpp:1391-1392` でプールは 8 スロット固定、`:3454-3479` はキーごとに永続確保、`:3537-3557` に解放処理があるが**呼び出し側ゼロ**（使用方法は `ArtifactCompositionRenderControllerGpuPasses.cpp:1877,1941` の 2 か所のみ）。
- 種別: 未配線 / 効果: 高 / コスト: S
- 重複確認: `docs/` 全体で `invalidateLayerHistory|layerHistory_|temporalLayerKey` は 0 件。

**4. AccumulatorPass をトレイル／長時間露光の GPU パスとして配線**
- 根拠: `Artifact/src/Render/ArtifactAccumulatorPass.cpp:19-34` に Feedback/Decay/InputGain/BlendMode の compute HLSL、`:46-70` に PSO 初期化と `apply()` があるが、`Artifact/src` / tests / experiments に呼び出し箇所なし（CMake 登録と `.ixx` 宣言のみ）。
- 種別: 未配線 / 効果: 中 / コスト: S
- 重複確認: `docs/` 全体で `AccumulatorPass` は `.cppm`→`.cpp` 移行記録のみ（`MILESTONE_CPPM_IMPLEMENTATION_TO_CPP_CLANG_SCCACHE_2026-10-21.md:3544-3546`）。

### 3.2 エフェクト／書き出し

**5. オフスクリーン描画の EffectContext にフレームサンプラーを渡す**
- 根拠: `Artifact/src/Render/ArtifactCompositionViewDrawing.cpp:982,1004` で `ctx.sampler = nullptr` をハードコードし、`:1426,1930` で `effect->setContext()` へ渡す。一方 `Artifact/src/Effects/Rasterizer/EchoEffect.cpp:77` は `context_.sampler->sampleCurrentLayerFrameRelative(...)` を**ヌルチェックなし**で呼ぶ。実サンプラーは対話経路 `ArtifactCompositionRenderControllerRasterEffects.cpp:143` にのみ存在。
- 種別: 未配線 / 効果: 高 / コスト: M
- 重複確認: `MILESTONE_TEMPORAL_EFFECT_HOST_FOR_TIME_DISPLACEMENT_2026-07-01.md` は sampler 導入、`MILESTONE_TEMPORAL_EFFECTS_RD_2026-11-12.md` は契約とテストのみで、オフスクリーンへの配線は未計画。

**6. 最終書き出しで `isInteractive = true` を強制しない**
- 根拠: `ArtifactCompositionViewDrawing.cpp:962,992` はオフスクリーンでも `ctx.isInteractive = true`。対話側は `ArtifactCompositionRenderControllerRasterEffects.cpp:92` で `interactivePreview` から導出。`Artifact/src/Effects/Blur/GauusianBlur.cpp:265` と `BlurEffect.cpp:200` がこのフラグで品質を落とす。
- 種別: 未完成 / 効果: 高 / コスト: S
- 重複確認: `MILESTONE_VIEWPORT_DYNAMIC_RESOLUTION_2026-06-27.md`, `P0_DESIGN_NOTES_2026-09-22.md` はプレビュー側の話で、エフェクト個別の `isInteractive` は対象外。

**7. SVG インポートで clip-path / mask / use を扱う**
- 根拠: `Artifact/src/Layer/ArtifactShapeLayer.cpp:9004-9009` はコンテナを `g`/`svg`/`defs`/`symbol` のみ、`:9015-9209` は `path`/`rect`/`circle`/`ellipse`/`polygon`/`polyline`/`line` のみを処理。`clip-path`、`<mask>`、`<use>` の分岐が無く、`:9233-9244` はパーサ結果をそのまま追加するだけ。
- 種別: 未実装 / 効果: 高 / コスト: M
- 重複確認: `MILESTONE_WEB_EXPORT_SVG_CSS_2026-06-16.md` は書き出し側、`MILESTONE_VECTOR_LAYER_IMPORT_2026-03-25.md` はベクタ取込全般で clip/mask/use の読込は未計画。

### 3.3 音声／プラグイン

**8. AVSyncBridge を再生サービスへ接続する**
- 根拠: `Artifact/src/AVSync/AVSyncBridge.cpp:43,56,87` に構築・`syncFrame()`・ドリフト補正があり、`:67-68` で `AudioClockProvider::reportAudioTime/reportVideoTime` を呼ぶ。`Artifact/` 全体を grep してもモジュール宣言・CMake 登録以外の利用箇所が無く、`Artifact/src/Service/ArtifactPlaybackService.cpp:919-933` は生の clock lambda だけを渡す。
- 種別: 未配線 / 効果: 高 / コスト: M
- 重複確認: `docs/bugs/AUDIO_PLAYBACK_SYSTEM_ISSUES_2026-03-27.md:115,230` は一般的な要望で、既存クラスが孤立している指摘は無い。

**9. AudioMixerChannelStrip の FX チェーンをコアバスへ反映する**
- 根拠: `Artifact/src/Audio/ArtifactAudioMixer.cpp:296-299` の `addEffect()` は ID を `effectChain_` へ append するだけで、 effect 生成も `coreBus_->addEffect()` もしない。`:316-318` はその文字列リストを返すだけ。`Artifact/src/Widgets/ArtifactCompositionAudioMixerWidget.cpp:410` は未使用を明記し、実 FX は `ArtifactCompositionAudioMixerPresentation.cpp:710` が直接コアバスへ追加する。
- 種別: 未配線 / 効果: 中 / コスト: S
- 重複確認: `MILESTONE_MULTICHANNEL_AUDIO_OUTPUT_2026-07-02.md:224` はストリップが `AudioBus` を持つと述べるのみ。

**10. サブプロセスプラグインをレジストリへ登録する**
- 根拠: `Artifact/src/Plugin/PluginLoader.cpp:177-235` の `loadSubprocessPlugin()` はサンドボックス起動と `result.success` 設定のみ。DLL 経路（`:128-129` の `registry.registerPlugin(pd)`、`:138-140` の `onPluginLoaded(...)`）に対応する処理が無い。`Artifact/src/Plugin/PluginLayerFactory.cpp:95` が `DllInProcess` を固定するため `:259-264` のサブプロス分岐は通常到達しない。
- 種別: 未配線 / 効果: 高 / コスト: M
- 重複確認: `MILESTONE_PLUGIN_PRODUCTION_HARDENING.md:17` は固定値を指摘する alone、`loadSubprocessPlugin` 内の登録漏れは未記載。

### 3.4 Core／アニメーション

**11. オーディオからキーフレームへの焼き込み**
- 根拠: `ArtifactCore/src/Animation/KeyframeEditingTools.cpp:248-318` が `AudioSegment` の RMS/peak をキーフレーム列へ変換する `audioToKeyframes()` を実装（宣言 `ArtifactCore/include/Animation/KeyframeEditingTools.ixx:71-79`）。`Artifact/` に `import Animation.KeyframeEditingTools;` が無く、タイムライン／アニメーションメニューからの呼び出しも無い。
- 種別: 未配線 / 効果: 高 / コスト: M
- 重複確認: `MILESTONE_BEHAVIOR_DRIVEN_PROPERTY_MOTION_2026-07-05.md` はライブ音声バインディングで、焼き込みは別機能。

**12. 既存キーをテンポグリッドへスナップ**
- 根拠: `ArtifactCore/include/Animation/KeyframePatternGenerator.ixx:448-451` は「Phase 0 は検出と量子化のみ、マーカー／スナップ UI は後フェーズ」と明記。`BeatGrid::quantizeFrame()`（`:468-487`）と `KeyframeEditingTools::quantizeToBeat()`（`KeyframeEditingTools.cpp:435-464`）は実装済みだが tests 専用で、`Artifact/src/Widgets/Timeline/KeyPatternDialog.cpp:355` は素の `generate()` しか呼ばない。
- 種別: 未配線 / 効果: 中 / コスト: S
- 重複確認: `MILESTONE_TIME_WARP_CURVE_2026-07-07.md:84` は Beat Sync を明示的に後回しにしており、既存キーの量子化配線は未計画。

**13. 構造化されたコンポジション検索 UI**
- 根拠: `Artifact/include/Composition/ArtifactFindCompositionQuery.ixx:101-254` に名前・解像度範囲・FPS 範囲・再生時間範囲・ソート指定を含む完全なクエリ型があり、`Artifact/src/Composition/ArtifactCompositionManager.cpp:108-136` が `search()` を実装（ただし `sortField/sortOrder` は無視）。UI は `ArtifactProjectManagerWidget.cpp:4625` で `findComposition(id)` のみを使用。
- 種別: 未露出 / 効果: 中 / コスト: S
- 重複確認: `MILESTONE_TIMELINE_LAYER_SEARCH_2026-03-28.md` はレイヤー検索、`MILESTONES_BACKLOG.md:1653-1656` はアセットブラウザ検索で、コンポジション検索は未計画。

**14. カスタム式関数を実行時に登録可能にする**
- 根拠: `ArtifactCore/include/Script/Engine/Func/BuiltinManager.ixx:42-61` に `registerFunction/removeFunction/callFunction/listFunctions` の完全なレジストリがあるが、`import Script.Builtin.Manager;` の利用箇所ゼロ。`ArtifactCore/src/Script/Expression/ExpressionEvaluator.cpp:633-689` は独自のクローズド標準関数表をハードコードし、橋渡しが無い。
- 種別: 未配線 / 効果: 中 / コスト: S
- 重複確認: `MILESTONE_EXPRESSION_SYSTEM_2026-03-29.md`, `MILESTONE_EXPRESSION_STDLIB_COMPATIBILITY_2026-04-18.md`, `MILESTONE_EXPRESSION_ENGINE_COMPLETION_2026-08-08.md` は AE 標準関数の互換・完成で、ホストが関数を追加する仕組みは未計画。

### 3.5 UI／既存機能の到達性

**15. Project Health Dashboard / Problem View をドックとして公開**
- 根拠: `Artifact/src/Widgets/ArtifactProjectHealthDashboard.cpp:117-121,419` と `Artifact/src/Widgets/ArtifactProblemViewWidget.cpp:336,474-505` は完全な QWidget と `refresh()` / `setProject()` / diagnostics 読込 / ナビゲーションを実装。`Artifact/` 全体で `new ArtifactProjectHealthDashboard` / `new ArtifactProblemViewWidget` が無く、`AppMain.cpp:7755-7821,8199-8250` のドック登録にも無い。
- 種別: 未露出 / 効果: 高 / コスト: S
- 重複確認: `MILESTONE_PROJECT_HEALTH_PROBLEM_VIEW_PHASE1_EXECUTION_2026-05-12.md` は接続済み前提で描写し、登録自体は提案していない。

**16. Snapshot Compare をドックとして公開**
- 根拠: `Artifact/src/Widgets/ArtifactSnapshotCompareWidget.cpp:207,421,449,470,491,523,626,641,658` に比較・A/B 復元・ブランチ・マージ・keep ours/theirs・diff が実装済み。`new ArtifactSnapshotCompareWidget` の呼び出しが無く、`AppMain.cpp:7755-7821` に登録が無い。
- 種別: 未露出 / 効果: 高 / コスト: S
- 重複確認: `MILESTONE_LIGHTWEIGHT_VCS_AND_LAYER_VARIANTS_2026-04-17.md`, `MILESTONE_OPERATION_IR_AND_REVISION_DAG_2026-10-01.md:25`, `MILESTONE_SEMANTIC_DIFF_2026-11-29.md` は別 UI／前提として言及するのみ。

**17. テンプレートパラメータの編集を書き戻す**
- 根拠: `Artifact/src/Widgets/ArtifactTemplateParametersWidget.cpp:24-26,58-75,84-87` はツリーを編集可能にし、編集後の `parameters()` / `document()` を返す。`Artifact/src/Widgets/ArtifactInspectorWidget.cpp:1989-2019` は `setParameters/setDocument` のみで、getter を読む箇所が存在しない（入力が次の refresh で捨てられる）。
- 種別: 未配線 / 効果: 高 / コスト: M
- 重複確認: `MILESTONE_MOTION_GRAPHICS_TEMPLATE_2026-06-01.md:96` は表示・編集済みと記述し、書き戻し経路の欠落は指摘していない。

### 3.6 研究済みだが製品化されていない機能

**18. 深度連動のフラッシュ／ストロボフィル**
- 根拠: `experiments/GlowLab/README.md:83-103`（`flash_fill_lab` / `flash_video_lab` / JSON プリセット受け渡し）と `experiments/GlowLab/RESEARCH_NOTES.md:543-557`（60 フレーム・ネイティブ解像度の fill 指標、Depth Anything V2 による被写体優先フラッシュ）。製品側は `ArtifactCore/include/ImageProcessing/StrobeLight.ixx:11-27` が時間的な ON/OFF のみで、`Artifact/include/Effects/ArtifactCreativeEffects.ixx:21-262` に Flash エフェクト登録が無い。
- 種別: 未実装 / 効果: 中 / コスト: L
- 重複確認: `MILESTONE_ATMOSPHERIC_GLOW_BLUR_RD_2026-11-12.md:37` は別文脈の観測、`MILESTONE_LAYER_EFFECT_ENVELOPE_2026-06-19.md:224` は既存エフェクトのプリセット名のみ。

**19. 動きに追従するディザ位相（content-lock）**
- 根拠: `experiments/PencilPrintLab/rd10_continuous_threshold.py:56-75` は content-lock の整列 MAE `0.00000000` に対し screen-lock は `0.125〜0.148`。`docs/analysis/INSIGHT_ARCHIVE_2026-11-20.md:7-12` も補正済み参照値を記録。製品側 `Artifact/src/Effects/Dithering/DitheringEffect.cpp:58-59` は `dtid.xy` 由来の画面位相固定、`Artifact/include/Effects/Dithering/DitheringEffect.ixx:30-33,46-47` に lock 設定が無い。
- 種別: 未実装 / 効果: 中 / コスト: M
- 重複確認: `IMAGE_RND_PRIORITY_PORTFOLIO_2026-11-16.md:40-43`, `MILESTONE_NEW_IMAGE_RND_IDEAS_2026-11-16.md:41-43` は「合否 gate・製品性能は未評価」の R&D 項目で、製品化は未計画。
- 注意: 数値は座標位相の挙動であり、見た目の優劣の承認ではない（`IMAGE_RND_PRIORITY_PORTFOLIO_2026-11-16.md:43`）。

**20. カメラフラスタムの表現モデル切替（Compact / Nuke / Cinema）**
- 根拠: `experiments/CameraFrustumViewportLab/README.md:13-23,79` と `EVALUATION_PLAN.md:64-70` で 3 モデルの目視比較と同一ファーゲート幅（4.9152）を確認。製品側は `Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerOverlays.cpp:1579-1587` が `buildCameraFrustumVisual()` による単一表現で、`Artifact/include/Widgets/Render/ArtifactCompositionRenderController.ixx:876` にスタイル設定が無い。
- 種別: 未実装 / 効果: 中 / コスト: M
- 重複確認: `MILESTONE_CAMERA_PROJECTION_2026-03-31.md`, `MILESTONE_CAMERA_OVERLAY_EXPERIMENT_2026-04-02.md:66-76`, `MILESTONES_BACKLOG.md:1124-1125` はトグル／オーバーレイ追加で、表現モデルの切替は未計画。

---

## 4. トップ 5 と優先度

| # | 提案 | 効果 | コスト | 選定理由 |
|---|---|---|---|---|
| 5 | オフスクリーン EffectContext の sampler 配線 | 高 | M | ヌル deref の可能性があり、プレビューと書き出しが異なる。品質以前に正しさの問題 |
| 1 | 最終レンダーで FXAA を有効化 | 高 | S | 既存 PSO を呼ぶだけ。ユーザー設定が書き出しで無視されている |
| 3 | 時間履歴スロットの明示的解放 | 高 | S | レイヤー追加／削除 8 回で時間系エフェクトが黙って劣化する |
| 8 | AVSyncBridge を再生へ接続 | 高 | M | ドリフト補正コードが孤立しており、長時間再生の音ズレが放置されている |
| 15 | Health Dashboard / Problem View の公開 | 高 | S | 完成した診断 UI がアプリから到達できない |

次点: 6（最終書き出しの品質強制解除・S）、10（サブプロセスプラグイン登録・M）、17（テンプレート書き戻し・M）、16（Snapshot Compare 公開・S）、11（音声→キー・M）。

**推奨順**: まず S コストの #1 / #3 / #6 / #15 / #16 をまとめて片付け、次に M の #5 / #8 / #10 / #11 / #12 へ。R&D 由来の #18〜#20 は `docs/technical/IMAGE_EFFECT_RND_EVALUATION_RULES.md` に従い、評価計画を先に固定する。

---

## 5. 第 3 波の追加サーベイ（2026-11-29・調査のみ）

全 33 件をファイル化した後、残ギャップを 1 回だけ追加走査した（`Artifact/src` の "not wired / not connected / no caller" 系コメント、`docs/` との照合）。

| 候補 | 根拠 | 判定 |
|---|---|---|
| Detached Task の AI モード（自然言語 → CommandIR） | `Artifact/src/Service/ArtifactDetachedTaskService.cpp:448-462` に「AI mode, which is not wired for detached execution yet」コメント。JSON 以外は `UNPARSED_COMMAND` で失敗 | `MILESTONE_DETACHED_TASK_2026-09-20.md:53` が「AI モードは次段」と言及済みで、具体設計は未作成。**新規ファイルは作らず、既存マイルストーンの続きとして扱う** |

その他のヒット（AEP/MOGRT import、headless render executor、OFX 関連の未実装箇所）は `MILESTONE_DCC_INTEROP_2026-06-28.md` / `MILESTONE_OUT_OF_PROCESS_RENDER_CRASH_RECOVERY_2026-11-20.md` / `MILESTONE_PLUGIN_PRODUCTION_HARDENING.md` 等で既に計画済みのため除外した。よって第 3 波として新たにファイル化すべき候補は**0 件**と判定する（無理に候補を増やして重複を乱立させない）。

## 6. 未検証・注意

- 本提案は静的読解に基づく。実行時の挙動・性能・画像品質は未検証。呼び出し箇所ゼロの判定は `Artifact/` 配下の grep に依存し、動的ロードやリフレクション経由の利用は取りこぼしている可能性がある。
- 実装前に AGENTS.md の禁止事項（新規シグナル／スロット、`QImage` / `QPainter` の本流採用、QtCSS、`QColorDialog`、ホットパスの大容量確保）を満たすか確認すること。
- `experiments/` 由来の候補のうち MaterialSeparationLab / SeamlessTextureLab は README に「gate（合否閾値）は未設定」と明記されており、製品判断の根拠に使ってはならない（`docs/technical/IMAGE_EFFECT_RND_EVALUATION_RULES.md`）。
- `docs/planned/` は約 700 件あり、本稿の重複確認はキーワード照合ベース。着手前に該当テーマの文書を再度確認すること。
