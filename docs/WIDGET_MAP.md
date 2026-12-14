# Widget Map

**最終更新:** 2026-12-14

このファイルは、Artifact の主要ウィジェットの表示名、コード上の名前、役割を AI と人間の両方がすぐ確認できるようにするための一覧です。

画面モックアップの一覧は [UI Design Mockup Catalog](design/README.md) を参照してください。

## Main Window

- `ArtifactMainWindow`
  アプリ全体のメインウィンドウ。dock 配置、タブ化、ステータス表示をまとめる。
- `DockStyleManager`
  QADS のアクティブタブ装飾や glow を管理する。
- `StudioSectionStack`
  単純な縦積み専用の軽量コンテナ。可視な子、spacing、contents margins、単一または少数の expanding child を直接配置し、複雑な `QBoxLayout` ネストを避ける。

## Project / Inspector

- `ArtifactRenameDialog`
  Composition、Layer、Project Item の小型名称変更ダイアログ。入力と検証結果だけを返し、実際の変更は既存 Project Service／Undo command に委譲する。
- `ArtifactProjectManagerWidget`
  左側の Project パネル。コンポジションやアセットの一覧管理。
- `ArtifactAssetBrowser`
  左側の Asset Browser。ファイル探索、サムネイル、favorites、recent sources、Project View への選択同期を担当する。
- `ArtifactMediaImportPickerDialog`
  Import前のファイル探索、対応種別フィルター、複数選択、連番候補の展開を担当する専門ピッカー。Project登録やコピーは行わない。
- `ArtifactImportAssetsDialog`
  Media Import Pickerで選択済みのパスをグループ確認し、Project/Assetsへのコピー対象を確定する。ファイル探索は担当しない。
- `ArtifactLutColorReferencePickerDialog`
  Color Science Panelから開くLUTライブラリ選択ダイアログ。built-in／ファイルLUTの探索、検索、互換性詳細、外部LUTの選択を担当し、実際のロードはColor Science Managerへ委譲する。
- `ArtifactProjectOpenPickerDialog`
  recent project の検索・タイル選択とSystem Picker fallbackを担当するOpen Project専用ダイアログ。load、migration、health／missing-source検証、recent更新はProject Serviceの責務として委譲する。
- `RenderDestinationPickerDialog`
  Render Output Settings内の保存先・base name・version・frame token・衝突回避を担当するローカルなdestination picker。format／codec／frame rangeとRender Queue mutationには介入しない。
- `RelinkCandidatePickerDialog`
  Asset Browserの候補検索結果を比較し、score、path、候補理由、連番一致数を読んで採用するための専用ダイアログ。候補rankingとrelink適用は既存Project Service／Undo commandへ委譲する。
- `ArtifactInspectorWidget`
  右側の Inspector パネル。現在のコンポジション / レイヤー概要を担当する。Components / Effects / Properties は独立ドックとして扱う。
- `Tracker` (`ArtifactCompositionEditor::trackerPanelWidget()`)
  右側の独立 Tracker ドック。Point／Planar セッション、解析、品質確認、結果適用を担当する。Composition Viewport は追跡形状の表示・直接編集だけを担当する。
- `ArtifactComponentTabSurface`
  右側の独立 Components ドック。レイヤーコンポーネントの追加、選択、並べ替え、詳細編集を担当する。
- `ArtifactEffectTabSurface`
  右側の独立 Effects ドック。effect stack、pipeline stage、enable、mask、preset、詳細編集を担当する。
- `ArtifactCompositionAudioMixerWidget`
  現在コンポジションの音声レイヤー用ミキサー。

## Composition Viewer

- `Filmstrip View` (`createFilmstripWidget`)
  Timeline と同じ下部ドック群にある前後フレーム確認パネル。前後 1〜3 枚、間隔、playhead 追従、クリックでの一時停止／フレーム移動を提供する。Playback Service の RAM キャッシュを 160×90 の固定サムネイルへ縮小して表示し、キャッシュのないフレームは未取得表示とする。パネル内の preview は前後 1 step の onion skin（不透明度指定）、参照 offset 指定の並列／差分比較、表示ズームを持つ。表示の合成は固定 float buffer で行い、VP 自体は変更しない。未取得フレームの独立生成は未実装。既定では非表示。
