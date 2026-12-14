# マイルストーン: Application Cross-Cutting Improvement

**ステータス:** In Progress

> 2026-03-27 作成

**最終更新:** 2026-08-15

## 2026-08-15 現行コード照合

- `ArtifactAppSettings` にテーマ、アクセシビリティ、viewport、diagnostics 等の横断設定と保存 API があり、Main Window／各 widget から共有されている。
- Project Service は Project Health／Validation／Session Ledger／File Watcher を統合し、Diagnostics へ変換する経路を持つ。
- Menu／Toolbar／Shortcut、Timeline／Asset／Contents／Composition の状態連携は複数箇所で実装済みだが、全 action の単一 command owner への統一までは到達していない。
- Frame Debug、Profiler、Fallback、Render Queue、Playback の診断面は拡張済み。表示語彙・status／console／inline の完全統一と全 workflow の runtime 受入れは未完了。

**判定:** 横断設定・診断・主要 workflow bridge は実装が進んでいる。これはローリング枠のため完了扱いにはせず、command ownership、cross-view state、feedback 表現の統一を継続する。

## Update 2026-08-15

`ArtifactAppSettings` の共有設定、Project Service の Health／Validation／Session Ledger／File Watcher、Menu／Toolbar／Shortcut、Timeline／Asset／Contents／Composition の状態連携、Frame Debug／Profiler／Fallback／Render Queue／Playback の診断面を現行コードで確認した。主要な横断基盤と workflow bridge は実装済みまたは進行中である。

未完了なのは、全 action の単一 command owner 化、cross-view の selection／current／active state の正本統一、status／console／inline の表示語彙統一、missing／decode／render failure の共通 feedback、workflow 全体の runtime 受入である。ローリング改善枠として継続扱いとする。

## 目的

アプリ全体にまたがる改善を、個別機能の寄せ集めではなく、同じ基準で束ねて進める。

このマイルストーンは、`Feature Expansion` のような機能追加本体でも、`App UX & Core Refinement` のような操作感改善でもなく、その上位にある **横断整備のローリングアップデート枠** として扱う。

具体的には、メニュー、ツールバー、ショートカット、ビュー、選択状態、再生状態、表示状態、diagnostics、asset / project 導線を一つの app surface として揃える。

---

## Scope

- `Artifact/src/Widgets/ArtifactMainWindow.cpp`
- `Artifact/src/Widgets/ArtifactMenuBar.cpp`
- `Artifact/src/Widgets/Menu/*.cppm`
- `Artifact/src/Widgets/ArtifactToolBar.cpp`
- `Artifact/src/Widgets/ArtifactStatusBar.cpp`
- `Artifact/src/Widgets/ArtifactProjectManagerWidget.cpp`
- `Artifact/src/Widgets/ArtifactAssetBrowser.cppm`
- `Artifact/src/Widgets/ArtifactTimelineWidget.cpp`
- `Artifact/src/Widgets/ArtifactInspectorWidget.cpp`
- `Artifact/src/Widgets/ArtifactContentsViewer.cpp`
- `Artifact/src/Widgets/Render/ArtifactCompositionEditor.cpp`

## Non-Goals

- 単一機能の深掘りだけを目的にしない
- render backend の低レベル刷新をここで行わない
- core API の全面再設計をここで終わらせない

---

## Background

このリポジトリでは、機能追加が進むほど、同じ概念が別ウィジェットで別の名前や責務として現れやすい。

例:

- `File / Composition / Edit / View / Layer / Render / Help` の menu と app service の接続
- `ArtifactToolBar` の command surface 化
- `ApplicationSettingDialog` と app 本体の設定反映
- `Contents Viewer` と `Layer Solo View` と `Asset Browser` の inspection 見え方
- `Timeline` の selection / current layer / playback state の同期
- `Audio` の meter / clip / mute / solo の横断表示
- `Text` / `Mask` / `Keyframe` / `Camera` / `Precomp` の編集導線

これらを各マイルストーンの副作用として揃えるのではなく、**横断改善として共通基準を持つ** のがこの文書の役割。

---

## Phase 1: Command / Surface Unification

- 目的:
  - menu / toolbar / shortcut / context command を同じ app command surface に寄せる

