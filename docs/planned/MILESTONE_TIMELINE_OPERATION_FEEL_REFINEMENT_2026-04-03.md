# Timeline Operation Feel Refinement / AE-Style Editing Flow

**最終更新:** 2026-07-25

`ArtifactTimelineWidget` とその周辺の操作感を、After Effects 風の「迷わない編集導線」に寄せるための milestone です。

タイムラインは表示が増えるほど、選択・スクロール・ズーム・プロパティ編集・キーフレーム編集の境界が曖昧になりやすいです。  
この milestone では、**見た目の拡張よりも操作ルールの統一** を優先し、編集の往復を減らします。

## Goal

- KF 選択 / 範囲選択を強くし、ラバーバンドで複数対象を拾いやすくする
- Shift / Ctrl 修飾キーで選択意図を明確にする
- スクロールはパン、`Ctrl+Scroll` だけズームに統一する
- 原点復帰 / フィット復帰のショートカットを用意して迷子を減らす
- property と timeline を行単位で往復しやすくする
- 同一行に property 値をインライン表示し、必要ならその場で編集できるようにする
- 複数レイヤー選択時に keyframe を相対移動でまとめて動かせるようにする
- ripple edit で後続レイヤーごと時間を詰める / ずらす導線を追加する

## Scope

- `Artifact/src/Widgets/ArtifactTimelineWidget.cpp`
- `Artifact/src/Widgets/Timeline/ArtifactLayerPanelWidget.cpp`
- `Artifact/src/Widgets/Timeline/ArtifactTimelineTrackPainterView.cpp`
- `Artifact/src/Widgets/ArtifactPropertyWidget.cpp`
- `Artifact/src/Widgets/Timeline/ArtifactTimelineScene.cppm`
- `Artifact/src/Layer/ArtifactAbstractLayer.cpp`
- 必要なら `Artifact/src/Widgets/Render/ArtifactCompositionEditor.cpp`

## Non-Goals

- Graph Editor の全面改修
- property tree の全面置換
- 全ショートカットの再設計
- keyframe interpolation の再定義

## Background

現在の timeline は、keyframe 編集そのものは進みつつある一方で、操作感がまだ分散しています。

- KF 選択が弱いと、複数 keyframe の編集対象が見えにくい
- スクロールとズームの境界が曖昧だと、長い timeline で迷子になりやすい
- property panel と timeline の往復が多いと、値の確認だけで視線コストが増える
- 複数レイヤー選択時の一括編集が弱いと、AE っぽい作業フローに乗りにくい

この milestone は、こうした「制作時の手の動き」を先に固めるためのものです。

## Phases

### Phase 1: Selection Strengthening

- 目的
  - KF 選択と範囲選択を強くする

- 実装の要点
  - ラバーバンド選択を timeline に導入する
  - Shift / Ctrl 修飾キーで追加・除外・範囲補助を整理する
  - keyframe / clip / layer の hit test を選択意図に合わせる

- DoD
  - 複数対象を迷わず拾える
  - クリックとドラッグの意図がぶれない

### Phase 2: Scroll / Zoom Discipline

- 目的
  - 視点操作を一定のルールに固定する

- 実装の要点
  - plain scroll = pan
  - `Ctrl+Scroll` = zoom
  - 原点復帰または表示復帰の shortcut を用意する
  - zoom 中も playhead / keyframe / clip の見失いを減らす

- DoD
  - スクロールとズームの役割が一目で分かる
  - 長い timeline でも現在位置を戻せる

### Phase 3: Inline Property Surface

- 目的
  - property ↔ timeline の往復コストを減らす

- 実装の要点
  - 同一行に property の代表値を出す
  - 値が編集可能なものは inline editor へ落とす
  - view-only の値と edit-only の値を混ぜない

- DoD
  - 確認のためだけに inspector へ戻る回数が減る
  - その場で触れる property が分かる

### Phase 4: Multi-Layer Keyframe Batch Editing

- 目的
  - 複数レイヤーの keyframe を一括で扱いやすくする

- 実装の要点
  - multiple selection 時に keyframe を相対移動できるようにする
  - 選択群のフレーム差を保ったまま batch move する
  - snap / collision / overlap の扱いを揃える

- DoD
  - 複数レイヤーのタイミングを同時に整えられる
  - 1 点ずつ修正しなくても制作フローに乗る

### Phase 5: Property Round-Trip Polish

- 目的
  - property と timeline の行き来を自然にする

- 実装の要点
  - timeline から property へ、property から timeline へ、相互に飛べる
  - selection の強調を両側で揃える
  - 編集対象の由来を status / header に残す

