# Timeline Flat Keyframe View / U-Key Style Filter

**ステータス:** In Progress

**最終更新:** 2026-08-16

`ArtifactTimelineWidget` の keyframe 表示を、After Effects の `U` キーに近い思想で再編する milestone です。

現在の timeline は `Layer` / `Transform` / `Physics` のような property group 階層をそのまま見せているため、編集対象が増えるとノイズが大きくなります。  
この milestone では、**デフォルトを「キーフレームのみ」ビューに寄せて、必要なときだけ全プロパティへ戻せる** ようにします。

## Progress

- Timeline header now exposes `All Properties` / `Keyframes Only`.
- `ArtifactLayerPanelWidget` now defaults to `Keyframes Only`, flattens visible property labels to keyframed properties, and prefers humanized/display labels.
- Phase 1 and Phase 2 are started in code; Phase 3 has started with selected-layer path expansion so the active branch stays visible while editing.
- Phase 4 still remains for broader property coverage and more AE-like lane granularity.

## Goal

- キーフレームが存在する property だけを timeline にフラット表示する
- `Transform` / `Physics` のような group 階層を、編集の邪魔にならない形に吸収する
- `U` キー相当で「キーフレームありのプロパティだけ」へ即切り替えできる
- `[全プロパティ表示] [キーフレームのみ]` の切り替えを持つ
- デフォルト表示を `キーフレームのみ` にして、編集密度を下げる

## Scope

- `Artifact/src/Widgets/ArtifactTimelineWidget.cpp`
- `Artifact/src/Widgets/Timeline/ArtifactTimelineTrackPainterView.cpp`
- `Artifact/src/Widgets/Timeline/ArtifactLayerPanelWidget.cpp`
- `Artifact/src/Widgets/ArtifactPropertyWidget.cpp`
- `Artifact/src/Widgets/Timeline/ArtifactTimelineScene.cppm`
- `ArtifactCore/src/Property/*`
- 必要なら `Artifact/src/Layer/ArtifactAbstractLayer.cpp`

## Non-Goals

- Graph Editor の全面改修
- easing / tangent の完全再設計
- property tree の完全廃止
- すべての layer type の lane 専用 UI 化

## Background

今の timeline は keyframe marker を描ける一方で、表示単位はまだ layer / group 寄りです。  
そのため、`Transform` のような大分類は見えても、実際に編集したい `position.x` や `rotation` が埋もれやすくなっています。

AE で `U` キーが効くのは、**「動いているものだけ見たい」** という編集中の欲求に直接応えているからです。  
Artifact でも同じく、`キーフレームだけを先に見せる` 方が、タイムラインの実用感が上がります。

## Phases

### Phase 1: Flat Filter

- 目的
  - キーフレームを持つ property だけを timeline に出す

- 実装の要点
  - property group を走査して、animatable かつ keyframe を持つものだけ残す
  - lane 表示は `displayLabel` 優先、なければ humanized name
  - `Transform` などの group 名は補助表示に回す

- DoD
  - 何も動いていない property は初期表示で邪魔しない
  - selected layer の keyframe が一目で追える

### Phase 2: Toggle Surface

- 目的
  - `[全プロパティ表示] [キーフレームのみ]` を UI に置く

- 実装の要点
  - toolbar / header / menu のいずれかに切り替え口を置く
  - `U` キーで `キーフレームのみ` をトグル
  - 表示モードの状態を timeline header に出せるようにする

- DoD
  - 1 操作で `全表示` と `キーフレームのみ` を切り替えられる
  - どちらの状態か迷わない

### Phase 3: Expand / Collapse Behavior

- 目的
  - AE っぽく「必要なら展開、普段は折りたたみ」にする

- 実装の要点
  - layer 単位の展開 / 折りたたみ
  - selected layer を優先して自動展開
  - keyframe のある property だけを見せる簡易モードを維持する

- DoD
  - 全プロパティ表示でも UI が破綻しない
  - keyframe only へすぐ戻れる

### Phase 4: Property Coverage

- 目的
  - 表示対象を主要 property に広げる

- 対象例
  - `transform.position.x`
  - `transform.position.y`
  - `transform.scale.x`
  - `transform.scale.y`
  - `transform.rotation`
  - `layer.opacity`
  - `effect parameter`

- DoD
  - 表示が group 単位ではなく、実際の編集対象単位に寄る

## Risks

- `property group` をそのままフラット化するとラベルが長くなりすぎる
- 全プロパティ表示と keyframe only の責務が混ざると実装が散らかる
- keyframe なし property を隠しすぎると、初見で何が編集できるか分かりにくくなる

## Recommended Order