- 作業項目:
  - `File / Composition / Edit / View / Layer / Render / Help` の action ownership を整理
  - `ArtifactMainWindow` から各 service への command routing を統一
  - enabled / disabled state を command state と同期
  - shortcut と menu の二重実装を減らす

- 完了条件:
  - 主要 action が app service の正本を持つ
  - menu と shortcut の挙動差が減る

## Phase 1 Status

- menu / toolbar / shortcut の一部はすでに command surface 化が進行中
- composition editor は viewport overlay / context menu / pie menu を Diligent 直描きへ寄せている
- camera / precomp / checkerboard / grid のような surface state は app settings か controller に寄せる流れが始まっている

## Phase 2: Cross-View State Sync

- 目的:
  - 複数ビューの selection / current / active / solo / lock を共通基準に揃える

- 作業項目:
  - timeline / asset browser / contents viewer / layer solo view の selection 同期
  - `current composition` / `current layer` / `active layer` の整理
  - playback state と view state の見え方を統一
  - missing / unloaded / muted / clipped などの state presentation を揃える

- 完了条件:
  - どのビューでも「今何を見ているか」が分かる
  - 状態名がウィジェットごとにバラけない

## Phase 2 Status

- selection / current composition / active camera / precomp navigation の見え方が少しずつ揃ってきている
- nested composition や viewport overlay の表示導線は実装を進めやすい状態
- ここからは「見える化」だけでなく「どの panel が正本か」を固定するのが主眼

## Phase 3: Diagnostics / Feedback Consistency

- 目的:
  - エラー、警告、可視状態、負荷状態を共通の見え方にする

- 作業項目:
  - status bar / console / inline chips / badges の役割分担
  - audio clip / render failure / missing asset / decode failure の表現整理
  - performance hint / cache hit / fallback path の共通ログ方針
  - 進行中タスクの feedback を操作元に返す

- 完了条件:
  - 異常時の見え方が widget ごとに不一致にならない
  - console / status / inline 表示の役割が整理される

## Phase 3 Status

- frame debug / diagnostics surface は拡張中
- render / playback / decode の異常を同じ語彙で扱う準備ができつつある
- ここは後回しにもなりやすいが、app 全体の連携が進むほど効いてくる

## Phase 4: Workflow Bridges

- 目的:
  - 一つの操作が project / asset / timeline / render / playback に自然に橋渡しされるようにする

- 作業項目:
  - Asset Browser から layer / composition / render への導線
  - Contents Viewer から source / final / compare への導線
  - Timeline から keyframe / layer group / audio state への導線
  - Render queue から output preset / diagnostics / retry への導線

- 完了条件:
  - 単体機能ではなくワークフローとして操作できる

## Phase 4 Status

- asset / project / composition / timeline の導線はすでに部分的に接続済み
- precompose や camera / nested comp の導線は workflow bridge の一部として扱える
- この phase は「機能追加の最後」ではなく、横断導線を埋める継続タスクとして扱う

---

## Current Working Set

この時点で実際に進んでいる横断改善のまとまりは次の通り。

- composition editor viewport
  - command palette / context menu / pie menu の viewport overlay 化
  - camera frustum の表示切替
  - selection overlay / ghost overlay / snap guide の統合
  - Maya 風の viewport navigation 追加
- timeline / layer surface
  - `Precomp Layer` の見え方整理
  - nested composition への遷移導線
  - timeline row badge / selection state の整合
- app settings / shared view state
  - checkerboard size の app setting 化
  - composition grid settings の app setting 化
  - editor 起動時の settings 適用
- command routing / surface ownership
  - menu / toolbar / shortcut / viewport command の責務を揃える途中
  - service 経由の state ownership に寄せる途中

この作業群は、単独機能として完了させるよりも、アプリ全体の state と surface を少しずつ揃える rolling update として進める。

---

## Rolling Update Focus

このマイルストーンは一気に終わらせるものではなく、次の順で少しずつ更新する。

1. command / surface の ownership を揃える
2. menu / toolbar / shortcut / settings の state source を一本化する
3. cross-view の selection / current / active state を揃える
4. diagnostics と workflow bridge を足して、迷いにくい app surface にする

## Next Slice Suggestions

次に切りやすいのは次の順。

1. `Menu / Toolbar / Shortcut` の command ownership をさらに揃える
2. `Composition editor` の overlay と `timeline` の selected/current state を同期する
3. `Precomp / Camera / Grid / Checkerboard` の view state を settings 側へ整理する
4. `Diagnostics` と `workflow bridge` を app surface に戻す