- `ArtifactContentsViewer`
  画像 / 動画 / 音声 / 3D model / source-final-compare を横断する閲覧 surface。比較・履歴・inspection はここで扱うが、composition 編集本体ではない。
- `ArtifactCompositionEditor`
  コンポジションビューア本体。再生、停止、ズーム、フィットなどを持つ。

## Color / Image Inspection

- `ArtifactColorSciencePanel`
  Color Science と live Scopes の統合面。スコープの最新プレビューからカーソル位置の画素値を表示し、Scopes のコンテキストメニューから選択したフレームの 2D 空間周波数を明示的に解析する。

## AI / Assistant

- `ArtifactAIAssistantWidget`
  ChatGPT / OpenCode のデスクトップアプリ風フローティング窓。会話バブルと下部コンポーザを持ち、モック応答（定型の提案文を生成）から「提案 → 承認して実行 → Undo可能に実行」の流れを `WorkspaceAutomation` 経由で実動する。起動時は非表示で、View > Window Panels から呼び出す。本物の LLM 接続は `ArtifactAICloudWidget` 側で設定する。
- `ArtifactAICloudWidget`
  Cloud AI の会話 UI。右ドックではなく独立したフローティング窓として開く（ChatGPT / OpenCode のデスクトップアプリ風）。起動時は非表示で、View > Window Panels から呼び出す。送信や会話履歴を扱い、接続設定・ツール・MCP の詳細は既定では隠したペインにまとめる。ツール実行は承認モード（Ask Every Time / Auto-Approve / YOLO）を経て `WorkspaceAutomation` 経由で Undo 可能に実行される。

## Tasks / Detached

- `ArtifactDetachedTaskTray`
  Detached Task の浮動トレイ。タスク投入で自動展開し、全完了で小さなバッジに畳む。`Qt::Tool` + `WA_ShowWithoutActivating` の非アクティブ化ウィンドウで、作業中のフォーカスとビューを奪わない。ドックではなくトップレベル窓として扱う。
- `ArtifactDetachedTaskService`
  Detached 実行の唯一の窓口。CommandIR を UI スレッドで 1 件ずつ到着順に直列実行し、ビューポート操作中・モーダル表示中は Deferred、削除系は承認待ちでトレイに滞留させる。実行前後でアクティブコンポジションを退避・復元し、表示を切り替えない。
- `ArtifactDetachedTaskTray` の表示トグルは View メニューの `Detached タスク`（`ShortcutId::ViewDetachedTasks`、既定は未割当て）から行う。

## Responsibility Boundaries

- `ArtifactContentsViewer`
  内容閲覧と比較の担当。composition editor の代替ではない。
- `ArtifactAssetBrowser`
  ファイル探索とプロジェクト素材の参照窓口。Project View との selection sync までは担当するが、composition 編集責務は持たない。
- `ArtifactCompositionEditor`
  composition 編集と viewport 操作の担当。Contents Viewer の比較導線とは別責務。
- `Tracker`
  tracking session／analysis／quality／apply の担当。Viewport toolbar や描画 surface に解析操作を持ち込まない。
- `ArtifactCompositionEditor`
  editor shell / playback controls / surface orchestration の担当。

## Composition Subregions

- `ArtifactCompositionEditor`
  - shell / playback / surface routing
- `ArtifactCompositionRenderWidget`
  - viewport drawing / overlay drawing / direct manipulation surface
- `ArtifactContentsViewer`
  - compare / inspect / presentation surface
- `ArtifactCompositionAudioMixerWidget`
  - audio lane / meter / gain / mute surface
- `Viewport.Composition`
  - select / move / rotate / scale / fit / pan / zoom
- `Overlay.Composition`
  - guides / HUD / snap hints / transform handles
- `Construction.Layer`
  - renderless construction geometry / annotations / safe-area / orbit-guide surface. line / circle / grid / note をまとめる作業レイヤーで、parenting と animation を許すが、final render には出さない。
- `Modal.Transform`
  - drag-based transform session