1. Phase 1
2. Phase 2
3. Phase 3
4. Phase 4

## Current Boundary Note

2026-05-11 時点では、この milestone は `keyframe visibility` と `lane flattening` を主題にする。

- `Curve Editor Mode` は別マイルストーンとして維持し、ここでは curve 本体を作り込まない
- `U` は flat filter の切り替え専用とし、curve mode には入らない
- `Timeline Keyframe Editing` の marker / add / remove / move は残しつつ、表示密度を下げる
- `Timeline Search / Keyframe Integration` の header 状態と矛盾しない表示にする
- `Timeline Operation Feel Refinement` の selection / scroll / zoom 体験を邪魔しない

## Update 2026-08-15

- `ArtifactLayerPanelWidget` には `AllLayers`、`SelectedOnly`、`AnimatedOnly`、`ImportantAndKeyframed` などの display mode と、keyframe／important property の絞り込み判定がある。
- `ArtifactTimelineWidget` には keyframe marker、選択、add／remove／copy／paste、補間、前後移動の操作があり、Phase 1 の flat filtering と Phase 3 の selected-layer 展開は基盤実装済み。
- ただし `Keyframes Only` という専用表示名／常時切替 UI、U キー専用 shortcut、property coverage の完全性は確認できない。実際の combo は初期状態で非表示化されているため、ユーザー導線としての Phase 2 は部分実装とする。
- 判定: **flat filter／keyframe editing 基盤は実装済み、Toggle Surface と全 property lane の整理は未完了。ビルド・runtime 操作確認は未実施。**

## Implementation Update 2026-08-15

- `TimelineLayerDisplayMode::KeyframesOnly` を追加し、animatable かつ keyframe を持つ property だけを表示する専用モードを実装。
- タイムラインの表示モードコンボを常時表示し、`Keyframes Only` を選択可能にした。
- 初期表示を `Keyframes Only` に変更し、必要な場合は `All Layers` へ明示的に戻せるようにした。
- `U` は `All Layers` と `Keyframes Only` の切替に統一した。既存の `Keyframes + Important` モードは個別選択肢として保持する。
- ビルド・runtime 操作確認は未実施。密集 keyframe の省略、全 property coverage、ショートカット競合の受入は次段階。

## Missing Pieces

AE レベルに寄せるために、まだ足りないのは次の層。

1. keyframed property の自動抽出
2. selected layer の lane 強調
3. current frame と keyframe の相対位置表示
4. keyframe only と all properties の明確な切り替え
5. search state と keyframe state の同居表示

## Next Step

1. keyframed property の抽出結果を 1 回で集約する
2. `Keyframes Only` のデフォルト表示を強める
3. selected layer の lane を視覚的に強調する
4. header で current frame と keyframe count を読めるようにする
5. `U` が flat filter、`Tab` が curve mode になるよう役割を分ける

---

## Next Execution Slice

Phase 1/2 は、抽出結果と切り替え表示を先に固定する。

### Phase 1A の着手点

1. keyframed property の抽出結果を 1 回で集約する
2. property group の階層名は補助表示に回す
3. lane 表示は `displayLabel` 優先、なければ humanized name に寄せる
4. `Transform` / `Physics` のような group は邪魔にならない形で吸収する

### Phase 1 完了条件

- キーフレームが存在する property だけを timeline に出せる
- selected layer の keyframe が一目で追える
- 動いていない property が初期表示で邪魔しない

### Phase 2A の着手点

1. `All Properties` / `Keyframes Only` を UI に出す
2. `U` キーで flat filter をトグルする
3. timeline header に表示モードの状態を出す
4. `Tab` の curve mode と役割を混同しない

### Phase 2 完了条件

- 1 操作で `全表示` と `キーフレームのみ` を切り替えられる
- どちらの状態か迷わない
- flat filter と curve mode の役割が分かれる

## 2026-07-25 現状確認

記載されている `All Properties`／`Keyframes Only` の実装は現行ソースで確認できず、`U` キー専用のflat filterやheader状態表示も確認できない。一方、Layer Panel側にはkeyframeを持つpropertyの判定、property labelの整形、selected layer／keyframe markerの強調、keyframe追加・削除・移動・補間・Undo導線がある。

したがって本マイルストーンは「keyframe表示の基礎と選択強調は部分実装、Flat Filter／Toggle Surface／Phase 4のproperty coverageは未完了」と判定する。Execution memoのProgress記載は、現在のコード確認結果に合わせて更新が必要。

### Phase 3 への前提

- selected layer の lane 強調は flat filter が安定してから入れる
- current frame / keyframe count の header 表示は toggle state が固まってから詰める