---

## Next Execution Slice

Phase 3 は、異常時の見え方を widget ごとではなく app surface として揃える。

### Phase 3A の着手点

1. status bar / console / inline chip / badge の役割を分ける
2. render failure / decode failure / missing asset / playback warning を同じ語彙で扱う
3. performance hint / cache hit / fallback path の表現を diagnostics に寄せる
4. 進行中タスクの feedback を操作元へ返す最小の導線を決める

### Phase 3 完了条件

- 異常時の見え方が widget ごとに不一致にならない
- console / status / inline 表示の役割が整理される
- どの surface に何を出すかが読める

### Phase 4A の着手点

1. Asset Browser から Contents Viewer への導線を最初に整える
2. Asset Browser から layer / composition / render への橋渡しを整理する
3. Contents Viewer から source / final / compare への導線を揃える
4. Timeline から keyframe / layer group / audio state への導線を確認する
5. Render queue の retry / preset / diagnostics 導線を後段にまとめる

### Phase 4 完了条件

- 一つの操作が複数の surface に自然に橋渡しされる
- workflow bridge が単機能の寄せ集めに見えない
- review / compare / render の次の操作が分かる
- Asset Browser -> Contents Viewer の流れが一番短い

### Phase 1 への前提

- command / surface ownership は Phase 1 から横断で見直す
- cross-view selection sync は Phase 2 と diagnostics が揃ってからさらに詰める

---

## Next Execution Slice

Phase 2 は、selection / current / active / solo / lock の正本を panel ごとに固定する。

### Phase 2A の着手点

1. timeline / asset browser / contents viewer / layer solo view の selection 同期を同じ語彙で扱う
2. `current composition` / `current layer` / `active layer` の正本を明示する
3. playback state と view state の見え方を統一する
4. missing / unloaded / muted / clipped の state presentation を揃える

### Phase 2 完了条件

- どのビューでも「今何を見ているか」が分かる
- 状態名がウィジェットごとにバラけない
- どの panel が正本か読める

### Phase 3A の着手点

1. status bar / console / inline chips / badges の役割分担を決める
2. render failure / decode failure / missing asset / playback warning の語彙を揃える
3. performance hint / cache hit / fallback path を diagnostics に寄せる
4. 進行中タスクの feedback を操作元へ返す最小導線を決める

### Phase 3 完了条件

- 異常時の見え方が widget ごとに不一致にならない
- console / status / inline 表示の役割が整理される
- feedback が操作元に戻る

### Phase 4 への前提

- workflow bridge は selection / diagnostics が揃ってから詰める
- asset / project / timeline / render の橋渡しは state が安定してからでよい

---

## Recommended Order

1. Phase 1: Command / Surface Unification
2. Phase 2: Cross-View State Sync
3. Phase 3: Diagnostics / Feedback Consistency
4. Phase 4: Workflow Bridges

---

## Related Milestones

- `docs/planned/MILESTONE_FEATURE_EXPANSION_2026-03-25.md`
- `Artifact/docs/MILESTONE_APP_UX_AND_CORE_REFINEMENT_2026-03-17.md`
- `docs/planned/MILESTONE_MENU_APP_INTEGRATION_2026-03-27.md`
- `docs/planned/MILESTONE_TOOLBAR_APP_INTEGRATION_2026-04-17.md`
- `docs/planned/MILESTONE_APPLICATION_SETTINGS_APP_INTEGRATION_2026-04-19.md`
- `docs/planned/MILESTONE_SHORTCUT_CONTEXT_MAP_2026-04-21.md`
- `docs/planned/MILESTONE_CONTENTS_VIEWER_EXPANSION_2026-03-27.md`
- `docs/archived/MILESTONE_ASSET_BROWSER_IMPROVEMENT.md`
- `docs/planned/MILESTONE_TIMELINE_TRACKVIEW_OWNER_DRAW_MIGRATION_2026-03-27.md`
- `docs/planned/MILESTONE_AUDIO_LAYER_INTEGRATION_2026-03-27.md`
- `docs/planned/MILESTONE_LAYER_SOLO_VIEW_DILIGENT_2026-03-26.md`
- `docs/planned/MILESTONE_OPERATION_FEEL_REFINEMENT_2026-03-25.md`