- `Modal.Mask`
  - mask edit session
- `Modal.Pen`
  - roto / pen edit session
- `Modal.PlaybackScrub`
  - scrub / frame step session
- `Modal.ViewportNavigate`
  - pan / zoom navigation session
- `ArtifactTimelineWidget`
  タイムライン全体の orchestration 担当。左ペインの `ArtifactLayerPanelWidget` と右ペインの track 表示を束ねる。
- `ArtifactLayerPanelWidget`
  タイムライン左ペインの担当。レイヤー列と行操作に限定し、composition/preview の責務は持たない。
- `ArtifactPropertyWidget` / `PropertyEditor`
  property row と編集 UI の担当。Properties は current-layer editor、Components / Effects は各専用面から埋め込み利用する。row chrome、pick-whip、reference linking の入口はここへ寄せる。
- `ArtifactLayerEditorWidget`
  Layer Solo View の編集 viewport 本体。描画、入力、shape / mask / transform の直接編集を担当する。旧 `ArtifactLayerEditorWidgetV2` / `Artifact.Widgets.RenderLayerWidgetv2` は互換名としてのみ残す。

## Timeline

- `ArtifactTimelineWidget`
  タイムライン全体を束ねる親ウィジェット。左ペイン、右ペイン、同期、playhead をまとめる。
- `ArtifactDopeSheetWidget`
  timeline-adjacent な Dope Sheet 専用面。複数 property の keyframe 一覧と時間編集に寄せる。
- `ArtifactAnimationTimelineWidget`
  選択レイヤーのキー時刻クラスタを `ENTER` / `IDLE` / `ANIMATE` / `EXIT` の意味区間として扱う独立ドック。区間境界のドラッグは、含まれるプロパティキーを単一 Undo 操作で比率リタイムする。
- `ArtifactAudioMiniWidget`
  コンポジション内の音声波形、推定 Beat / Section、transient cue を常駐表示する独立ナビゲーションドック。波形クリック／前後 Beat seek、Transient marker 一括追加、4 Beat ごとの marker 追加を担当し、ミキサーや本格的な音声編集は担当しない。
- `ArtifactHistoryTimelineWidget`
  Undo 履歴を編集工程として表示する独立ドック。User / AI / Checkpoint の分類、Checkpoint ノード追加、分岐した redo 状態、非破壊の状態 inspection、明示的な選択地点への復元を担当する。Source Patch History は別タブとして責務を分離する。
- `ArtifactLayerPanelWidget`
  タイムライン左ペイン。レイヤー名、親、ブレンド列などを持つ独自ツリーパネル。
- `ArtifactTimelineNavigatorWidget`
  タイムライン右上の細いバー。表示範囲を調整するタイムナビゲーター。
- `ArtifactTimelineScrubBar`
  タイムナビゲーターの下にある RAM preview cache の可視化バー。緑色でキャッシュ済み範囲を示す。旧スクラブ用途は現在は使わない。
- `ArtifactWorkAreaControlWidget`
  ワークエリアの IN/OUT 範囲を編集するバー。
- `ArtifactTimelineTrackPainterView`
  タイムライン右下の正規 owner-draw surface。クリップ、キーフレーム、audio waveform、playhead を描画する。
- `TimelineTrackView`
  旧 QGraphicsView 系の互換 / 退役候補。既存の legacy reference が残る場合のみ参照する。
- `TimelinePlayheadOverlay`
  右ペイン上に重なる赤い縦棒のオーバーレイ。

## Timeline Reading Order

タイムライン系のマイルストーンや責務を追うときは、まず次を参照する。

- [MILESTONE_TIMELINE_INDEX_2026-04-22.md](planned/MILESTONE_TIMELINE_INDEX_2026-04-22.md)
- 右ペインの表示責務は `M-TL-11`
- キーフレーム編集の本筋は `M-TL-5` と `M-TL-7`
- transform 系の掘り下げは `MILESTONE_TIMELINE_TRANSFORM_KEYFRAME_EDITING_2026-04-12.md`

## Timeline Subregions

- `ArtifactTimelineWidget`
  orchestration / routing / playhead sync / subregion registration の親。