- DoD
  - どこを触っているか迷わない
  - timeline が「閲覧」と「編集」の両方に使える

### Phase 6: Ripple Edit Polish

- 目的
  - 後続全移動を AE / NLE っぽい編集動作として定着させる

- 実装の要点
  - `Trim Out` / `Delete` のあとに後続レイヤーをまとめて押し出す
  - 対象レイヤーと後続レイヤーの keyframe を同じ delta で動かす
  - Undo/Redo を 1 操作として維持する

- DoD
  - クリップを詰めたとき、後ろの素材が意図通りついてくる
  - 後続のタイムラインが壊れず、編集の手触りが軽い

- Phase 1 実行メモは親文書へ統合済み

## Recommended Order

1. Phase 1
2. Phase 2
3. Phase 3
4. Phase 4
5. Phase 5
6. Phase 6

## Notes

- この milestone は `M-TL-5 Timeline Keyframe Editing` と重なるが、こちらは「操作感」と「行き来のしやすさ」に寄せる
- `M-TL-10 Timeline Flat Keyframe View / U-Key Style Filter` と組み合わせると、編集対象の見通しがかなり上がる
- `U` は flat filter、`Tab` は curve editor mode として役割を分ける
- `M-TL-4` / `M-TL-8` の owner-draw / scene elimination が進んでいる前提で、入力周りの polish を積みやすい

## Progress

- Phase 1 has started in code:
  - keyframe marker selection now supports click modifiers and rectangle selection
  - selected keyframes are highlighted and can batch-move when multiple selected markers are dragged together
  - timeline clip selection now receives modifier state from the painter view
- Remaining Phase 1 polish:
  - rubber-band behavior for layer clips and keyframes can still be tuned
  - selection clearing and additive semantics may need a final UX pass

---

## Next Execution Slice

Phase 2 は、scroll / zoom の意味を先に固定してから、復帰 shortcut を足す。

### Phase 2A の着手点

1. plain scroll を pan に固定する
2. `Ctrl+Scroll` を zoom に固定する
3. 原点復帰または表示復帰の shortcut を 1 つ決める
4. zoom 中でも playhead / keyframe / clip を見失いにくい表示にする

### Phase 2 完了条件

- スクロールとズームの役割が一目で分かる
- 長い timeline でも現在位置を戻せる
- 視点操作の意図がぶれない

## 2026-07-25 現状確認

Phase 1 は実装が進み、Timeline Track Painter に keyframe marker の click modifier／矩形選択、選択ハイライト、複数markerのbatch move、clip選択のmodifier伝播がある。Timeline Widget には property snapshot を使った batch 編集の Undo command、layer stateの復元、scrub controller、track pan／zoomの既存導線もある。

未完了または未検証なのは、rubber-bandの最終UX、plain scrollとCtrl+Scrollの厳密な役割固定、復帰shortcut、inline property editor、複数レイヤーのsnap／collision統一、timelineからInspectorへの往復強調、ripple editの一操作Undoである。判定は「選択強化とbatch編集基盤は実装済み、操作規則の統一と後半Phaseは未完了」とする。

### Phase 3A の着手点

1. 同一行に property の代表値を出す
2. inline editor に落とせる値と view-only の値を分ける
3. property panel と timeline の往復を減らす
4. 編集対象の由来を status / header に残す

### Phase 3 完了条件

- 確認のためだけに inspector へ戻る回数が減る
- その場で触れる property が分かる
- timeline と property の境界が読める

### Phase 6 への前提

- ripple edit は scroll / zoom / inline surface が固まってから入れる
- 後続レイヤーの押し出しは selection と表示復帰が安定してから詰める
# 2026-07-10 Auto Stagger Progress

- Composition Editor Command Palette に可変フレーム間隔の `Auto Stagger` を追加
- Layer Order / Reverse Layer Order / Center Out を選択可能
- composition + layer ID をseedにした Deterministic Random順を追加
- before / after timing snapshot を `LayoutSnapshotCommand` に渡し、1回のUndo/Redoで復元可能にした
- placement mode として Start Interval / End Interval / Overlap by Frames を追加
- anchor mode として Earliest Selected In / Current Playhead / First in Applied Order を追加
- mutation前に最大12件の layer timing 対応表を表示し、同一start frame衝突を警告する
- delta 0 のlayerはUndo snapshotから除外し、全件no-opなら履歴を追加しない
- timing lock / layer lock を尊重し、既存の layer timing をスライドする
