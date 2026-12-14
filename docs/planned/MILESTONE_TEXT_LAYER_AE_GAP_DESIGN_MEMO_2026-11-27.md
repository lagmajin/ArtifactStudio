# M-TXT-DESIGN: テキストレイヤー強化に向けた現状監査と AE ドナー比較メモ

**最終更新:** 2026-11-27
**ステータス:** Not Started

## 目的と範囲

テキストレイヤー強化のbefore着手として、現行コードの Dust 監査と After Effects（以下 AE）のテキスト機能比較を行い、改善候補を分類・優先度付けする。

- **今回の範囲:** 静的コード調査、公式ドキュメント照合、設計提案のみ。
- **対象外:** 実コード変更、ビルド、CMake、テスト起動、GUI 操作（AGENTS.md に従い未実施）。
- **既存作業との関係:** リポジトリには多数の未コミット変更があるため、一切触れていない。

## Walk route

```text
UI / 入力（ArtifactCompositionEditor, CompositionTextEditor, ToolBar）
  → Controller（ArtifactCompositionRenderController）
    → Layer（ArtifactTextLayer）
      → Core Text（TextShapingBackend / GlyphLayout / TextAnimator）
        → GPU（PrimitiveRenderer2D → RenderCommandBuffer → DiligentImmediateSubmitter）
          → JSON（toJson / fromJsonProperties）
            → docs / milestones（整合確認）
```

## Verdict

ArtifactStudio のテキストレイヤーは、既存ギャップ文書が記載するほど未実装ではない。次は実装済みと判定した。

- Source Text キーフレーム
- Range / Wiggly / Expression セレクタと combine モード、per-glyph transform / color / stroke / blur
- ICU bidi、grapheme / emoji cluster、DirectWrite カラーグリフ
- GPU glyph atlas 本線（PrimitiveRenderer2D → RenderCommandBuffer → DiligentImmediateSubmitter）
- TextExtrude（Procedural3DLayerKind::TextExtrude）と Position / UV AOV
- キャンバス click / drag によるテキスト生成、ダブルクリック→ダイアログ編集（Win32 nativeEvent 経路も到達可能）
- フォントピッカー、TextGizmo（range / box / rotate / anchor）

残る差は次の 4 块に絞られる。

1. キャンバス上直接編集（キャレット／範囲選択／IME）とショートカットのローカルバインド化
2. 文字範囲スタイル／可変フォント軸
3. Text on Path の UI・永続化・複製の完全性
4. セレクタ property のキーフレーム化、Range Random seed、ドキュメントの古さ

## 比較元（AE 公式動作）