- `ArtifactDopeSheetWidget`
  dope sheet rows / keyframe summary / property-spanning timing view の担当。
- `ArtifactLayerPanelWidget`
  left tree / row operations / mask / matte / shy / hide の担当。
- `ArtifactTimelineNavigatorWidget`
  visible range / zoom window / viewport navigation の担当。
- `ArtifactTimelineScrubBar`
  RAM preview cache range / cache occupancy の担当。
- `ArtifactWorkAreaControlWidget`
  in/out range editing / work area span の担当。
- `ArtifactTimelineTrackPainterView`
  right-side editing surface / track content / keyframe lane / waveform の担当。
- `TimelineTrackView`
  legacy compatibility layer / scene-based reference の担当。

## Render / Queue

- `RenderQueueManagerWidget`
  レンダーキュー管理パネル。ジョブ一覧、出力先、フレーム範囲、詳細設定ダイアログ導線を持つ。
- `ArtifactRenderCenterWindow`
  Render Queue を独立ウィンドウとして扱うトップレベル画面。現状は `RenderQueueManagerWidget` を内包するシェル。
- `ArtifactRenderOutputSettingDialog`
  コーデック、解像度、fps、ビットレートなどの詳細出力設定ダイアログ。
- `ArtifactDeliveryReadinessWidget`
  レンダーキューの出力設定とコンポジション別プロジェクト診断をまとめ、納品前の blocked / review / ready 状態を確認するドック。明示更新または表示時に既存のキュー・診断 API を読み、レンダー実行や診断編集は行わない。

## Debug / Diagnostics

- `ArtifactDebugConsoleWidget`
  低コストな診断テキストの受け皿。frame summary、queue summary、error report の fallback 表示を担当する。
- `ProfilerPanelWidget`
  パフォーマンス要約と補助トレースの表示面。frame debug の timing summary に加えて trace hotspots / lock depth / mutex chains を読む窓口。
- `AppDebuggerWidget`
  state / trace / frame / diagnostics / export を束ねる内蔵デバッガの総合 surface。`particleState / videoState / textState / blendState / glyphState` の診断語彙と export text を揃える。`App Internal Debugger` の入口。
- `FrameDebugViewWidget`
  1 フレーム固定、pass / resource / attachment の検査、compare / step / export を扱う内蔵フレームデバッグ面。`App Internal Debugger` の frame タブに対応する。
- `FramePipelineViewWidget`
  フレームごとの Pass DAG / lifetime / hazard を常時見る構造可視化ビュー。RenderDoc よりも構造追跡寄りの面。
- `FrameResourceInspectorWidget`
  任意テクスチャ / RT / buffer をライブ表示する常時 inspector。MIP / slice / pixel inspect を担当する。
- `FrameStateDiffWidget`
  前フレームとの差分と壊れ始めた瞬間を読む差分ビュー。
- `TraceTimelineWidget`
  `TraceRecorder` の生イベントを thread lane で描くタイムラインビュー。lock / scope / crash の流れと mutex chain を見るための面。
- `FrameDebugDock`
  `FrameDebugViewWidget` を dock 化したもの。既存の app debugger surface から開ける前提。
- `FrameDebugController`
  capture / compare / bundle export の状態をまとめる制御層。表示責務は持たない。

## Software Render Test

- `ArtifactSoftwareRenderTestWidget`
  既存のソフトウェアレンダリング診断ウィジェット。3D キューブと画像オーバーレイの合成確認用。
- `ArtifactSoftwareCompositionTestWidget`
  現在または選択したコンポジションをソフトウェア合成で簡易プレビューする検証ウィジェット。
- `ArtifactSoftwareLayerTestWidget`
  現在または選択したレイヤーを単体で検証するソフトウェアレンダリング用ウィジェット。blend / opacity / offset / scale / rotation を sandbox で触る。

## Naming Notes

- 赤い縦棒
  UI 用語では `シークバー`。コード上では主に `playhead` として扱う。
- タイムライン右上の細いバー
  UI 用語では `タイムナビゲーター`。
