# After Effects 観点の現行不足機能メモ

**最終更新:** 2026-09-07

作成日: 2026-05-28
対象: ArtifactStudio 現行リポジトリ
目的: 「AE 風ツールとして見たとき、今なにが本当に不足しているか」を現行コード基準で短く整理する

> ⚠️ **2026-07-08 ソース検証による訂正**
> 本ドキュメント作成後、ソースコードを直接確認した結果、以下の記述が現状と食い違っている。
> 詳細は `docs/analysis/REPORT_AE_GAP_UPDATE_2026-07-03.md` §8 を参照。
> - **Graph Editor / 補間編集**：`ArtifactTimelineWidget` / `ArtifactCurveEditorWidget` により Value/Speed グラフ・ベジエハンドル編集・キー移動/削除 UI は **実装済み（未着手ではない）**。
> - **Blend Mode**：`Layer.Blend` enum に **33 モード**実装済み（Dissolve/Stencil/Silhouette 系含む）。「18/38」は誤り。
> - **Expression 標準関数**：`wiggle / valueAtTime / loopIn / loopOut / thisComp` は **実装済み**。不足は pick whip UI のみ。
> したがって「§1 Graph Editor」「§補足メモ P0/P2」の「未着手/不足」表記は古い。

> ⚠️ **2026-09-05 レイヤー別の追跡更新**
> - **調整レイヤー**：Adjustment Layerの生成・保存復元は存在する。GPUのPointwise経路は Exposure、Brightness、Levels、Hue/Saturation、White Balance、Invert、Grayscale の一部条件へ接続した。Pointwise成功後も後段のMask / Track Matte / Blend passへ進むことを確認したが、AEとの合成順・境界条件の実動作一致は未検証。
> - **Shape Layer**：Shape Content、Trim Paths、Repeater、Merge Paths、Offset Paths、Wiggle Paths、Zig Zag、Pucker & Bloat、Rounded Corners、Twist等のモデル・UI・描画・JSON処理を確認。残課題はGPU/ソフトウェア描画の一致、複雑な演算子のアニメーション、保存復元後の見た目の回帰検証。
> - **Solid / Plane Layer**：色・サイズ・グラデーション・コンポジションサイズ初期化・PAR・JSON保持を確認。通常のSolid生成では `sourceItemId` を発行し、Solid Item追加とレイヤー追加を同一Undoマクロへ入れる経路を追加した。残りは再読込後のProject Item参照整合と実動作確認である。
>
> AdobeのSolidは「固体色のレイヤー」だけでなく、Project panelに自動保存されるソースフッテージとして扱われ、サイズ・色・ピクセルアスペクト比などを持つ。Artifactではサイズ・色・ピクセルアスペクト比の基本処理まで接続済みで、解釈設定とProject Item連携が残る。参照: [Adobe After Effects Reference](https://helpx.adobe.com/pdf/after_effects_reference.pdf)、[Importing and interpreting footage](https://helpx.adobe.com/after-effects/desktop/work-with-footage-items/import-and-interpret-footage-items/importing-interpreting-footage-items.html)。

> **2026-09-07 対応印（Text Animator）**: `TextAnimatorEngine`、`GlyphLayout`、`ArtifactTextLayer`のper-glyph評価／描画、Range／Wiggly selector、`ArtifactTextGizmo`のレンジ・変形・回転・アンカー操作を現行コードで再確認した。旧来の「Text Animator未実装／TextGizmoスタブ」という判定は現行コードと一致しないため、残課題を専用UIの操作深度、複雑なshaping／パス配置、runtime受入れへ限定する。
> `CreatePlaneLayerDialog` のピクセル縦横比は `ArtifactSolidLayerInitParams` へ渡され、Solid レイヤーの表示幅・保存データにも反映されるようになった。残る確認項目は、既存プロジェクトの解釈設定との統合と、Solid レイヤー生成時の Project Item / Undo 接続である。

> **調整レイヤーの適用範囲**：GPU Pointwise経路は、マスク・変形・レイヤー不透明度がある場合は安全のためフォールバックする。Pointwise成功後も上位RenderPassのMask / Track Matte / Compositeへ継続するため、トラックマット自体は後段経路へ接続済み。ただし、AEと同じ順序・複数マット条件での実動作検証が残る。

> **Shape ContentのローカルTransform**：`ShapeContent` にAnchor Point、Position、Scale、Rotation、Skew、Skew Axisを追加し、Geometry生成・プロパティ編集・JSON保存/復元へ接続した。残る課題はTransformのキーフレームアニメーション、Undo粒度、GPU/ソフトウェア描画の見た目一致である。
> 参照: [Adobe Shape layers, paths, and vector graphics overview](https://helpx.adobe.com/ca/after-effects/using/overview-shape-layers-paths-vector.html)。

---

## 前提

この文書は「未実装一覧」を大量に並べるものではない。

現行 repo にはすでに次の土台がある。

- Text animator の core 実装
- expression parser / evaluator
- track matte / mask の描画経路
- marker 基礎
- parent layer 基礎
- adjustment layer 基礎
- RAM preview / cache の導線

したがって、After Effects parity の観点で本当に不足しているのは、
「機能の存在」よりも「制作ワークフローとしての完成度」が低い領域である。

関連:

- [MILESTONE_AFTER_EFFECTS_PARITY_GAP_2026-05-28.md](X:/Dev/ArtifactStudio/docs/planned/MILESTONE_AFTER_EFFECTS_PARITY_GAP_2026-05-28.md:1)
- [MILESTONE_AE_PARITY_EXECUTION_2026-04-29.md](X:/Dev/ArtifactStudio/docs/archived/MILESTONE_AE_PARITY_EXECUTION_2026-04-29.md:1)
- 共有メモ: [AFTER_EFFECTS_PARITY_COMPARISON_2026-05-30.md](X:/Dev/ArtifactStudio/docs/shared/ai-tech-memos/AFTER_EFFECTS_PARITY_COMPARISON_2026-05-30.md:1)
- チェック表: [AFTER_EFFECTS_PARITY_CHECKLIST_2026-05-30.md](X:/Dev/ArtifactStudio/docs/shared/ai-tech-memos/AFTER_EFFECTS_PARITY_CHECKLIST_2026-05-30.md:1)
- 再開点: [AFTER_EFFECTS_PARITY_HANDOFF_2026-05-30.md](X:/Dev/ArtifactStudio/docs/shared/ai-tech-memos/AFTER_EFFECTS_PARITY_HANDOFF_2026-05-30.md:1)
- 未解決: [AFTER_EFFECTS_PARITY_OPEN_QUESTIONS_2026-05-30.md](X:/Dev/ArtifactStudio/docs/shared/ai-tech-memos/AFTER_EFFECTS_PARITY_OPEN_QUESTIONS_2026-05-30.md:1)

---

## 結論

現行 repo を AE として見たときの主要不足は次の 4 本（Graph Editor は 2026-07-08 訂正により完了済みとして除外）。

1. Track Matte / Mask / Blend の正確性
2. Precompose の実務完成度
3. Text Animator の timeline 統合
4. Proxy workflow

（Graph Editor / 補間編集は 2026-07-08 時点で実装済み。ただし roving / hold / tangent 編集、easy ease の操作性は要検証。）

この 5 つは「あるように見えるが制作ではまだ弱い」か、「導線はあるが中身が未完成」のどちらかに入る。

---

## 1. Graph Editor / 補間編集

### なぜ不足扱いか（2026-07-08 訂正）

`value graph`、`speed graph`、`bezier handle` は実装済み。残る実務課題は `roving` / `hold` 編集と、easy ease 等の操作性洗練であり、「未実装」ではない。

### いまあるもの

- `ArtifactTimelineWidget` / `ArtifactCurveEditorWidget` による Curve Editor 実装
- Value / Speed グラフの切替（`CurveEditorGraphMode::Value/Speed`）
- ベジエハンドル編集（`setHandleEditingEnabled`）、キー移動/削除の Undo 連携
- Timeline 右パネルの keyframe 可視化と marker selection の土台

コード上の足場:

- [ArtifactTimelineWidget.cppm](X:/Dev/ArtifactStudio/Artifact/src/Widgets/ArtifactTimelineWidget.cppm:4224)（`refreshCurveEditorTracks` 等）
- [ArtifactTimelineTrackPainterView.cpp](X:/Dev/ArtifactStudio/Artifact/src/Widgets/Timeline/ArtifactTimelineTrackPainterView.cpp:670)

### まだ足りないもの

- roving / hold keyframe 編集
- tangent 操作の洗練（easy ease 等の操作性）
- 複数プロパティの一括カーブ編集体験の検証

根拠:

- [MILESTONE_TIMELINE_CURVE_EDITOR_MODE_2026-04-10.md](X:/Dev/ArtifactStudio/docs/archived/MILESTONE_TIMELINE_CURVE_EDITOR_MODE_2026-04-10.md:5)
- [MILESTONE_TIMELINE_RIGHT_PANE_KEYFRAME_EDIT_REFINEMENT_2026-05-23.md](X:/Dev/ArtifactStudio/docs/done/MILESTONE_TIMELINE_RIGHT_PANE_KEYFRAME_EDIT_REFINEMENT_2026-05-23.md:50)
- [MILESTONE_AFTER_EFFECTS_PARITY_GAP_2026-05-28.md](X:/Dev/ArtifactStudio/docs/planned/MILESTONE_AFTER_EFFECTS_PARITY_GAP_2026-05-28.md:58)

---

## 2. Precompose の実務完成度

### なぜ不足扱いか

UI と呼び出し経路はあるが、中核の composition 操作がまだ薄い。
ユーザーから見ると「プリコンポーズできそう」に見える一方、
内部は未完成箇所を残している。

### いまあるもの

- Layer menu からの precompose 導線
- dialog
- manager / command の骨組み

コード:

- [ArtifactLayerMenu.cppm](X:/Dev/ArtifactStudio/Artifact/src/Widgets/Menu/ArtifactLayerMenu.cppm:314)
- [PrecomposeDialog.cppm](X:/Dev/ArtifactStudio/Artifact/src/Widgets/Dialog/PrecomposeDialog.cppm:280)

### まだ足りないもの

- `unprecompose()` 実装完成
- 実レイヤー移動
- nested workflow の信頼性
- time remap / transform 変換の整合

コード上の未完了箇所:

- [PreCompose.cppm](X:/Dev/ArtifactStudio/ArtifactCore/src/Composition/PreCompose.cppm:184)
- [PreCompose.cppm](X:/Dev/ArtifactStudio/ArtifactCore/src/Composition/PreCompose.cppm:266)
- [PreCompose.cppm](X:/Dev/ArtifactStudio/ArtifactCore/src/Composition/PreCompose.cppm:286)
- [PreCompose.cppm](X:/Dev/ArtifactStudio/ArtifactCore/src/Composition/PreCompose.cppm:294)

補助分析:

- [COMPOSITION_PRECOMPOSE_ANALYSIS_2026-04-17.md](X:/Dev/ArtifactStudio/docs/analysis/COMPOSITION_PRECOMPOSE_ANALYSIS_2026-04-17.md:672)

---

## 3. Text Animator の timeline 統合

### なぜ不足扱いか

Text animator engine 自体はかなり育っているが、
AE 的な「timeline 上で追える」「preset を再利用できる」
という編集体験はまだ途中。

### いまあるもの

- `TextAnimatorEngine`
- `ArtifactTextLayer` への統合
- wiggly / range selector データ
- property editor 側の一部 preset 導線

コード:

- [TextAnimator.cppm](X:/Dev/ArtifactStudio/ArtifactCore/src/Text/TextAnimator.cppm:15)
- [ArtifactTextLayer.cppm](X:/Dev/ArtifactStudio/Artifact/src/Layer/ArtifactTextLayer.cppm:2253)
- [ArtifactPropertyEditor.cppm](X:/Dev/ArtifactStudio/Artifact/src/Widgets/PropertyEditor/ArtifactPropertyEditor.cppm:1520)

### まだ足りないもの

- animator property track の timeline 表示
- range / wiggly selector の操作感整理
- preset browser / reuse flow
- effect parameter と同じ編集文法

根拠:

- [MILESTONE_TEXT_ANIMATOR_INTEGRATION_2026-04-27.md](X:/Dev/ArtifactStudio/docs/archived/MILESTONE_TEXT_ANIMATOR_INTEGRATION_2026-04-27.md:36)
- [MILESTONE_TEXT_EFFECT_WORKFLOW_BRIDGE_2026-05-25.md](X:/Dev/ArtifactStudio/docs/done/MILESTONE_TEXT_EFFECT_WORKFLOW_BRIDGE_2026-05-25.md:19)
- [MILESTONE_AFTER_EFFECTS_PARITY_GAP_2026-05-28.md](X:/Dev/ArtifactStudio/docs/planned/MILESTONE_AFTER_EFFECTS_PARITY_GAP_2026-05-28.md:57)

---

## 4. Track Matte / Mask / Blend の正確性

### なぜ不足扱いか

未実装ではないが、制作ソフトとして最も信用を落としやすい領域。
AE parity では「できる」より「破綻しない」が重要。

### いまあるもの

- matte 適用経路
- premultiplied alpha を意識した mask path
- blend / render contract の文書化

コード:

- [ArtifactCompositionRenderController.cppm](X:/Dev/ArtifactStudio/Artifact/src/Widgets/Render/ArtifactCompositionRenderController.cppm:1509)
- [LayerMask.cppm](X:/Dev/ArtifactStudio/Artifact/src/Mask/LayerMask.cppm:179)

### まだ足りないもの

- matte order の完全整理
- premultiplied / straight alpha の境界統一
- mask と blend の組み合わせ検証
- UI 上の reason 表示

関連:

- [MILESTONE_AE_PARITY_EXECUTION_2026-04-29.md](X:/Dev/ArtifactStudio/docs/archived/MILESTONE_AE_PARITY_EXECUTION_2026-04-29.md:17)
- [BLEND_MASK_COMPOSITION_CONTRACT_2026-05-08.md](X:/Dev/ArtifactStudio/docs/technical/BLEND_MASK_COMPOSITION_CONTRACT_2026-05-08.md:1)
- [RENDER_FORMAT_CONTRACT_2026-05-16.md](X:/Dev/ArtifactStudio/docs/technical/RENDER_FORMAT_CONTRACT_2026-05-16.md:1)

---

## 5. Proxy workflow

### なぜ不足扱いか

素材が重くなったときの逃げ道として、AE 系ツールでは proxy はかなり重要。
この repo では UI 側に導線があるぶん、未完成さが逆に目立つ。

### いまあるもの

- Project 側の generate proxy 導線
- layer 側の proxy path 保持

コード:

- [ArtifactProjectManagerWidget.cppm](X:/Dev/ArtifactStudio/Artifact/src/Widgets/ArtifactProjectManagerWidget.cppm:3595)
- [ArtifactVideoLayer.cppm](X:/Dev/ArtifactStudio/Artifact/src/Layer/ArtifactVideoLayer.cppm:1060)

### まだ足りないもの

- 実 proxy 生成の完成
- workflow の service 一本化
- preview / cache / proxy の使い分け整理

現状の明示的な不足:

- [ArtifactVideoLayer.cppm](X:/Dev/ArtifactStudio/Artifact/src/Layer/ArtifactVideoLayer.cppm:1072)

関連:

- [MILESTONE_VIDEO_PROXY_IMPROVEMENT_2026-03-28.md](X:/Dev/ArtifactStudio/docs/planned/MILESTONE_VIDEO_PROXY_IMPROVEMENT_2026-03-28.md:15)

---

## 不足ではないが、まだ弱い領域

次は「無い」とは言いにくいが、AE としてはまだ磨きたいもの。

- parent layer 基礎
  - [ArtifactAbstractLayer.cppm](X:/Dev/ArtifactStudio/Artifact/src/Layer/ArtifactAbstractLayer.cppm:1019)
- adjustment layer 基礎
  - [ArtifactTestAdjustmentLayer.cppm](X:/Dev/ArtifactStudio/Artifact/src/Test/ArtifactTestAdjustmentLayer.cppm:41)
- expression 基礎
  - [ExpressionEvaluator.cppm](X:/Dev/ArtifactStudio/ArtifactCore/src/Script/Expression/ExpressionEvaluator.cppm:379)
- marker 基礎
  - [ArtifactInOutPoints.cppm](X:/Dev/ArtifactStudio/Artifact/src/Composition/ArtifactInOutPoints.cppm:317)

これらは「不存在」ではなく、「使い込みのための UI / 契約 / 一貫性」がまだ弱い。

---

## 優先順の提案

AE としての不足を埋める順番は、現時点では次が自然（Graph Editor は 2026-07-08 訂正で完了済みのため除外）。

1. Track Matte / Mask / Blend の正確性
2. Precompose の実務完成度
3. Text Animator の timeline 統合
4. Proxy workflow

理由:

- 1 と 2 は制作体験の「気持ちよさ」と「信用」を直接決める
- 3 は AE ワークフローの中核だが、土台は既にある
- 4 は価値が高いが、既存 engine を前提に UI 統合中心で進められる
- 5 は重素材の運用で重要だが、まず editor の中心導線を固めたい

---

## メモ

- この文書は「現行 repo を読んだうえでの不足メモ」であり、ビルド・実機検証は行っていない
- 既存の parity 文書を否定するものではなく、実装済み土台と未完成ワークフローを切り分けるための補助メモ
- 共有版の入口は [docs/shared/ai-tech-memos/INDEX.md](X:/Dev/ArtifactStudio/docs/shared/ai-tech-memos/INDEX.md:1)
- まず総括だけ読むなら [AFTER_EFFECTS_PARITY_MASTER_SUMMARY_2026-05-30.md](X:/Dev/ArtifactStudio/docs/shared/ai-tech-memos/AFTER_EFFECTS_PARITY_MASTER_SUMMARY_2026-05-30.md:1)
- ざっと確認するなら [AFTER_EFFECTS_PARITY_CHECKLIST_2026-05-30.md](X:/Dev/ArtifactStudio/docs/shared/ai-tech-memos/AFTER_EFFECTS_PARITY_CHECKLIST_2026-05-30.md:1)
- 迷ったら [AFTER_EFFECTS_PARITY_HANDOFF_2026-05-30.md](X:/Dev/ArtifactStudio/docs/shared/ai-tech-memos/AFTER_EFFECTS_PARITY_HANDOFF_2026-05-30.md:1)
- 答えが揃っていない論点は [AFTER_EFFECTS_PARITY_OPEN_QUESTIONS_2026-05-30.md](X:/Dev/ArtifactStudio/docs/shared/ai-tech-memos/AFTER_EFFECTS_PARITY_OPEN_QUESTIONS_2026-05-30.md:1)

---

## 補足: 外部AI 調査メモ

別のAIに AE ライク機能の不足を整理してもらった要約を、比較用のメモとして残す。
この一覧は「どこから手を付けると制作機としての信用が上がるか」という感覚をつかむためのもので、現行コードの厳密な再検証までは含まない。

### P0 - 即座に対処が必要

- RAM プレビュー / キャッシュの安定性
  - `requested` と `ready` の状態契約が未整備
- トラックマット / アルファ合成の正確性
  - マット連鎖の評価順にバグの疑い
- ブレンドモード
  - 2026-07-08 時点で 33 モード実装済み（`Layer.Blend` enum: Normal～SilhouetteLuma、Dissolve/DancingDissolve/Stencil/Silhouette 系含む）。AE 標準セットはほぼ埋まっており「18/38」という古い記述は誤り。

### P1 - コア生産性

- キーフレーム補間 / グラフエディタ
  - Curve Editor（Value/Speed グラフ・ベジエハンドル編集）は実装済み。残るは Hold / Roving / tangent 編集の操作性向上（2026-07-08 訂正）
- テキストアニメーター UX
  - Range Selector / CJK / timeline 表示が未完成
- モーションブラー
  - 実装の骨はあるが UI 配線と一貫性が弱い
- アジャスタメントレイヤー
  - スタブ段階で、レンダーパス統合が未完成
- 親子階層 / トランスフォーム伝播
  - データ構造はあるが伝播チェーンがまだ不完全

### P2 - 標準的なプロ機能

- マーカーシステム
  - コンポ / レイヤーともに未実装扱い
- シェイプレイヤー演算子
  - Trim Path / Repeater / Boolean ops / パスアニメーションが不足
- プリコンポーズ完全ワークフロー
  - ネスト、タブ開き、属性保持が不完全
- レイヤースタイル
  - Drop Shadow / Glow / Bevel などが不足
- タイムリマップ / フレームブレンド
  - Optical Flow 相当がない
- エクスプレッションエンジン
  - パーサーと標準関数は実装済み（`wiggle()` / `valueAtTime()` / `loopIn()` / `loopOut()` / `thisComp` / `thisLayer`）。不足は主に **pick whip（UI でのプロパティ紐付け）** と AE 互換 stdlib 拡充。

### P3 - 高度な機能

- エフェクト数
  - 現在の種数から大幅に増やす余地がある
- カラーマネジメント (OCIO / ACES)
  - 基盤はあるが production pipeline は未実装
- 3D カメラトラッカー
  - 未実装
- Plugin SDK / AEX 互換
  - OFX スタブ段階
- テンプレートシステム (.mogrt 相当)
  - 未実装
- Python API 完全カバレッジ
  - 部分的

### このメモから読めること

- P0 は「機能の有無」より「制作中に壊れないか」が主題
- P1 は「実際の編集体験を AE に近づける」領域
- P2 は「標準的なプロ機能を埋める」段階
- P3 は「互換・拡張・業務連携」の長期課題

### 既存メモとの関係

- 既存の [`MILESTONE_AFTER_EFFECTS_PARITY_GAP_2026-05-28.md`](X:/Dev/ArtifactStudio/docs/planned/MILESTONE_AFTER_EFFECTS_PARITY_GAP_2026-05-28.md:1) と大枠は一致する
- この補足は、外部AI の調査結果を比較参照できるように残すためのもの
- 優先順位の細部は、現行コードの再確認で詰める前提にする