| 文書 | 最終更新 | 確認した主な動作 |
|---|---|---|
| [Animating text in After Effects](https://helpx.adobe.com/after-effects/desktop/animating-text/text-animation/animating-text.html) | 2026-04-30 | animator プロパティ一覧、Range / Wiggly / Expression セレクタ、Start / End / Offset / Shape / Ease / Random Seed、per-character 3D、Path Options、animation presets |
| [Creating and editing text layers](https://helpx.adobe.com/after-effects/desktop/add-text/create-and-edit-text-layers/creating-editing-text-layers.html) | 2026-05-08 | point / paragraph text、Unicode 貼付、Resolve Fonts、baselineLocs、fontLocation / fontStyle / fontFamily |
| [Character panel](https://helpx.adobe.com/after-effects/desktop/add-text/formatting-characters-and-paragraphs/formatting-characters-character-panel.html) | 2025-11-21 | font family / style、faux bold / italic、leading / kerning / tracking、baseline shift |
| [Paragraph panel](https://helpx.adobe.com/after-effects/desktop/add-text/formatting-characters-and-paragraphs/formatting-paragraphs-paragraph-panel.html) | 2026-05-05 | 整列・均等、インデント、前後スペース、Roman hanging punctuation、Single-line / Every-line Composer |
| [Variable Font Axes](https://helpx.adobe.com/after-effects/desktop/variable-font-axes/work-with-variable-font-axes/variable-font-axes-support.html) | 2026-01-21 | wght / wdth / slnt / ital / opsz と独自軸を animator でアニメーション |

AE の挙動は公式ページに記載された範囲のみを採用し、内部実装や proprietary な挙動は推測していない。

## 機能マトリクス

Status は `implemented` / `partial` / `not connected` / `not found in this walk` / `requires product decision` のいずれか。

| Feature | AE の動作 | ArtifactStudio の根拠 | Status | Fit | Scope |
|---|---|---|---|---|---|
| Source Text キーフレーム | 文字・書式を Source Text でアニメ | `ArtifactTextLayer.ixx:88-93`, cpp:1655-1719 | implemented | — | — |
| Point / Paragraph / Path text | click / drag で生成、Path Options | `createTextLayerAtCanvas()` cpp:39218、`TextLayoutMode::Point/Box/Path` | partial | 高 | 中 |
| VP 上キャレット編集 | Type Tool で直接入力・選択・IME | `ArtifactTextEditorDialog` + `QInputDialog::getMultiLineText`（Controller:39692）。セッション土台はあるが未配線 | not connected | 高 | 小〜中 |
| ショートカット binding | 設定可能 | `Qt::Key_Return/Escape` 直判定、`Ctrl+T` ハードコード | not connected | 高 | 小 |
| Character: フォント / size / weight | 数値 weight + faux bold / italic | `fontWeight` 100-900、`fontStretch`、`tracking`、`leading`、`allCaps` 等 | implemented | — | — |
| Character: baseline shift / kerning | 両方あり | `baselineShift` 未検出。kerning は tracking 相当のみ | not found | 中 | 中 |
| 可変フォント軸 | wght / wdth / slnt / ital / opsz を animator 化 | `fontVariation` / `fontAxis` 未検出 | requires product decision | — | 大 |
| Paragraph: 整列 / 間隔 | justify / indent / space before-after | `alignment`, `verticalAlignment`, `wrapMode`, `paragraphSpacing` | partial | 中 | 中 |
| Paragraph: composer / hanging punctuation | Single-line / Every-line | 未検出 | not found | 低 | 大 |
| Range / Wiggly / Expression selector | 3 種 + 複数 selector + Mode | `TextAnimator.ixx:60-116`、`AnimatorSelectorSet`、`ExpressionEvaluator` に `textIndex` / `textTotal` / `selectorValue` | implemented | — | — |
| Selector フィールドのキーフレーム | Start / End / Shape / Ease 等すべて打てる | `isAnimatorPropertyAnimatable()` が units / shape / order / regex / ease / expression を除外 | partial | 高 | 小〜中 |
| Range の Random Seed | UI で seed 指定可 | `buildDomainOrderRanks()` が seed=0 固定、UI 経路なし | not connected | 高 | 小 |
| Color animator 細分化 | Fill RGB / Hue / Sat / Brightness | 単一 `fillColor` override のみ | partial | 中 | 小〜中 |
| Text on Path | First / Last Margin、Force Alignment、Reverse、Perpendicular | `PathBinding` + `pathStartOffset` / `pathEndOffset` / `pathReverse` / `pathAlignToPath`。UI 呼び出し元はダイアログの "Path" コンボのみ | partial | 高 | 中 |
| per-character 3D | 文字ごと X/Y/Z、Orient to camera | 2.5D プロパティ + 別系統の TextExtrude | requires product decision | — | 大 |
| Presets | プリセット + ユーザー保存 / .mogrt | 組み込み 7 種、ユーザー保存は未着手（M-TXT-ANIM-1 P3） | partial | 中 | 中 |
| 複数 script / emoji / RTL | shaping cluster を保持 | ICU bidi + HarfBuzz（box / 複数行 / 縦組みは Qt fallback） | partial | 高 | 中 |
| GPU 描画 / 再現性 | 連続ラスタライズ | 本線は GPU atlas。独立 submitter / smoke は製品未接続 | implemented + 検証債 | — | — |

## 採用候補

### 1. [高価値 / 高確度 / 小〜中規模] キャンバス上インライン編集の配線

- **Category:** UX / new capability
- **Evidence:** `ArtifactCompositionRenderController.cpp` に `startTextEditSession()` (:28539)、`finishTextEditSession()` (:28577)、`drawTextSessionOverlay()` (:28436)、caret / preedit 状態 (:14684-) が既に存在するが、呼び出し元がリポジトリ内にゼロ。未使用の `TextOverlayFilter`（`CompositionTextEditor.cpp:158-243`）も未配線。実入力は `editTextAtViewport()` の `QInputDialog::getMultiLineText`（:39692）と `ArtifactTextEditorDialog`（:295, :1300）のモーダル。
- **Value:** プレビューと編集の往復が消える。既存セッション土台を使うため、新規に編集モデルを作るより範囲が小さい。
- **Donor translation:** 既存セッションを Qt ハンドラと Win32 `WM_LBUTTONDBLCLK` の両方から呼び、`TextOverlayFilter` を VP 上のオーバーレイして活着させる。確定は既存 `SetTextLayerTextCommand` / `SetLayerPropertyKeyframesCommand` を push し `LayerChangedEvent` を発行する。新規 signal/slot は追加しない。
- **Risks:** `handleViewportPressModalPaths()` / `handleViewportDoubleClickAt()` の共通化（2026-11-22 の Win32 到達性修正）を壊さないこと。IME preedit 中の確定キー誤発火。
- **Next verification:** ダブルクリック → キャレット → 入力 → 確定 → 1 Undo 往復、Esc 取消、CJK / 絵文字、D3D12 / Vulkan の実機。ビルドはユーザー明示待ち。

### 2. [高価値 / 高確度 / 小規模] ショートカットの `Modal.Text` バインド化

- **Category:** quality / design
- **Evidence:** `ArtifactToolBar.cpp:470/521`、`CompositionTextEditor.cpp:634-641` に固定キーが残存。`ShortcutBindings.ixx` に Text 用 ID なし。`docs/planned/MILESTONE_TEXT_INLINE_EDIT_SHORTCUTS_2026-11-17.md` の P2 が Not Started。
- **Value:** AGENTS.md の「固定キー禁止・ローカルバインド必須」に整合し、ユーザーが確定／取消キーを変更できる。
- **Donor translation:** `ShortcutId` に `TextEditCommit` / `TextEditCancel` / `TextTool` を末尾追加し、`resetToDefaults()` に既定キーと `Modal.Text` コンテキストを定義。序数変更は行わない。
- **Risks:** G / R / S / X / Y / Z、Shift / Ctrl、Esc / Enter の Blender 系予約操作との衝突確認が必要。
- **Next verification:** `Modal.Text` 以外のフォーカスでは発火しないこと、空バインドで無効化できること、設定の保存／再読込。

### 3. [高価値 / 高確度 / 小規模] セレクタ property のキーフレーム化と Range Random seed 公開

- **Category:** quality / new capability
- **Evidence:** `Artifact/src/Layer/ArtifactTextLayerPropertySerialization.cpp:15-42` の `isAnimatorPropertyAnimatable()` が units / shape / order / anchorGrouping / regex / pattern / ease / expression を除外。`TextAnimator.cpp:88-91` の `buildDomainOrderRanks()` は seed=0 固定。
- **Value:** Shape や Ease の変化を時間軸で作れるようになり、Randomize Order の並びを再現固定できる。
- **Donor translation:** 既存の `text.animators.<i>.*` パスと envelope 保存機構へフィールドを追加するだけ。新モジュール不要。
- **Risks:** enum は int 保存＋clamp の既存互換ルールに合わせ、旧 JSON の既定値（Natural / Percentage）を維持する。
- **Next verification:** `TextAnimatorLayerContractTest` / `TextAnimatorContractTest` に往復ケースを追加し、再生・再読込・GPU / CPU で seed 指定結果が一致すること。

### 4. [高価値 / 高確度 / 小規模] `text.pathSegments` の永続 property 化と複製対応

- **Category:** quality / design
- **Evidence:** `ArtifactTextLayer::setPathSegments()` (:2045) と JSON 往復 (:2402 / :2621) は実装済み。しかし `text.pathSegments` は property ではなく、`ArtifactProjectLayerCopySupport.cpp:24-55` の汎用 copy が永続 property のみ複製するため、Duplicate 時に落ちる。UI 呼び出し元もダイアログの "Path" コンボのみ。
- **Value:** Path text レイヤーの Duplicate が途中で壊れる問題と、パス作成導線の欠如をまとめて扱える。
- **Donor translation:** AE のテキストパスはマスクを共有する概念だが、Artifact ではセグメントを property 化して既存 copy 経路に載せるだけで十分。
- **Risks:** property パス追加が AGENTS.md のタイムライン左ペイン表示ポリシー（非 Transform グループ制限）に触れないこと。
- **Next verification:** Duplicate → JSON round-trip → 再読込でパス形状が一致する contract test。

### 5. [中価値 / 中確度 / 中規模] 文字範囲スタイル（baseline shift と per-range 書式）

- **Category:** new capability
- **Evidence:** `TextStyle.ixx` に baselineShift なし。文字単位 override は `TextLayoutContract.ixx:66-74` と animator color editor にあるが、範囲指定で直接書式を掛ける UI は未検出。
- **Value:** 文字範囲ごとの強調・上下揃えが直接でき、アニメーター経由の色変更と同じ選択セマンティクスを再利用できる。
- **Donor translation:** selector weight をスタイル weight へ流用し、既存 property path で保存する。 dedicated editor を作る場合は `MILESTONE_TEXT_VIEWPORT_EDIT_MODE_FEASIBILITY_2026-06-25.md` の quick edit / dedicated editor の責務分離を踏襲する。
- **Risks:** 可変フォント軸への拡張余地を残すなら、数値 weight と axis を別フィールドにする。
- **Next verification:** 1 glyph だけ baseline shift した結果が GPU / CPU で一致し、濁点・emoji ZWJ の cluster 境界を跨がないこと。

### 6. [中価値 / 中確度 / 中規模] HarfBuzz の box / 複数行 / 縦組みルート接続

- **Category:** quality / performance
- **Evidence:** `TextShapingBackend.cpp:1628-1774` の `shapeWithHarfBuzz()` は `boxWidth > 0` または改行で早期 return（:1631-1640）、縦組みは常に Qt fallback（:1793-1802）。`GlyphLayout.cpp:173-346` の QTextLayout 経路に wrap / 整列がある。
- **Value:** 日本語・アラビア語の段落テキストと縦組みで shaper が分岐せず、cluster identity が安定する。
- **Risks:** `tests/ArtifactCore/TextShapingTest.cpp` の `WrappedTextFallsBackToQt` / `VerticalWritingIsLeftToTheQtPath` をどこまで置き換えるかを先に仕様化する。禁則・ルビの既存挙動維持も選択肢。
- **Next verification:** 受入仕様を固定してから既存 shaping / glyph render contract test を再実行（テスト起動はユーザー明示待ち）。

### 7. [中価値 / 要製品判断 / 大規模] 可変フォント軸

AE は wght / wdth / slnt / ital / opsz を animator プロパティとして提供する。Artifact は `fontVariation` / `fontAxis` 未検出で、`FontWeight` は 2 値（数値 weight 100-900 は実装済み）。フォントバックエンド、atlas key、shaping、animator property、UI と横断するため、**どの軸をどこまで expose するか**の製品判断が必要。今回は設計提案のみとし、実装は別レビュー案件にする。

## 補足: 監査中の修正点

- 独立 submitter まわりのうち、`ArtifactTextRenderer.ixx` は宣言のみで実装なし。`ArtifactTextGlyphSubmitter.cpp` は実装有り、`ArtifactTextGpuDevice.ixx` は D3D12 固定、`ArtifactTextRenderTarget.ixx` は QImage readback。いずれも `EXCLUDE_FROM_ALL` の smoke / test 専用で製品本線ではない。
- 2026-11-22 の Insight で指摘された Win32 `WM_LBUTTONDOWN` の Qt ハンドラ死滅は、`handleViewportPressModalPaths()` / `handleViewportDoubleClickAt()` の共通化により解消済み。**「直す」候補ではない**。
- TextGizmo の所有権・入力セッションは静的実装済み（`resolveGizmoOwner`、 `GizmoInteractionSession`、Text hit 優先、Text 除外描画）。実機原因確定・受入れは未確認のため、これは「実装」ではなく「受入れ」タスク。
- 全体 RTL レイアウトは未実装（メニュー一部のみ）。テキスト本体の bidi とは別問題。

## 提案しない／今回は検証不可

- **再実装不要:** Source Text キーフレーム、Range / Wiggly / Expression + combine、cluster / emoji、DirectWrite color glyph、GlyphAtlas、GPU glyph 本線、ICU bidi、TextExtrude コア。
- **古いドキュメントを受入条件にしない:** `docs/analysis/GAP_AE_NUKE_2026-08-01.md`（Text Animator 0%）、`docs/analysis/AE_PAIN_POINT_IMPROVEMENT_MAP_2026-08-13.md`（Expression Selector 未実装）、`docs/spec/SPEC_TEXT_TOOL_REQUIREMENTS_2026-07-31.md` の 5.2（キャンバス生成／ダブルクリック未実装）はいずれも現行コードと食い違う。
- **禁止事項に反する案は除外:** 新規 signal/slot、QtCSS、QColorDialog、QImage ホットパス、QPainter 合成は AGENTS.md で禁止。上記候補はすべて既存経路の再利用のみ。
- **未検証:** ビルド、CMake、module hygiene、D3D12 / Vulkan、実機 UI、Undo 往復、言語マトリクス（ja / en / zh / zh-TW 他）は未実施。「実装済み」判定は静的コード根拠による。

## 推奨次のスライス

1. 候補 1（既存 text edit session の配線）と候補 2（`Modal.Text` バインド化）を 1 スライスとして設計レビューへ。
2. 候補 3 と 4 は独立した小さな correctness 修正として並行可能。
3. 候補 5 / 6 は候補 1 の配線後に範囲スタイル UI と shaping の受入仕様を詰める。
4. 候補 7 は製品判断を先に得てから別レビュー。
5. 古いギャップ文書の照合更新は別タスクとして記録する（本次では変更していない）。

## 関連文書

- `docs/planned/MILESTONE_TEXT_INLINE_EDIT_SHORTCUTS_2026-11-17.md`
- `docs/planned/MILESTONE_TEXT_ANIMATOR_ADD_WORKFLOW_2026-09-21.md`
- `docs/planned/MILESTONE_TEXT_LAYER_GPU_EDIT_ANIMATION_2026-07-16.md`
- `docs/planned/MILESTONE_TEXT_GLYPH_SUBMITTER_2026-08-14.md`
- `docs/planned/MILESTONE_TEXT_GPU_RUNTIME_2026-08-14.md`
- `docs/planned/MILESTONE_ELEMENT3D_EXTRUDE_AND_AOV_2026-08-25.md`
- `docs/archived/MILESTONE_TEXT_VIEWPORT_EDIT_MODE_FEASIBILITY_2026-06-25.md`
- `docs/spec/SPEC_TEXT_TOOL_REQUIREMENTS_2026-07-31.md`
- `docs/analysis/REPORT_DCC_GAP_3D_TEXT_2026-08-18.md`
- `Insight.md`（2026-11-17 / 2026-11-22 のテキスト・VP 関連項目）