- タイムナビゲーターの下の横棒
  UI 用語では `キャッシュバー`。旧名は `スクラブバー`。
- 太い範囲バー
  UI 用語では `ワークエリアバー`。実体は `ArtifactWorkAreaControlWidget`。
- 右下の編集面
  UI 用語では `タイムライン本体` または `レイヤー編集領域`。コード上の現在の正規名は `ArtifactTimelineTrackPainterView`、`TimelineTrackView` は legacy / compatibility 名として扱う。

## Timeline Range Notes

- `time.inPoint` / `time.outPoint`
  タイムライン上でのレイヤーの有効範囲。右側のバー編集はこの 2 つを書き換える。
- `time.startTime`
  レイヤー内容のソース側オフセット。タイムライン上の表示可否そのものではなく、必要に応じて開始位置の調整に使う。
- 右側のクリップ移動は `inPoint/outPoint` の移動、端のリサイズは `inPoint/outPoint` のトリムとして扱う。
- `isActiveAt()`
  現在は `inPoint <= frame < outPoint` で判定する。描画経路はこの判定に従う前提。

## AI Shorthand

AI への指示や短いメモでのみ使う略語。人間向けの正式名は文書や UI では残す。

- `Composition Editor` = `CE`
- `Timeline` = `TL`
- `Mask Path` = `MP`
- `Mask Handle` = `MH`
- `Motion Path` = `MOTION`
- `Selection Rect` = `SELRECT`
- `Debug Probe` = `DBG`

## Primary Entry Points

- `Artifact/src/AppMain.cpp`
  主要 dock / widget の生成と接続。
- `Artifact/src/Widgets/ArtifactTimelineWidget.cpp`
  タイムライン構造と相互同期の中枢。
- `Artifact/src/Widgets/Menu/ArtifactTestMenu.cpp`
  テスト系ウィジェットの起動メニュー。

## Responsibility Boundaries Addendum

- `ArtifactDebugConsoleWidget`
  テキストベースの診断窓口。詳細な frame inspection そのものは持たない。
- `ProfilerPanelWidget`
  timing / performance の要約窓口。pass / resource の完全検査は `FrameDebugViewWidget` 側に寄せる。trace hotspots と mutex chains もここに集約する。
- `AppDebuggerWidget`
  app-level の統合診断 surface。state / trace / frame / diagnostics を1画面で読む。
- `FrameDebugViewWidget`
  frame 固定、pass / resource / attachment 検査、compare / scrub / step / export を担当する。
- `FrameDebugController`
  capture 状態、比較対象、bundle export を管理する。レンダリング自体は担当しない。
- `FramePipelineViewWidget`
  pass DAG / lifetime / hazard の構造可視化を担当する。結果画像は主題ではない。
- `FrameResourceInspectorWidget`
  ライブ resource の常時監視を担当する。snapshot 専用ではない。
- `FrameStateDiffWidget`
  フレーム差分と change log を担当する。壊れた瞬間の当たりを付ける。
- `TraceTimelineWidget`
  スレッド lane ごとの trace event 可視化を担当する。`TraceRecorder` の出力を生で読む。mutex chain と crash の確認窓口も兼ねる。

## Shortcut Context Notes

- `ArtifactTimelineWidget`
  タイムラインの context router。左ペイン / 右ペイン / ナビゲータ / スクラブ / ワークエリアをまとめる。
- `ArtifactLayerPanelWidget`
  left-side keymap の owner。row select / rename / hide / mask / matte を担当する。
- `ArtifactTimelineNavigatorWidget`
  visible range drag の owner。zoom window と viewport navigation を担当する。
- `ArtifactTimelineScrubBar`
  preview cache visibility の owner。scrub 導線はここではなく track / timeline 側に寄せる。
- `ArtifactWorkAreaControlWidget`
  work area in/out の owner。drag で範囲を詰める操作を担当する。
- `ArtifactTimelineTrackPainterView`
  right-side timeline keymap の owner。clip / keyframe / playhead / selection の直接操作を担当し、focus中は `Panel.Timeline.Right` contextを明示する。
- `TimelineTrackView`
  right-side legacy keymap / scene compatibility の owner。

## Composition Shortcut Notes

- `ArtifactCompositionEditor`
  editor shell / playback / toolbar / transport の context router。
- `ArtifactCompositionRenderWidget`
  viewport / overlay / direct manipulation の owner。
- `Construction.Layer`
  editor-only construction surface の context。
- `ArtifactCompositionAudioMixerWidget`
  audio lane / gain / mute / solo の owner。
- `Viewport.Composition`
  direct manipulation の基本 context。
- `Overlay.Composition`
  guides / HUD / snap hints の context。
- `Modal.Transform`
  変形中の一時 context。
- `Modal.Mask`
  mask edit 中の一時 context。
- `Modal.Pen`
  roto / pen edit 中の一時 context。
- `Modal.PlaybackScrub`
  playback scrub 中の一時 context。
- `Modal.ViewportNavigate`
  pan / zoom / view navigation 中の一時 context。
## Timing Event View

- `TimingEventView`
  Lightweight event and timing editor view for cue strips, playhead scrubbing, and compact selection. Use this when the task is event timing rather than full layer/timeline orchestration.

## Shortcut Context Map

Blender 風の keymap routing を進めるときは、以下の context 名を基準にする。

### Composition

- `ArtifactCompositionEditor`
  - `Workspace.Composition`
  - `Viewport.Composition`
  - `Overlay.Composition`
  - `Construction.Layer`
  - `Modal.Transform`
  - `Modal.Mask`
  - `Modal.Pen`
- `ArtifactCompositionRenderWidget`
  - `Viewport.Composition`
  - `Overlay.Composition`
  - `Construction.Layer`
  - `Modal.Transform`

### Timeline

- `ArtifactTimelineWidget`
  - `Workspace.Timeline`
  - `Panel.Timeline.Left`
  - `Panel.Timeline.Right`
  - `Modal.Scrub`
  - `Modal.KeyframeEdit`
- `ArtifactLayerPanelWidget`
  - `Panel.Timeline.Left`
  - `Panel.LayerTree`
  - `Modal.Mask`
  - `Modal.Matte`
- `ArtifactTimelineNavigatorWidget`
  - `Panel.Timeline.Navigator`
- `ArtifactTimelineScrubBar`
  - `Panel.Timeline.Scrub`
- `ArtifactWorkAreaControlWidget`
  - `Panel.Timeline.WorkArea`

### Project / Asset / Inspector

- `ArtifactAssetBrowser`
  - `Panel.AssetBrowser`
  - `Modal.Rename`
  - `Modal.Import`
- `ArtifactProjectManagerWidget`
  - `Workspace.Project`
  - `Panel.ProjectTree`
- `ArtifactInspectorWidget`
  - `Panel.Inspector`
  - `Modal.PropertyEdit`
  - `Modal.EffectEdit`

### Playback / Global

- `ArtifactPlaybackShortcuts`
  - `Workspace.Playback`
  - `Modal.PlaybackScrub`
  - `Ctrl+G` = `Go to Frame`
  - `Ctrl+Alt+M` = `Clear All Markers`
- `Global`
  - `Global`
  - `Dialog.ShortcutEditor`

## Shortcut Baseline

Blender 風の routing を最初に導入するときの代表キー。

- `Global`
  - `Ctrl+Z` / `Ctrl+Shift+Z`
  - `Ctrl+S` / `Ctrl+Shift+S`
  - `Ctrl+O`
- `Workspace.Composition`
  - `Space`
  - `Home` / `End`
  - `M` / `Alt+M`
- `Viewport.Composition`
  - `G`
  - `R`
  - `S`
  - `F`
- `Workspace.Timeline`
  - `Space`
  - `J` / `K` / `L`
  - `I` / `O`
  - `U` = `Keyframes Only` / flat filter
  - `Tab` = curve editor mode
- `Panel.Timeline.Left`
  - `Delete`
  - `F2`
  - `H`
- `Panel.AssetBrowser`
  - `Enter`
  - `F2`
  - `Delete`
  - `Ctrl+N`
- `Panel.Inspector`
  - `Ctrl+F`
  - `Tab`
  - `Delete`
