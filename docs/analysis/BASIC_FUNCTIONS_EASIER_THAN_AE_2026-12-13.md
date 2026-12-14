# AEを超える使いやすさのための基本機能強化提案

**最終更新:** 2026-12-13
**ステータス:** Proposal（未着手・調査のみ。実装計画の確定ではない）
**対象リポジトリ:** `ArtifactStudio`（parent, `main` ブランチ, 調査時点 HEAD `5a49bd02` 2026-12-12 "build: reduce Clang module compile graph"）。子リポジトリ `Artifact/` / `ArtifactCore/` / `ArtifactWidgets/` は読み取りのみで調査した。
**位置づけ:** 既存の AE 系分析（`AE_PAIN_POINT_IMPROVEMENT_MAP_2026-08-13.md`、`AFTER_EFFECTS_MISSING_FEATURES_CURRENT_2026-05-28.md`、`ae_maturity_additional_analysis*.md` ほか）とは重複しない範囲で、「基本機能の使いやすさ」を AE と比較し、AE を超えるための提案だけを独立ファイルにまとめたもの。採用されれば機能ごとに `docs/planned/MILESTONE_..._<date>.md` へ分割する前提（`HIGH_PRIORITY_NEW_DEV_CANDIDATES_2026-12-01.md:146` の運用に倣う）。

---

## 0. 結論サマリ

**結論：データモデルとエンジンは既に AE の基本機能に匹敵〜超過している。不足は「機能の有無」ではなく「表面（入口・一貫性・可視性・Undo・フィードバック）」にある。**

コード調査で確認できた事実（詳細は §3・§7、各提案の根拠参照）:

- マスク／トラックマット／シェイプ／テキスト／ブレンド35種／式エンジン／Time Remapping コア／マーカーのモデルは完成しており、AE の基本操作を支える基盤は揃っている。
- 一方で、AE 習慣の入口から基本操作に届かない箇所が多数ある。代表例:
  - 「新規コンポジション」が入口によって3通りある（完全ダイアログ／2段の簡易ダイアログ／Welcome からは即 HD 生成）— `Artifact/src/Widgets/Menu/ArtifactFileMenu.cpp:552-605`、`Artifact/src/Widgets/ArtifactMainWindow.cpp:1840-1845`
  - カメラツールボタンは購読者なしの死にボタン（チェック表示されるが何も起きない）— `Artifact/src/Widgets/ArtifactToolBar.cpp:691`（発行のみ、購読ゼロを確認）
  - 自動保存の Enable チェックが設定に保存されず、オフにしても自動保存が止まらない — `Artifact/src/Widgets/Dialog/ApplicationSettingDialog.cpp:559`
  - 作成ダイアログの「Start Time:」欄が `getInitParams` で読み出されず、設定しても 0 始まりになる — `Artifact/src/Widgets/Dialog/ArtifactCreateCompositionDialog.cpp:460-462`（読み出し側検索でも確認）
- キーボード体系は `ShortcutBindings`（199 ID、`ArtifactCore/include/UI/ShortcutBindings.ixx:224`）があるのに、固定キー直書きが多数残存し、設定画面のコンテキスト分類は ID 範囲の決め打ちで誤分類する（§7 P4）。
- Undo の穴がある: `[`/`]` によるレイヤー移動・トリム、複数レイヤー削除（1件ずつ Undo）、コンポ作成/削除（`docs/analysis/DCC_THIN_AREA_SURVEY_2026-11-18.md` §6）。
- 「Preview Work Area」は再生せずキャッシュ範囲設定だけを行う、`I` キーは画面によって Work Area と In-Out の2つの意味を持つ 等、表示と実挙動の不一致がある。

したがって AE を超えるための方針は「新エンジン追加」ではなく、**既存資産を AE 習慣の入口から届くようにitinし、死にコントロールとUndoの穴をなくし、状態を常に見えるようにする**ことである（§5 の設計原則、§7 の提案 P1–P18）。

最優先（小規模・高信頼）:

1. 新規コンポ入口の統一＋開始タイムコード配線（P1, P2）
2. 「Preview Work Area」が実際に再生する／ループ表示の是正（P10）
3. `[`/`]` と複数削除の Undo マクロ化（P12）
4. Opacity をタイムライン Transform に入れる（P7、AGENTS の Transform-only ルール内）
5. Project パネルから Interpret Footage と安全な再リンクに届くようにする（P13）

---

## 1. 調査範囲・方法・証拠基準

### 1.1 Walk route（調査経路）

```
起動/Welcome → プロジェクト作成 → 素材インポート → コンポ作成
→ ビューポート（ツール/ギズモ/マスク/シェイプ/テキスト）
→ タイムライン（レイヤー行/キー/グラフ/マーカー/範囲）
→ 再生（Transport/RAMプレビュー）→ Undo/履歴
→ 式 → 描画キュー/書き出し → 保存/自動保存/復旧
```

4領域を並行調査した: (a) タイムライン/再生/ショートカット/Undo、(b) ビューポート/ツール/レイヤー種別・マスク/シェイプ/テキスト・3D、(c) プロジェクト/アセット/インポート/保存/描画/設定/ワークスペース、(d) 既存文書の棚卸し（重複除外）。

### 1.2 証拠基準

- **FACT**: コードまたは文書で直接確認（`ファイル:行` を付記）。
- **NOT FOUND**: 検索範囲で見つからなかった（「存在しない」とは断定しない）。
- **HYPOTHESIS / 未検証**: 推測。実機（人間による GUI 操作）またはビルド許可後の確認が必要なものは、その旨を明記する。
- 本調査では **ビルド・テスト実行・Windows GUI 操作は一切行っていない**（`AGENTS.md` の「ビルドはユーザー明示指示まで禁止」「Windows UI 操作の既定禁止」に従う）。したがって「`X` が動作する/しない」という主張は静的コード根拠の範囲であり、実行時確認は §9 の計測計画に委ねる。

### 1.3 調査時点の留意事項

- 作業ツリーは調査開始時点で多数の未コミット変更を含む（`Insight.md`、複数テスト、`docs/planned/*` 等）。本提案はそれらの内容に依存せず、HEAD のコードを根拠にする。
- `Artifact_dev_review/` は未追跡のレビュー用コピーであり、根拠から除外した。

---

## 2. 制約（提案が必ず従うもの）

`AGENTS.md`（最終更新 2026-12-09 版）から、本提案の前提となる制約を明示する。実装時にこれらを破る提案は §7 内で「設計レビュー要」と標記した。

| 制約 | 内容 | 提案への影響 |
|---|---|---|
| 新規シグナル＆スロット接続の禁止 | グローバル配線・中央集権イベントを導入しない。既存サービス/コマンド/イベント経路の再利用が前提 | P3/P13/P17 は既存 `ActionManager`・サービスAPI・既存ダイアログの流用で設計する |
| キーボード操作はローカルバインド必須 | 操作キーは `ShortcutBindings` の `ShortcutId`＋既定キー＋所有コンテキストで登録し `matches()` で判定。`event->key()==` 直書き・フォールバック禁止 | P4（固定キー移行）が前提。Phase 1 の小提案でも新規固定キーを増やさない |
| タイムライン左ペインは Transform のみ | `Motion`/`Components`/物理/エフェクト等を露出させない。例外はマスク/マット専用行と Text Animator（2026-09-26 承認済み）のみ | P7（Opacity は Transform 寄せで準拠可能）、P18 のスイッチ列は例外レビュー要 |
| Playback Transport は `ArtifactPlaybackService` が唯一の所有者 | UI から Composition/Engine/個別Controller へ直接送らない | P9 は統一作業であり、並行経路の追加はしない |
| QtCSS / `setStyleSheet()` 新規追加禁止、`QColorDialog` 新規使用禁止 | 見た目はパレット/owner-draw/テーマトークンで、色選択は `FloatColorPicker` | 全提案で新規 CSS なし |
| ホットパスにアロケーションを持ち込まない | プレビュー更新は既存 override/commit 経路を使い、フレーム毎の確保・再生成をしない | P19 のライブスクラブは既存アニメーター override の先例に倣う |
| GPU/Diligent 経路優先 | ソフトレンダラーへの新規機能追加はしない | プレビュー品質提案は GPU 経路の露出に限る |
| 開発優先順位（2026-07-27） | 静止画 > 連番画像 > シェイプ > 画像処理・合成 > 3D。動画対応は後回し | 連番の Interpret（ループ等）は優先順位2位に直結するため P13 に含める。動画固有の提案はしない |
| 子リポジトリ編集はユーザー明示依頼時のみ | `Artifact/` 等への編集・コミット・push は別途依頼が必要 | 本ファイルは親側 `docs/` の提案に閉じる。実装着手時に子編集許可を確認する |

---

## 3. 現状マップ（既に強い資産）

AE 超えは「ゼロからの追加」ではなく、既存資産の露出・統一で達成できる。調査で確認した主要資産:

| 領域 | 既存資産（FACT） | 根拠 |
|---|---|---|
| プロジェクト | 検索＋種別フィルタ＋未使用のみ表示、List/Tile、依存グラフ、名前変更ダイアログ（Undo委譲） | `Artifact/include/Widgets/ArtifactProjectManagerWidget.ixx:148`、`Artifact/src/Widgets/ArtifactProjectManagerWidget.cpp:6899,6936,6954`、`:3670` |
| インポート | 専門ピッカー（連番検出・検索・種別フィルタ）＋グループ確認ダイアログ、PSD レイヤー、ドラッグ＆ドロップ | `Artifact/src/Widgets/Dialog/ArtifactImportAssetsDialog.cpp:434-866`、`Artifact/src/Widgets/Menu/ArtifactFileMenu.cpp:645-702` |
| コンポ作成 | プリセット/W×H/PAR/fps/期間/背景（`FloatColorPicker`）/アンカーグリッドの完全ダイアログ、既存コンポ設定ダイアログ | `Artifact/src/Widgets/Dialog/ArtifactCreateCompositionDialog.cpp:394-728`、`...MenuSettings.cpp:452+` |
| 保存/復旧 | 非同期保存、連番コピー保存＋バックアップ復元、自動保存マネージャ（原子書き込み・検証・保持20件）、クラッシュ回復プロンプト | `Artifact/src/Project/ArtifactProjectManager.cpp:889-991`、`Artifact/include/Project/ArtifactAutoSaveManager.ixx:64-274`、`Artifact/src/AppMain.cpp:5121-5162,7471-7485` |
| ビューポート | 2Dギズモ（移動/回転/スケール/アンカー、スナップ、多対象、Fit/Align/Distribute）、3Dギズモ（World/Local/View、軸、数値入力）、数値タイピング（Esc取消/Enter確定） | `Artifact/include/Widgets/Render/TransformGizmo.ixx:56-154`、`Artifact3DGizmo.ixx:37-124`、`ArtifactCompositionEditor.cpp:7646-7710` |
| レイヤー | 静止画/連番、Solid/Null/Adjustment/Shape（多コンテンツ・オペレータ・パスアニメーション）/Text（アニメーター）/Camera/Light/3Dモデル、透過・ブレンド35種、親子（循環ガード＋pick-whip＋Undo）、マスク（モード/feather/expansion/アニメーション可）、トラックマット | `Artifact/include/Layer/ArtifactShapeLayer.ixx:68-432`、`ArtifactTextLayer.ixx:88-207`、`Artifact/include/Mask/MaskPath.ixx:39-133`、`ArtifactLayerMatte.ixx:17-49`、`ArtifactCore/include/Layer/LayerBlend.ixx:12-47` |
| タイムライン | ドープシート編集（コピー/貼付/イージングコピー/ナッジ/反転/分配/補間メニュー/ロービング）、Ripple Trim/Delete、波形・キャッシュバー・ワークエリアバー、数値スクラブ（クリック編集ダイアログ併用）、レイヤー検索基盤 | `Artifact/src/Widgets/ArtifactTimelineWidget.cpp:10603+`、`ArtifactTimelineTrackPainterView.cpp:10251-10496`、`docs/planned/MILESTONES_BACKLOG.md:1273-1310` |
| グラフ | 値グラフ＋ベジェハンドル＋派生速度グラフ＋ソルバ、自動/平坦/線形/折れ/統一/ホールド系セッター | `Artifact/include/Widgets/ArtifactCurveEditorWidget.ixx:60-114` |
| 再生 | `ArtifactPlaybackService`（再生/シャトル/ループ/ピンポン/範囲/スキップ、RAM＋ディスクプレビューキャッシュAPI）、再生パネル、マーカー/チャプタ | `Artifact/include/Service/ArtifactPlaybackService.ixx:101-300`、`Artifact/src/Widgets/Control/ArtifactPlaybackControlWidget.cpp:621-957` |
| Undo/履歴 | 数十種の Undo コマンド、マクロコマンド、履歴タイムライン（チェックポイント・分岐・非破壊 inspection・復元）— AE の履歴パネルを超える資産 | `Artifact/include/Undo/UndoManager.ixx:48-1795`、`docs/WIDGET_MAP.md:134-135` |
| 式 | 式エンジン（`thisComp`/`thisLayer`/`index` 等）、式コパイロット（インライン編集・プレビュー文脈・参照ドロップ）、式プリセット保存/読込 | `ArtifactCore/include/Script/Expression/`、`ArtifactCore/include/Property/AbstractProperty.ixx:258-261`、`Artifact/src/Widgets/ArtifactPropertyWidgetShared.cpp:1159-1234` |
| 描画 | 形式プリセット約25種（H.264/H.265/ProRes/DNxHD/WebM/WAV/FLAC/GIF/EXR等）、ジョブ範囲指定（全体/現在フレーム/ワークエリア/選択レイヤー）、クイック書き出し、出力先ピッカー（バージョン・フレームトークン・衝突回避） | `Artifact/src/Render/ArtifactRenderQueuePresets.cpp:26-320`、`Artifact/src/Widgets/Menu/ArtifactCompositionMenu.cpp:299-378`、`ArtifactFileMenu.cpp:745-891` |
| 設定/ワークスペース | 検索付き設定ダイアログ10カテゴリ、プロジェクト上書きリセット、ワークスペース10モード、カスタムレイアウトプリセット保存/復元、起動時レイアウト永続化 | `Artifact/src/Widgets/Dialog/ApplicationSettingDialog.cpp:2804-3033`、`Artifact/include/Core/ArtifactWorkspaceModeTypes.ixx:5-16`、`Artifact/src/AppMain.cpp:7511-7586` |
| 診断/ヘルプ | 診断情報エクスポート、キーボードチートシート（Ctrl+/）、Welcome（新規/インポート/最近使った項目）、プロジェクト開始テンプレート | `Artifact/src/Widgets/Menu/ArtifactHelpMenu.cpp:50-292`、`ArtifactWelcomeWidget.cpp:178-260`、`ArtifactFileMenu.cpp:377-437` |

テスト資産（FACT、命名から確認）: `ShortcutBindingsContractTest.cpp`、`PlaybackRangeServiceContractTest.cpp`、`UndoManagerContractTest.cpp`、`ArtifactTimelinePropertyGroupContractTest.cpp`、`CurveEditorStandaloneTest.cpp`、`ArtifactProjectViewContractTest.cpp`、`ArtifactProjectRoundTripTest.cpp`、`AssetSequenceDetectionContractTest.cpp`、`tests/Artifact/RenderQueueLayerImageIntegrationTest.cpp`（描画実行系）等。逆に AutoSave／CommandPalette／RenderQueuePreset／InterpretFootage UI／Workspaceモード／Marker／WorkArea 専用テストはファイル名では見つからない（NOT FOUND）。

---

## 4. AE 基本機能との比較（要旨）

判定基準: 「モデルの有無」ではなく「AE ユーザーが同じ手で辿り着き、同じ結果が得られるか」を優先する。

| AE 基本操作 | Artifact の現状（要旨） | 判定 |
|---|---|---|
| 新規コンポ（Ctrl+Nで設定） | 入口3通り・結果が異なる（§7 P1） | 未達（表面） |
| 素材の読み込み・連番・Interpret | ピッカー＋連番検出は強い。Interpret は Asset Browser のみ、fps既定24固定、ループ指定なし | 一部未達 |
| レイヤー作成（Solid/Null/Shape/Text/Camera） | メニュー完備。カメラツールは死にボタン、テキストはモーダル編集 | 一部未達 |
| Transform（位置/回転/拡縮/アンカー/不透明度） | タイムラインに Opacity が無い、数値ドラッグでライブ変化しない | 未達（表面、小） |
| 親子付け・ピックウィップ | サービスガード＋Undo＋pick-whip あり。狭いタイムラインでは列自体が消える | 一部未達 |
| キーフレーム＆グラフ | ドープシート/グラフは充実。ダブルクリック往復・右クリックメニュー・範囲選択に癖がある | 一部未達 |
| Time Remapping / Stretch | コアはあるがタイムライン行に出ない、数値 Stretch ダイアログなし、遅くする操作が既存キーを消す | 未達（表面） |
| マスク/トラックマット | モデル完備。新規マスク入口なし、矩形ツールの意味がAEと逆、TrkMat選択がAltドラッグのみ | 一部未達 |
| マーカー | 追加はできるが編集/ドラッグ/レイヤーマーカーなし | 未達 |
| 範囲（Work Area / In-Out） | 2系統が同じキーで意味が分裂 | 未達（一貫性） |
| プレビュー（RAMプレビュー） | サービス・キャッシュバーはあるが「Preview Work Area」が再生しない、1キー起動なし | 一部未達 |
| Undo | 概ね強い。`[`/`]`・複数削除・コンポ作成削除に穴 | 一部未達 |
| 式 | エンジン＋コパイロットはAE以上も、タイムラインのストップウォッチ入口がない | 一部未達 |
| 描画キュー/プリセット | 形式プリセットは豊富だがキューUIからカタログに届かない、Watch Folderなし | 一部未達 |
| 保存/自動保存/復旧 | 連番保存・自動保存・回復は強いが Enable チェックが死に設定 | 一部未達（小） |
| 検索（コマンド/効果/項目） | パネル毎の検索はある。横断コマンドパレットは既定OFF＋ダミー | 一部未達 |
| ワークスペース/設定/ショートカット | レイアウト保存は強い。モード切替は表示/非表示のみ、固定キー残存 | 一部未達 |

「AE を超える」余地として既に先行している点: 履歴タイムライン（チェックポイント・分岐・非破壊 inspection）、スコア付き再リンク候補、式コパイロット、診断エクスポート、フィルムストリップ（前後フレーム比較・差分）、アニメーション意味区間エディタ（ENTER/IDLE/ANIMATE/EXIT 単一Undoリタイム）。これらは維持し、基本操作の表面を揃えることが近道である。

---

## 5. 設計原則（AE を超えるための7原則）

各提案はこの原則で正当化する。原則に反する案（新しい平行経路の追加など）は採用しない。

1. **入口は1つに統一する。** 同じ操作が入口によって結果を変えない（新規コンポ、I/O、グラフ表示など）。
2. **Undoできない操作を作らない。** 破壊的操作は記録（Undo/マクロ/チェックポイント）の対象にする。確認ダイアログで代替しない。
3. **表示されるコントロールは必ず効く。** 死に設定・未配線フィールド・嘘をつくツールチップを残さない。効かない場合は事前警告で理由を示す（P2）。
4. **状態は常に見える。** キャッシュ範囲、再生範囲の意味、描画プリセット、欠落素材を、隠れた設定ではなく画面に出す。
5. **数値と時刻は「言語」で入力できる。** 算術（既存 Quick Calc ✅）に加え、相対値・秒/フレーム/タイムコード表記を同一フィールドで受け付ける（P19）。
6. **既定値は文脈から継承する。** コンポは素材から寸法/fpsを引き継ぐ選択肢を持ち、連番fpsの既定はコンポfpsにする（現状24固定）。
7. **編集を止めるモーダルを減らす。** プレビュー生成・描画・再リンク候補提示は編集画面を奪わない（既存 Detached Task の方針に倣う）。

---

## 6. 提案一覧

凡例: Phase 0＝計測・監査のみ（コード変更なし）、1＝小規模・高信頼、2＝中規模、3＝大規模/設計レビュー要。Scope: S/M/L。Confidence は証拠の強さ（H/M/L）。

| ID | 提案 | Phase | Scope | Conf. | 種別 |
|---|---|---|---|---|---|
| P1 | 新規コンポ／新規プロジェクト入口の統一＋Match Footage Settings | 1(+2) | S/M | H | UX・一貫性 |
| P2 | 死にコントロール監査と事前警告（表示=実効の保証） | 0→1 | S/M | H | 品質・UX |
| P3 | コマンドパレット正式化（検索を1か所に集約） | 2 | M | H | 新規露出 |
| P4 | ショートカット体系の統一（コンテキスト登録＋固定キー移行） | 1→2 | M/L | H | 一貫性・品質 |
| P5 | グラフ表示の単一トグルと双方向導線 | 1/2 | S/M | H | UX |
| P6 | キー選択のAE互換化（範囲選択・共通box選択・ナッジ復帰） | 2 | M | H | UX |
| P7 | タイムライン左ペインの最小拡張（Opacity→Transform） | 1 | S | H | UX |
| P8 | マーカーの編集可能化（ドラッグ/ダイアログ/レイヤーマーカー） | 2 | M | H | 新規機能 |
| P9 | 再生Transportの一本化と3画面均一化 | 2 | M | H | 一貫性・品質 |
| P10 | RAMプレビューを1キーで、押したら再生する | 1 | S | H | UX |
| P11 | 範囲の意味統一（Work Area / In-Out / Selection） | 2 | M | H | 一貫性 |
| P12 | Undoの穴を塞ぐ（`[`/`]`・複数削除・コンポ作成削除） | 1/2 | S/M | H | 品質 |
| P13 | インポート/再リンク/Interpret のAE習慣導線＋連番ループ | 1/2 | M | H | UX・新規露出 |
| P14 | 描画プリセットの到達性（＋Watch Folder検討） | 2/3 | M/L | H/M | UX |
| P15 | マスク/トラックマット/シェイプの入口意味論 | 1/2 | S/M | H | UX |
| P16 | テキストのインライン編集（モーダル脱却） | 2/3 | M/L | H/M | UX |
| P17 | カメラツールとツール切替の実効化 | 2 | M | H | 品質・UX |
| P18 | レイヤースイッチ列の検討（3D/ブラー/ガイド＋狭幅対策） | 2/3 | M | M | UX（レビュー要） |
| P19 | 数値・時刻入力の統一言語＋ライブスクラブ | 2 | M | H | UX |
| P20 | ワークスペースのモード別レイアウト＋プロジェクト設定（色）画面 | 2 | M | H/M | UX |
| P21 | 設定検索の完全性（検索できない設定ページの解消） | 1/2 | S/M | H | UX |
| P22 | プロジェクトビューの列ソート到達性（見えないソート状態の可視化） | **撤回**（第5周で実装済みと確定・§18参照） | — | — | — |

（P20 は2件を含むため実装時は分割する。）

---

## 7. 提案詳細

### P1. 新規コンポ／新規プロジェクト入口の統一＋Match Footage Settings

- **AE:** `Composition > New Composition` は1つの設定ダイアログ。素材を選んで「Match Settings」で寸法/fps/期間を引き継げる。
- **現状（FACT）:** 完全ダイアログ（Compositionメニュー/Projectツールボックス）／Fileメニューはプリセット選択→名前の2段 `QInputDialog`（期間・背景なし、Ctrl+Shift+N）／Welcome はダイアログなしで HD プリセット即生成、の3通り。プリセットサブメニューは名前確認なしで即生成。— `Artifact/src/Widgets/Menu/ArtifactCompositionMenu.cpp:248-269,408-432`、`ArtifactFileMenu.cpp:552-605`、`Artifact/src/Widgets/ArtifactMainWindow.cpp:1840-1845`、`ArtifactWelcomeWidget.cpp:206-209`
- **摩擦:** 初心者が Welcome の「New Composition」で寸法/fpsを選べない。AE習慣で Ctrl+N 系を押すと不完全な簡易ダイアログが出る。同じ操作で結果が変わるため学習が蓄積しない。
- **提案:** Fileメニューと Welcome のハンドラを既存 `showCreate()`/完全ダイアログ経路へ寄せる（ハンドラ置換のみ、新規配線なし）。ワンクリックプリセットはサブメニューとして残す。Phase 2 で、素材選択時に寸法/fps/期間を継承する行（Match Settings 相当）を完全ダイアログに追加する。
- **Scope/Confidence:** S（統一）/ M（Match継承）、H。
- **リスク/依存:** Welcome のスクリーンリーダー/キーボード導線の維持。既存プリセット経路との二重化を避ける。
- **次の確認:** 完全ダイアログを「素材から開く」場合の初期値供給API（素材の寸法/fps取得）があるか1経路だけ確認。
- **受け入れ案:** 3入口すべてで同一ダイアログが開くこと、プリセット即生成はサブメニューからのみ、を `ArtifactProjectRoundTripTest` 系の契約テスト＋UIキャプチャ（ja/en）で確認。

### P2. 死にコントロール監査と事前警告（「表示されるものは効く」）

- **AE:** AEにも死に設定はあるが、Artifact では「設定したのに効かない」が静かに起きる箇所が複数見つかった。
- **現状（FACT）:**
  - 作成ダイアログ「Start Time:」欄が `getInitParams` で読まれない — `ArtifactCreateCompositionDialog.cpp:460-462,710-728`（本調査で再検索確認）
  - 作成ダイアログ Audio/Advanced ページは空シェル — `ArtifactCreateCompositionDialog.ixx:33-48`、`ArtifactCreateCompositionDialog.cpp:730-731`
  - 設定画面の自動保存 Enable が AppSettings に存在せず保存されない（間隔のみ保存）。タイマーは無条件に動く — `ApplicationSettingDialog.cpp:559-565`、`ArtifactCore/include/Application/ArtifactAppSettings.ixx:26-27`、`Artifact/src/AppMain.cpp:7471-7485`
  - 書き出し関連（Insight 2026-12-05 記録、未検証含む）: ビットレート欄が h264/h265/vp9 で無効、16/32bit連番が上流で8bitに頭打ち、モーションパス表示の二重系統 — `Insight.md` 2026-12-05 節（`Insight.md:1434-1448` 付近）
- **提案:** (a) Phase 0 で「表示されるが効かないコントロール」の棚卸しリストを作る（設定画面・作成ダイアログ・書き出し設定を横断）。(b) 配線できるものは配線する（開始タイムコード、自動保存Enableフラグ）。配線できないもの（ビット深度の実効上限等）は選択時に理由を表示する事前警告にする。(c) 空シェルのページは表示しないか、実項目を入れるまで無効理由を表示する。
- **Scope/Confidence:** S（開始TC・Enable配線）/ M（監査と警告の仕組み）、H（前2件）、M（Insight記録の再検証分）。
- **リスク/依存:** 警告の出し過ぎはノイズ。警告は「選択した瞬間に1回」に限定し、設定を上書きしない。
- **次の確認:** `ArtifactCompositionInitParams` に開始タイムコード相当のフィールドがあるか。無ければ保存形式への追加可否（後方互換）を設計レビュー。
- **受け入れ案:** 開始TCを設定して作成→タイムライン開始が一致、自動保存OFF→回復ポイントが作られない、を契約テストで確認。

### P3. コマンドパレット正式化（検索を1か所に）

- **AE:** AE 2024+ にもコマンド検索があるが、Artifact は既に実装を持ちながら既定 OFF で、ダミー項目を含む。
- **現状（FACT）:** ファジー検索＋MRUを持つパレットが実装済みだが `ARTIFACT_FEATURE_COMMAND_PALETTE` は既定 OFF（「shell only, no real action registration yet」と宣言）— `Artifact/CMakeLists.txt:2820-2844`。有効時も Echo/No-Op ダミーが混ざる — `ArtifactCommandPaletteWidget.cpp:416-433`。起動キーは `ShortcutBindings` ではなく固定 Ctrl+Shift+P で、プロファイラ切替と競合する — `ArtifactMainWindow.cpp:1918-1931,4705-4728`、`ArtifactCompositionEditor.cpp:16544`
- **提案:** (1) ダミーアクションを除去またはゲートし、実アクション収穫（既存 `refreshActionList` がメニュー/ActionManager から集める方式）を正規化する。(2) 起動キーを `ShortcutBindings` の専用IDに登録し競合を解消する。(3) 対象を「コマンド」に留めず、効果・プリセット・プロジェクト項目・プロパティへの検索を1画面に集約するステップを設計する（AE に無い横断検索＝AE超えの核）。(4) 既定ON/OFFは設計レビューで決める（少なくとも「OFFなのに存在する」状態を解消）。
- **Scope/Confidence:** S（ダミー除去＋キー登録）/ M（横断検索）、H。
- **リスク/依存:** AGENTS の新規配線禁止に抵触しない設計（既存収穫方式の流用）が前提。起動キーの既定値選定（Blender予約キーとの衝突調査）。
- **次の確認:** `ActionManager` 登録アクションの網羅率（メニューアクションとの差分）。
- **受け入れ案:** パレットから「新規ソリッド」「Glowプリセット適用」「素材名検索」がキーボードのみで辿れること。

### P4. ショートカット体系の統一（コンテキストを登録側へ＋固定キー移行）

- **AE:** 1つのキーマップで、すべての基本操作を再割当でき、競合が見える。
- **現状（FACT）:**
  - `ShortcutBindings` は199 IDあるがコンテキスト概念を持たず、設定画面が ID の数値範囲で「Timeline/Premiere等」を決め打ちし、範囲外IDは Timeline に誤分類される — `ArtifactCore/src/UI/ShortcutBindings.cpp:1382-1402`、`Artifact/src/Widgets/Dialog/ApplicationSettingDialog.cpp:1823-1884`
  - 同一既定キーの重複（Ctrl+C/V、Ctrl+0等）がコンテキストなしに併存し、設定画面の「同一コンテキスト内のみ競合」表示と実挙動がずれる — `ShortcutBindings.cpp:1083-1129`、`ApplicationSettingDialog.cpp:1919-1921`
  - 固定キー直書きが残存。特に `matches(...) || event->key()==...` という AGENTS 明文禁止のパターンが存在する — `ArtifactTimelineWidget.cpp:10431-10434`。CurveEditor のキー処理は全面固定キー、`ArtifactCurveEditorWidget.cpp:2409-2539`。再生系の並行固定KeyMap `ArtifactPlaybackShortcuts.cpp:267-353`
  - 再バインドが既存 `QAction`/`QShortcut` に伝播しない箇所がある（Timelineは7件のみ更新、AnimationMenuは change listener 未購読で構築時固定）— `ArtifactTimelineWidget.cpp:8967-8984,6257-6274`、`ArtifactAnimationMenu.cpp:1753-1989`
  - AE基本キーのID不足: 専用 Home/End、`,`/`.` フレーム送り、`[`/`]` トリム、B/N ワークエリア、numpad0 RAMプレビュー、`*` レイヤーマーカー等が enum に無い — `ShortcutBindings.ixx:15-224`
  - `R`/`S`/`G` がツール/ギズモ/スリップ等で重なる（Blender系予約との緊張は AGENTS.md が明記。設定のBlenderプロファイル側で回避している事実がある）— `ApplicationSettingDialog.cpp:2065-2066`
- **摩擦:** 設定画面でキーを変えてもメニュー表示が旧キーのまま、フォーカスによって同じキーが別操作になる、を探すこと自体が困難。
- **提案:** 段階的に (a) コンテキストを登録データに移し、設定画面の範囲決め打ちを撤去、競合検出を「登録コンテキスト内」で行う。(b) 触る画面から順に固定キーを `ShortcutId` へ移行（CurveEditor→Timeline→Playback→AnimationMenu の順。無関係な既存固定キーの一括移行はしない＝AGENTS方針）。(c) `QShortcut` は生成時に登録簿へ保持し、`addChangeListener` で再割当を伝播させる。(d) 不足IDを追加し、AE筋肉記憶（B/N、`,`/`.`、numpad0等）を既定値候補にする（Blender予約キー `G/R/S/X/Y/Z/Esc/Enter` との衝突は設定可能なコンテキスト別バインドで扱う）。
- **Scope/Confidence:** M（コンテキスト登録＋伝播）/ L（全面移行）、H。
- **リスク/依存:** 大規模なため面単位で分割し、各面の完了条件に「設定表示・保存/再読込・空バインド無効化・競合検出・別コンテキスト同キー可・対象外フォーカスで発火しない」（AGENTS 必須確認項目）を課す。
- **受け入れ案:** 既存 `ShortcutBindingsContractTest` を拡張し、コンテキスト競合・伝播・移行済みIDの契約を固定する（ビルド許可後に実行）。

### P5. グラフ表示の単一トグルと双方向導線

- **AE:** Shift+F3 でグラフ表示切替。キーをダブルクリックするとグラフがそのキーにフォーカスする。
- **現状（FACT）:** グラフ関連トグルが5系統併存し、Shift+F3 は「次を検索/ジャンプ」とも重なる — `ShortcutBindings.cpp:1101-1138`、`ArtifactTimelineWidget.cpp:6168-6179,6232-6244`。ドープシートのキーをダブルクリックしてもグラフへ行かない（コンテキストメニューの「Jump」のみ）— `ArtifactTimelineTrackPainterView.cpp:10155`。CurveEditor には右クリックメニューが無く、ダブルクリックでキーを追加もできない（Ctrl+クリック追加は無言）— `ArtifactCurveEditorWidget.cpp:2042-2052,2390-2407`。ハンドルをドラッグすると常時タンジェントが折れる（AEは両ハンドル一緒に動き、Alt/Ctrlで折る）— `ArtifactCurveEditorWidget.cpp:2250-2278`
- **提案:** トグルを1系統に集約（Shift+F3 をグラフ用に解放し、検索ジャンプ側は別IDへ）。ドープシートのダブルクリックでグラフ＋対象トラックへフォーカス。CurveEditor に右クリックメニュー（補間/イージング/ロービング）を新設し、既存ドープシートメニューと同一項目を出す。ダブルクリック追加は既存 Ctrl+クリックと併存可。ハンドルドラッグは「一緒に動く」を既定にし、Alt/Ctrl で折る方式に変える。
- **Scope/Confidence:** S（トグル集約・ハンドル規則）/ M（メニュー・往復導線）、H。
- **受け入れ案:** ドープシートでキーをダブルクリック→グラフで該当キーが選択状態、右クリックからイージング変更が1Undoで効く。

### P6. キー選択のAE互換化（範囲選択・共通box選択・ナッジ復帰）

- **AE:** Shift+クリックでキー間範囲選択。グラフでもドラッグで箱選択。Alt+←/→ で選択キーを1フレームナッジ。
- **現状（FACT）:** Shift+クリックは範囲選択ではなく単一キー追加になる — `ArtifactTimelineTrackPainterView.cpp:8357-8375`。CurveEditor は素ドラッグ＝パン＋選択解除で箱選択は Shift 必須（タイムラインと逆）— `ArtifactCurveEditorWidget.cpp:2133-2164`。Alt+←/→ は両ウィジェットで「クリップスライド」に使われ二重実装 — `ArtifactTimelineWidget.cpp:10740-10797`、`ArtifactTimelineTrackPainterView.cpp:12457-12521`
- **摩擦:** イージングしたい区間を Shift+クリックしても内部キーが選ばれず、誤った集合に F9 が効く。グラフで箱を描くと視点がパンし選択が消える。
- **提案:** Shift+クリック＝前回選択キーとの範囲選択（既存「Select Neighbor」導線を表面化）。CurveEditor の素ドラッグを箱選択に統一し、パンには中ボタン/スペース併用を割り当てタイムラインと揃える。Alt+左右はキーナッジに復帰させ、クリップスライドは専用キー/ツールに分離する（Blender予約と競合しないよう P4 のID追加と同時に決める）。
- **Scope/Confidence:** M、H。
- **受け入れ案:** 両エディタで同じ選択手続きが同じ結果になること、Alt+←/→ が選択キーのみを動かし1Undoであること。

### P7. タイムライン左ペインの最小拡張（Opacity → Transform）

- **AE:** Transform は Anchor/Position/Scale/Rotation/Opacity の5点セットで、`T` で Opacity を表示する。
- **現状（FACT）:** Opacity は `layer.opacity` として Layer グループにあり、タイムラインは非 Transform グループを隠すため表示されない — `Artifact/src/Layer/ArtifactAbstractLayerPropertyGroups.cpp:344-352`、`ArtifactAbstractLayerUtilities.cpp:99-107`（本調査で再確認）。
- **摩擦:** 静止画レイヤーのフェード（開発優先順位1位の最基本操作）がタイムラインで完結せず、Inspector へ行く必要がある。
- **提案:** 既存 `layer.opacity` プロパティを Transform グループへ移す（Transform-only ルールは維持されるため準拠可能）。あわせて左ペイン検索の接頭辞（`transform:` 等）への露出を確認する。`T` キー開示は P4 のID追加と同時に検討。
- **Scope/Confidence:** S、H。
- **リスク/依存:** Inspector 側の Layer グループ表示との重複・順序。既存テスト `ArtifactTimelinePropertyGroupContractTest` の更新要否。
- **受け入れ案:** タイムライン左ペインで Opacity のキーフレーム追加/スクラブ/グラフ遷移が Transform の他項目と同等に効く。

### P8. マーカーの編集可能化（ドラッグ/ダイアログ/レイヤーマーカー）

- **AE:** マーカーをダブルクリックでコメント/期間/色を編集、ドラッグで移動、`Shift+Ctrl+Alt+M` 等でレイヤーマーカー、`M` で次へ移動。
- **現状（FACT）:** コンポマーカーは読み取り専用ガイドで、ドラッグ/編集ダイアログなし。追加時は空コメント固定。モデルにある期間/タグ/リンク情報がタイムライン表示に落ちる。レイヤーマーカーは NOT FOUND — `ArtifactTimelineTrackPainterView.cpp:7059-7096`、`ArtifactTimelineWidget.cpp:10321-10326`、`Artifact/include/Composition/ArtifactInOutPoints.ixx:40-82`
- **提案:** まずコンポマーカーのドラッグ移動とダブルクリック編集ダイアログ（コメント/期間/色）を既存モデルで実装。レイヤーマーカーはモデル追加を伴うため Phase 2 の後半に分ける。マーカー操作は `ArtifactPlaybackService` 経由＋Undo記録（既存 InOut記録パターンの流用）に寄せる。
- **Scope/Confidence:** M（コンポ）/ M-L（レイヤー）、H。
- **受け入れ案:** マーカーをドラッグして1Undoで戻せる、ダイアログ編集が保存/再読込で保持される。専用契約テストを新設（現状 NOT FOUND）。

### P9. 再生Transportの一本化と3画面均一化

- **AE:** 再生操作はどこからでも同じ状態を駆動する（Home/End、ループ、速度、RAMプレビュー）。
- **現状（FACT）:** `ArtifactPlaybackService` を唯一所有者とする AGENTS ルールに対し、4経路に迂回が残る（ActiveContext優先、コントローラ直呼びフォールバック、タイムライン Home/End の直接呼び出し、CompositionEditor の独自 stop 語義）— `ArtifactTimelineWidget.cpp:10540-10566`、`ArtifactPlaybackShortcuts.cpp:385-475`、`ArtifactActiveContextService.cpp:54-106`、`ArtifactCompositionEditor.cpp:16973-16982`。3画面の機能差: タイムライン ヘッダは止/ループ/速度/RAM が無く、再生パネルには隠れた速度ボタンがある等 — `ArtifactTimelineWidget.cpp:7062-7091`、`ArtifactPlaybackControlWidget.cpp:894-915`
- **摩擦:** フォーカスした画面によって Space/JKL の効き先が変わり、再生位置・音声クロック・表示がずれる類の不具合の温床になる。
- **提案:** 迂回経路をサービスAPIへ集約する（各画面はサービスAPIと状態通知だけを使う）。画面間の機能差は「同一操作は同一API」を満たした上で、タイムライン ヘッダへの不足ボタン追加は密度レビュー後に行う。J/K/L のリリース時挙動は AE 互換（離してもシャトル継続、K/反対キーで停止）を設計レビューで決め、無言の現行差を解消する — `ArtifactTimelineWidget.cpp:10483-10524,10875-10881`
- **Scope/Confidence:** M、H。
- **受け入れ案:** AGENTS 必須確認（Play/Pause/Stop、Start/End、前後フレーム、スクラブ、ループがサービス状態・コンポ位置・タイムライン・ビューポート・再生パネルで一致）を契約テスト＋人間確認で実施。作業はサービス所有権の範囲に閉じ、新規配線はしない。

### P10. RAMプレビューを1キーで、押したら実際に再生する

- **AE:** numpad 0 で RAMプレビュー（レンダリングして再生）が始まる。
- **現状（FACT）:** 「Preview Work Area」ボタンは RAM 範囲を設定するだけで `play()` を呼ばず、押しても再生が始まらない — `Artifact/src/Widgets/Control/ArtifactPlaybackControlWidget.cpp:1637-1646`（本調査で再確認）。RAMプレビューの専用 `ShortcutId` は無く、再生パネルのチェックボックスで有効化する運用 — `ArtifactPlaybackControlWidget.cpp:929-932`
- **提案:** ボタンは「範囲設定＋再生」に改め、RAMプレビュー専用 `ShortcutId`（既定は numpad 0 候補、P4 の登録手順で）を追加する。キャッシュ進捗は既存スクラブバー表示を流用し、生成中は編集をブロックしない方針（§5 原則7）を確認する。
- **Scope/Confidence:** S、H。
- **受け入れ案:** ボタン1回でワークエリアがレンダリングされながら再生され、キーでも同一結果になる。

### P11. 範囲の意味統一（Work Area / In-Out / Selection）

- **AE:** Work Area（B/N）とレイヤー In-Out（`[`/`]`、I/O）の役割は区別されるが、キーと表示が一貫している。
- **現状（FACT）:** `I` キーがタイムラインでは Work Area 開始、再生系では In-Out 点を指し、画面間で意味が変わる — `ArtifactTimelineWidget.cpp:10527-10537`、`ArtifactPlaybackShortcuts.cpp:308-316`、`ArtifactPlaybackControlWidget.cpp:1809-1828`。再生範囲「Selection」は UI にあるがサービス側で未実装の旨が明記されている — `ArtifactPlaybackControlWidget.cpp:1193`、`ArtifactPlaybackService.cpp:641-643`
- **提案:** キーとラベルを「Work Area（B/N）」「In-Out（I/O）」に分離して統一し、両バーを同時表示して現在の再生範囲をラベルで明示する。Selection範囲は実装するか、実装するまで選択肢を無効理由付きで示す（死に選択肢を残さない＝P2原則）。
- **Scope/Confidence:** M、H。
- **受け入れ案:** どの画面からでも同じキーが同じ範囲を指すこと、Selection選択時に実際の再生範囲と表示が一致すること。

### P12. Undoの穴を塞ぐ（`[`/`]`・複数削除・コンポ作成削除）

- **AE:** すべての編集操作は Undo でき、複数削除も1操作で戻る。
- **現状（FACT）:**
  - `[`/`]` および Alt+`[`/`]` のレイヤー移動/トリムは Undo コマンドなしで直接変異する（同ハンドラ内の Ripple 系はコマンド化されているのに非対称）— `ArtifactTimelineWidget.cpp:724-792,10704-10724`
  - 複数レイヤー削除は確認ダイアログ＋レイヤー毎に1件ずつ Undo（12件削除に Ctrl+Z×12）— `ArtifactTimelineWidget.cpp:10384-10412`
  - コンポの作成/削除に Undo コマンドがない（6種のコンポUndoはあるが作成/削除は対象外）— `docs/analysis/DCC_THIN_AREA_SURVEY_2026-11-18.md:87-95`
  - Undo 予算は100件/256MB固定で、重いスナップショットコマンドでは長時間セッションの初期状態が無言で消える可能性がある — `UndoManager.ixx:1674-1678`（痛みは HYPOTHESIS）
- **提案:** `[`/`]` 移動/トリムを既存スナップショットパターン（Ripple経路と同型）でコマンド化する。複数削除は既存 `MacroUndoCommand` で1操作にまとめ、確認ダイアログは撤去（Undoが安全網）するか、破壊度の高い場合のみ残す設計レビューを行う。コンポ作成/削除の Undo 化は Project Service 側の既存Undo基盤（`ArtifactProjectItemUndoSupport`）に寄せる。上限は設定可能化を検討し、枯渇時に履歴パネルで分かるようにする。
- **Scope/Confidence:** S（`[`/`]`、複数削除）/ M（コンポ作成削除）、H。
- **受け入れ案:** 各操作後に1回の Ctrl+Z で元の状態へ完全復帰すること（契約テスト）。

### P13. インポート/再リンク/Interpret のAE習慣導線＋連番ループ

- **AE:** Project パネルで右クリック→Interpret Footage（fps/α/フィールド/色）、欠落素材は赤表示され再リンク候補をスコア付きで確認して適用、連番はループ回数・末尾フリーズ・開始オフセットを指定できる。
- **現状（FACT）:**
  - Interpret Footage ダイアログは Asset Browser からしか開けず、Project パネル（AE習慣の場所）に無い — `ArtifactWidgets/include/Dialog/InterpretFootageDialog.ixx:14-34`、`ArtifactAssetBrowser.cpp:4552-4609`、Projectコンテキストメニュー `ArtifactProjectManagerWidget.cpp:3000-3700`
  - Project パネルの再リンクはファイル名のみスキャンで先頭一致を無確認で採用する。スコア付き候補ピッカー（理由・連番一致数）は Asset Browser にしか無い — `ArtifactProjectManagerWidget.cpp:910-935,3674-3692`、`ArtifactAssetBrowser.cpp:162-242,4308-4549`
  - インポートは常時コピーで参照の選択肢がなく、ドラッグ＆ドロップは2つの確認ダイアログを迂回する。連番fpsはコピー後にモーダルで聞かれ、既定24（コンポfpsでない）。フォルダインポートはドラッグ再帰のみ — `ArtifactProjectService.cpp:2354-2385,2373-2383`、`ArtifactImportAssetsDialog.cpp:749-751`、`ArtifactProjectItemPresentation.cpp:231-235`
  - 連番ソースにループ/ピンポン/開始オフセットのAPIが無く末尾保持のみ。fpsプロンプトのキャンセルで取込全体が中止される — `ArtifactCore/src/Media/ImageSequenceSource.cpp:532-553`、`ArtifactProjectService.cpp:2375-2382`
- **提案:** (a) Project パネルのコンテキストメニューに Interpret Footage（既存ダイアログ流用）と、候補ピッカー経由の再リンク（既存 `findRelinkCandidates`＋`RelinkAssetCommand` 流用）を追加し、ファイル名スキャンの重複経路は退役させる。(b) インポート確認ダイアログに「コピー / 参照」選択を足し、連番fps指定をピッカー内のチェックボックスへ移す（既存チェックボックス拡張）。ドラッグ＆ドロップ時は最低限「コピーした/参照した」を結果表示する。(c) 連番の解釈にループ回数（無限含む）・末尾フリーズ・開始オフセットを既存 `ImageSequenceSource` の拡張として追加する（`HIGH_PRIORITY_NEW_DEV_CANDIDATES_2026-12-01.md` の「連番 Interpret Footage」は本項の(c)と重なるため、採用時はそちらを正とし本項は導線側のみを担う）。
- **Scope/Confidence:** S（(a)の入口追加）/ M（(b)(c)）、H。
- **リスク/依存:** 参照モードはプロジェクト交換時の欠落率を上げるため、収集（Collect）導線の提示とセットで設計。連番キャッシュの世代無効化との整合（既存 `ImageSequenceSource` generation）。
- **受け入れ案:** Project パネルから Interpret 変更が保存/再読込で保持される、再リンク候補が理由付きで提示され Undo で戻せる、3回ループ連番が末尾で破綻しない。

### P14. 描画プリセットの到達性（＋Watch Folder検討）

- **AE:** 描画キューでジョブ毎に Output Module プリセット（Lossless/ProRes等）を選ぶ。Watch Folder はプロジェクトを置くだけで無人描画する。
- **現状（FACT）:** 形式プリセット約25種とセレクタウィジェット、多選択ダイアログが存在するが、描画キュー画面から生成・配置される箇所が見つからない（import のみ）。利用者はジョブ毎に Format ダイアログで文字列的に設定するしかない — `ArtifactRenderQueuePresets.cpp:26-320`、`ArtifactRenderQueuePresetSelector.cpp:25-310`、`ArtifactRenderQueueManagerWidget.cpp:71,111-114,2304-2384`（未配置は Confidence M-H）。Watch Folder は NOT FOUND（Render Farmサービスとは別概念）。
- **提案:** 既存セレクタを描画キューの追加フローに組み込み、既存 `addRenderQueueWithPreset` で適用する（サービスAPIはクイック書き出しで使用実績あり）。宣言済みのプリセット保存/読込ボタン（`presetStore_`）を配線する。Watch Folder は新規ウォッチャーサービスが必要なため別途設計課題とし、本提案では「検討する」に留める（Dock/ドキュメントタブに相乗りさせない）。
- **Scope/Confidence:** M（プリセット到達）、H/M-H。Watch Folder は L。
- **受け入れ案:** キュー画面で「ProRes 4444 MOV」等の名前付きプリセットを選んでジョブが作れること、保存したプリセットが再起動後も選べること。

### P15. マスク/トラックマット/シェイプの入口意味論

- **AE:** 図形ツールは常にシェイプレイヤーを描く。マスクは Pen または Layer > Mask > New Mask。TrkMat は行内ドロップダウン。
- **現状（FACT）:**
  - レイヤー選択時に矩形/楕円ツールを使うとシェイプではなくマスクセッションが始まる（シェイプレイヤー生成は未選択時のみで、種類は隠れた設定依存）。「New Mask」アクションが無い — `ArtifactCompositionRenderControllerMousePress.cpp:1422-1480`、`ArtifactLayerMenu.cpp:1475-1496`
  - トラックマット作成はレイヤーの Alt ドラッグ（ツールチップヒントのみ）＋Inspector。行内 TrkMat 選択がない — `ArtifactLayerPanelWidget.cpp:7911-8127`
  - シェイプのツールバーグループは矩形＋楕円のみ。多角形/星/線等はメニュー生成（固定サイズ）で、ドラッグ描画できない。内容は Inspector 専用 — `ArtifactToolBar.cpp:968`、`ArtifactLayerMenu.cpp:1241-1308`
- **提案:** 「New Mask」アクションを既存 `addMask` で追加する（S）。矩形ツールの意味は製品判断を要する: 選択時はマスク、という現行を維持するならツールチップとカーソルで明示し、シェイプ描画への切替導線（例: 修飾キー分岐）を設計レビューで決める。トラックマットは既存の専用マット行（AGENTS が認めた例外）に種類選択のインラインコントロールを足す（列の新設は不要）。シェイプの flyout は既存メニュー項目をツールバーグループへ露出することを検討する（タイムライン露出はしない＝Transform-only維持）。
- **Scope/Confidence:** S（New Mask、TrkMatインライン）/ M（ツール意味論、flyout）、H。
- **受け入れ案:** AE習慣の「画像を選んで矩形を描く」場合の結果が画面表示で予告され、意図しないマスク生成が起きないこと。

### P16. テキストのインライン編集（モーダル脱却）

- **AE:** テキストツールをクリック/ドラッグするとその場でタイプでき、範囲選択スタイル編集（Character/Paragraph）ができる。
- **現状（FACT）:** テキストツールで作成すると文字列 "Text" が置かれるだけで編集が始まらず、編集はモーダルの複数行ダイアログ。インライン編集セッションAPIは存在するが呼び出し元が見つからない（死蔵の可能性、Confidence M）— `ArtifactCompositionRenderControllerMouseRelease.cpp:885-895`、`...TextEditing.cpp:396,567-692`。文字範囲スタイルの専用パネルは NOT FOUND。
- **摩擦:** タイトルカード制作の初動（クリックして打つ）が成立せず、ビューポート文脈を失う（既存文書 `AE_PAIN_POINT_IMPROVEMENT_MAP` 項目11も同指摘で、未解決）。
- **提案:** まず既存セッションAPIが機能するかを Phase 0 で検証する。機能するなら配線のみでインライン編集を開く。死蔵なら最小のインラインセッション（作成直後に編集開始→確定/取消を既存のモーダル変換規約に倣う）を新設する。範囲スタイル編集は別課題として切り分ける。
- **Scope/Confidence:** M（APIが生きている場合）/ L（新設の場合）、H（モーダル現状）/ M（死蔵判定）。
- **受け入れ案:** テキストツールでクリック→即入力→Enter確定が1Undoで戻せる。UI変更のため AGENTS の言語マトリクス（ja/en 必須キャプチャ）で確認。

### P17. カメラツールとツール切替の実効化

- **AE:** Camera ツール（C、長押しで Orbit/Track XY/Track Z/Dolly）をドラッグするとアクティブカメラが動く。カメラ無しではプレビューオービット。
- **現状（FACT）:** ツール列挙に Camera が無く、ツールバーのカメラボタンは購読者のいないシグナルを発行するだけ（本調査で全検索し購読ゼロを確認）。ボタンは選択状態を表示するため誤認を生む。代替のオービット手段（Altドラッグ、ビューキューブ、Fly/Walk）は分散している — `Artifact/include/Tool/ArtifactToolManager.ixx:11-43`、`ArtifactToolBar.cpp:672-691`。あわせてツール系ショートカットはツールバーの `QAction` 直書きで、`ShortcutBindings` と連動せず、Pen にはショートカット自体が無い — `ArtifactToolBar.cpp:409-531`
- **提案:** カメラ操作を既存のツールサービス/EventBus 経路に接続し（新規シグナル＆スロットは追加しない＝AGENTS遵守）、Orbit のドラッグを実装する。Track/Dolly は Phase 2 後半に分ける。ツール切替キーは P4 の枠組みで `ShortcutId` 化し、ツールバーボタンと設定を一致させる。接続できない間はボタンを無効＋理由表示にする（死にボタンを残さない＝P2原則）。
- **Scope/Confidence:** M、H。
- **受け入れ案:** カメラボタン→ドラッグでビューがオービットし、ツール表示と実ツールが一致すること。購読の有無を契約テストで固定する。

### P18. レイヤースイッチ列の検討（3D/ブラー/ガイド＋狭幅対策）

- **AE:** 行内スイッチ列（3D立方体、Motion Blur、Frame Blending、Adjustment、Guide）に加え Parent/Mode/TrkMat 列が常に表示される。
- **現状（FACT）:** 行内スイッチは Eye/Lock/Solo/Audio(無操作)/Shy/ピックウィップ のみ。3D は Inspector プロパティ、Motion Blur は全体トグルのみでレイヤー単位にできない、Guide フラグは行に無い — `ArtifactLayerPanelWidget.cpp:5442-5448`、`ArtifactTimelineGlobalSwitches.cpp:153-158`、`ArtifactAbstractLayerPropertyGroups.cpp:267-352`。また Parent/Blend 列は幅約694px未満で消え、無効な親の選択は無言で拒否される — `ArtifactLayerPanelWidget.cpp:1391-1403,5300-5306`
- **提案:** スイッチ列の追加は AGENTS の左ペイン方針（Transformのみ＋認められた例外）に触れるため、まず (a) 狭幅対策（Parent/Blend の省略表示とメニュー代替の確実化、無効親選択時の理由表示）を行う。(b) 3D/MotionBlur/Guide の行内スイッチは、Text Animator 例外と同型の「明示承認＋パス識別」手続きで設計レビューしてから決める。(c) Motion Blur のレイヤー単位化は描画側の既存ゲート（全体→レイヤーAND）で足りるか先に確認する。
- **Scope/Confidence:** S（(a)）/ M（(b)(c)はレビュー次第）、M。
- **受け入れ案:** 狭幅でも親付けとブレンド設定に届くこと。スイッチ追加時は承認記録を本提案の追記として残す。

### P19. 数値・時刻入力の統一言語＋ライブスクラブ

- **AE:** 数値欄はドラッグでスクラブ（画面がライブ更新）、`1920/2` のような計算、`+10` のような相対入力、タイムコード直接入力が通る。
- **現状（FACT）:** 算術 Quick Calc は完了済み（`docs/planned/MILESTONES_BACKLOG.md:2275`）。一方タイムラインの数値ドラッグは行の表示だけを変え、レイヤーは離した時まで変わらない（ライブプレビューなし、Text Animator パスだけ例外的にライブ）— `ArtifactLayerPanelWidget.cpp:7853-7884,8068-8080`。トリム/長さの数値読み出し（フレーム＋タイムコード併記）やスリップ位置のフィードバックも文書・コードで見つからない（NOT FOUND）。`Slip/Roll/Slide/Ripple` ツール種別自体は存在する — `ArtifactToolManager.ixx:24-28`
- **提案:** (a) 数値欄の入力文法を統一する（絶対値、算術、相対 `+`/`-`/`*`、時刻 `1.5s` / `+10f` / `00:00:12:00` を同一欄で受理し、内部はフレーム保持）。(b) スクラビングのライブ反映を既存の外部オーバーライド/確定経路（Text Animator の先例）に倣って全 Transform パスへ広げる（ホットパス確保なし、確定時1Undo）。(c) トリム操作中に開始/期間/終了をフレーム＋タイムコードで読み出す。
- **Scope/Confidence:** M、H（(b)の非ライブ挙動）（入力文法の現況は要再確認のため M）。
- **受け入れ案:** 位置Xをドラッグすると画像が追随し、離すと1Undoで戻る。`+24` 入力が現在値+24になる。

### P20. ワークスペースのモード別レイアウト＋プロジェクト設定（色）画面

- **AE:** ワークスペース切替はパネルの表示/非表示だけでなく配置そのものを変える。`File > Project Settings` でワーキングスペースとビット深度を一画面で決める。
- **現状（FACT）:** ワークスペースモードは表示/非表示のみでモード別ジオメトリを持たず、判定はドック表示名文字列依存（改名/翻訳で壊れる）、切替キーは固定キー — `ArtifactMainWindow.cpp:240-478,2970-3029,4680-4703`。一方カスタムレイアウトプリセットの保存/復元と起動時永続化は既存 — `ArtifactViewMenu.cpp:2060-2078,3212-3338`、`AppMain.cpp:7511-7586`。色設定は設定画面カテゴリに無く、コンポ毎/素材毎/描画ラベルに分散 — `ApplicationSettingDialog.cpp:2818-2827`、`ArtifactColorSciencePanel.cpp:1046-1058`、`ArtifactRenderOutputSettingDialog.cpp:2671`
- **提案:** (a) モード切替時に既存のドック状態保存/復元APIでモード別レイアウトを保持し、判定を表示名から安定IDへ寄せる。切替キーは P4 でID化。(b) プロジェクト設定ダイアログ（色）をモーダルとして新設し、既存の色管理マネージャのコンポ設定を「プロジェクト既定」として露出する（ドキュメントタブにしない＝AGENTSの責務分離）。エンジン側の色項目（自己記述色・OCIO単一ソース・HDRピッカー）は既存計画 `AE_PAIN_POINT_IMPROVEMENT_MAP` 項目17–19 が正であり、本項は画面の統合のみを担う。
- **Scope/Confidence:** M、H（(a)の表示のみ事実）/ M（(b)の既存計画との境界）。
- **受け入れ案:** モードを往復しても各モードの配置が保たれる。プロジェクト色設定が新規コンポの既定として効く。

### P21. 設定検索の完全性（検索できない設定ページの解消）

- **AE:** 環境設定はカテゴリ横断検索で項目に届く（AE自体の検索は弱いが、Artifact は既に検索基盤を持つため「基盤があるのに届かない」状態をなくすことがAE超えになる）。
- **現状（FACT、2026-12-13再確認）:** 設定ダイアログのページ検索は各ページの `searchableItems()` を集める方式だが、Plugin ページと AI ページは空を返すため検索結果に現れない — `ApplicationSettingDialog.cpp:2977`（収穫側）、`:3267`（Plugin=`return {}`）、`:3311`（AI=`return {}`）。他の10ページは実装済み。
- **摩擦:** 「プラグインのパスを変更したい」「AI接続設定を変えたい」を設定内検索で探しても何も出ず、ページを全て開いて探すしかない。
- **提案:** Plugin/AI 両ページの `searchableItems()` に自ページの設定キーを列挙する（既存の他ページ実装の型に倣う）。検索結果からのページ遷移は既存機構のまま。
- **Scope/Confidence:** S、H。
- **受け入れ案:** 設定内検索でプラグイン/AI の代表項目（パス・接続設定等）がヒットし、該当ページが開く。
- **残件（第4周で確定）:** プロジェクト上書きリセット時の再読込一覧（`ApplicationSettingDialog.cpp:3024-3032`）から Plugin ページが漏れており、AI ページはメンバー自体が無い。検索実装と合わせて「全ページの再読込一覧の統一」を同一マイルストーンに含める（詳細は §17.1）。

### P22. プロジェクトビューの列ソート到達性【撤回（第5周で誤りと確定）】

> **撤回注記（2026-12-13 第5周）:** 本節の前提（ヘッダークリック経路が無い）は誤りであった。カスタムヘッダー領域のクリックでソート列/順序が切り替わり（`ArtifactProjectManagerWidget.cpp:3911-3925`）、ソート方向の矢印も描画され（`:1496-1511`）、`QSettings` へ永続化される（`:3921-3924`、復元 `:6333-6339`）。P22 は提案として取り下げる。以下の本文は経緯の記録として残す。

- **AE:** Project パネルの列ヘッダー（名前/種類/長さ等）をクリックするとソートが切り替わり、状態が見える。
- **現状（FACT、2026-12-13再確認）:** ソートのプログラム側基盤はある（`ArtifactProjectView::setSortingEnabled`/`sortByColumn`、`ArtifactProjectManagerWidget.ixx:1153-1161`。保存済み列・順序で有効化 `:6331-6339`）が、ウィジェット内にヘッダー表示やクリックで列を変える経路が見つからない（`horizontalHeader`/`setHeaderVisible` の使用なし）。利用者は現在の並び順を知ることも変えることも画面からできない。
- **摩擦:** 素材が増えたプロジェクトで名前順に並べ直したい場合、保存済みの既定順しか使えず、並び替えの術が無い。
- **提案:** 列ヘッダーを表示してクリックでソート列/順序を切り替えるか、ヘッダーが出せないビュー形態ならソート選択メニューをパネルツールバーに置く。選択状態は既存の保存キー（列・順序）へそのまま保存する。
- **Scope/Confidence:** S、H（ヘッダー経路の不在）。ヘッダーが描画上の都合で出せない場合はメニュー案を採るため、実装前にビュー種別を確認する。
- **受け入れ案:** 名前列クリックで昇順/降順が切り替わり、再起動後も保持される。既存 `ArtifactProjectViewContractTest` にソート契約を追加する。

---

## 8. フェーズ計画と依存関係

| Phase | 内容 | 前提/依存 |
|---|---|---|
| 0. 計測・監査（コード変更なし） | §9 のタスクベンチマーク実施、P2 の死にコントロール棚卸し、P4 のキー競合棚卸し、P16 のセッションAPI生死確認、P17 の購読確認（済）、各 HYPOTHESIS の実機確認 | 人間による GUI 操作（AGENTS の Windows 操作禁止に従い AI は行わない）。ビルド/テスト実行はユーザーの明示許可後 |
| 1. 小規模是正 | P1（入口統一）、P2（開始TC配線・自動保存Enable）、P5 のトグル集約、P7（Opacity）、P10（RAM再生）、P12（`[`/`]`・複数削除）、P13(a)（Project導線）、P15 の New Mask、P18(a)（狭幅） | 新規配線なし・新規固定キーなし。P7 は既存契約テストの更新のみ |
| 2. 中規模統一 | P3（パレット正式化）、P4（面単位移行）、P5/P6（グラフ・選択）、P8（コンポマーカー）、P9（Transport集約）、P11（範囲統一）、P12（コンポ作成削除Undo）、P13(b)(c)、P14（プリセット到達）、P16（API配線時）、P17（カメラ）、P19、P20 | P4 が P3/P10/P11 のキー決定の前提。P9 は P11 とセットで実施。子リポジトリ編集許可 |
| 3. 大規模/レビュー要 | P14 Watch Folder、P16 インライン編集新設（API死蔵時）、P18(b) スイッチ列例外、P7 の拡張（Time Remapping行は P13(c) と並行検討）、速度グラフの編集可能キー | 個別の設計レビューと AGENTS 例外承認が前提 |

優先順位の考え方: Phase 1 は「静かに壊れる/効かない」類（P2, P10, P12）と AE 最頻動線（P1, P7）を先に片付ける。Phase 2 は体系（P4, P9, P11）を揃えると残りの個別改善が乗りやすくなる順序にした。

---

## 9. 計測計画（「AEを超えた」ことの検証方法）

本提案の完了判定は機能の有無ではなく、タスク達成の比較で行う。実施は Phase 0（ベースライン計測）として、**人間オペレーターが AE と Artifact の両方で同一タスクを実行し、ステップ数・所要時間・エラーを記録**する。AI は Windows GUI を操作しない（AGENTS）ため、計測の実施者は人間であることを明記する。

ベンチマークタスク案（各タスク: 完了/失敗、ステップ数、時間、Undo回数）:

| # | タスク | 対応提案 |
|---|---|---|
| T1 | 1920×1080 30fps で2秒の新規コンポを作り開始TCを5秒に設定 | P1, P2 |
| T2 | 静止画を入れ Posションをキーフレーム2点＋イージングし、グラフで速度を確認 | P5, P6, P7 |
| T3 | 不透明度を0→1にフェード（タイムライン上で完結） | P7 |
| T4 | フルフレームマスクを作りフェザーを付ける | P15 |
| T5 | Time Remapping で後半スロー、数値でストレッチ | P13(c)/§8 Phase3, P19 |
| T6 | マーカーを置いてコメントを付け、ドラッグで移動 | P8 |
| T7 | ワークエリアをRAMプレビューで確認しループ再生 | P10, P11, P9 |
| T8 | 欠落素材を候補から再リンクし、誤操作をUndoで戻す | P13, P12 |
| T9 | 名前付きプリセットで書き出しジョブを作る | P14 |
| T10 | 作成した操作ミス（`[`移動・複数削除）を1Undoで戻す | P12 |

合格基準の置き方（案）: Phase 1 完了時点で T1/T3/T7/T10 が AE と同等以上のステップ数、Phase 2 完了時点で全タスクで「失敗なし」。数値はベースライン計測後に確定する（本書では未計測のため数値を主張しない）。

加えて各提案の受け入れは、既存の契約テスト体系に寄せる: `ShortcutBindingsContractTest`（P4/P10）、`PlaybackRangeServiceContractTest`（P9/P11）、`UndoManagerContractTest`（P12）、`ArtifactTimelinePropertyGroupContractTest`（P7）、`ArtifactProjectViewContractTest`・`ArtifactProjectRoundTripTest`（P1/P13）、新規の Marker/AutoSave 契約テスト（P8/P2）。ウィジェットUIを変更する提案は AGENTS の言語マトリクス（`ja`/`en` 必須、追加ロケールは画面単位）でキャプチャ確認する。

---

## 10. 既存文書との重複除外と陳腐化ノート

### 10.1 本提案が「扱わない」もの（既存計画が正）

| 既存計画 | 内容 | 本提案での扱い |
|---|---|---|
| `AE_PAIN_POINT_IMPROVEMENT_MAP_2026-08-13.md`（最終更新2026-09-25）21項目 | 描画待ち排除、シミュレーション統合、トラックマット位置独立、ピックウィップ型安全化、プリコン覗き編集、速度グラフ別UX、効果コントロール集約、再リンク一括、プロジェクト肥大抑制、プロキシ自動化、テキスト3件、3D回転/IBL/シャドウ、色3件、ワークスペース2件 | 表面の到達性（P13/P14/P15/P20）が接する部分のみ参照し、エンジン/モデル側の計画はそちらを正とする |
| `AFTER_EFFECTS_MISSING_FEATURES_CURRENT_2026-05-28.md`（最終更新2026-09-07） | Precompose完成度、Text Animator統合、TrackMatte正確性、Proxy、グラフ残件（ロービング等） | P5/P6 はグラフ表面のみ。Precompose/Proxy は対象外 |
| `HIGH_PRIORITY_NEW_DEV_CANDIDATES_2026-12-01.md` | OFX隔離、`$F<n>`追従、連番Interpret（fps/ストレッチ/Loop/Ping-pong）、ASIO、Displacement GPU、重複監査ツール、2.5D付録 | 連番Interpretのコア仕様はそちらが正。本提案 P13(c) は導線と参照のみ |
| `docs/planned/MILESTONES_BACKLOG.md` 完了/基盤項目 | Ripple Phase1、比例キー編集、キーコピー/貼付基盤、キーナッジ、Quick Calc ✅、レイヤー検索基盤、ワークエリアUndo配線 ほか | 完了済みとして再提案しない（P19 はQuick Calcの拡張のみ） |
| `DCC_THIN_AREA_SURVEY_2026-11-18.md` | マルチシーン、素材逆参照、コンポ作成/削除Undo無し | コンポUndoは P12 に含め、他は対象外 |

### 10.2 陳腐化している既存主張（再提案前にコード確認が必要な例）

- `AFTER_EFFECTS_MISSING_FEATURES` 本文はグラフ/ブレンド/式を「不足」とするが、本書の訂正節および現行コードでは実装済み。付録の外部AIメモ（未再検証と明記）はマーカー未実装・調整レイヤースタブ等の古い主張を含む。
- `ae_maturity_additional_analysis*.md`（2026-06-03、ソースのみ監査）は当時のバグ棚卸しであり、現行コードの状態を表さない。本提案はその数値付き項目を根拠にしていない。
- `docs/analysis/MOTION_GRAPHICS_ARTIST_PAIN_POINTS_2026-04-19.md` は 0 バイトで内容が無い（本調査で確認）。カバレッジとして数えない。
- `ARTIST_PAIN_POINTS_CORE_2026-04-19.md` の9つの痛み（親コン長変更で子が切れる、キー移動で後続が付いてこない、効果並べ替え不可 等）はコード再検証なしの古い文書であり、本提案では各論として採用していない。採用する場合は個別に現行コードで確認する。
- `docs/WIDGET_MAP.md`（最終更新2026-12-05）は概ね現行だが、コンポ作成Undoのような実行時未検証項目を含む。

### 10.3 本調査で見つけた文書の不整合（参考・修正は別課題）

- `AGENTS.md:106` はバックログを `docs/MILESTONES_BACKLOG.md` とするが、実ファイルは `docs/planned/MILESTONES_BACKLOG.md`（本調査で存在確認）。リンク切れのままである。
- `Insight.md` は未コミット変更を含み、冒頭の最終更新日（2026-12-12）と本文の 2026-12-13 記録がずれる。参照時は注意。

---

## 11. 非目標（Non-goals）

- AE の画面レイアウトの複製（スイッチ列・表示密度などは本リポジトリの責務分離を優先する）。
- エフェクト/プラグイン互換の拡張（OFX隔離等は既存計画の担当）。
- 動画デコード系の新規対応（AGENTS の優先順位に従い後回し）。
- ソフトウェアレンダラーへの新規機能追加（GPU経路優先）。
- 新しいイベント配線・QtCSS・固定キーの導入を伴う案。

---

## 付録A. 再利用すべき既存資産（実装時の流用先）

| 資産 | 流用先提案 |
|---|---|
| 完全なコンポ作成ダイアログ（`showCreate` 経路） | P1 |
| `ArtifactAutoSaveManager`（原子書き込み・保持・回復） | P2 |
| `ActionManager`＋メニュー収穫（`refreshActionList`） | P3 |
| `ShortcutBindings`（ID・永続化・設定画面）＋契約テスト | P4, P10 |
| ドープシートの補間/イージングメニュー実装 | P5 |
| Ripple 系のスナップショット＋Undoパターン、`MacroUndoCommand` | P12 |
| スコア付き再リンク候補＋`RelinkAssetCommand`、`InterpretFootageDialog`＋`FootageInterpretService` | P13 |
| 形式プリセットカタログ＋セレクタ＋`addRenderQueueWithPreset` | P14 |
| `addMask`、既存マット行ダイアログ | P15 |
| インライン編集セッションAPI（要生死確認） | P16 |
| ビューキューブ/オービット既存経路、ツールサービス/EventBus | P17 |
| 数値の外部オーバーライド（Text Animator先例） | P19 |
| カスタムレイアウトプリセット保存/復元、色管理マネージャ | P20 |
| 履歴タイムライン、診断エクスポート、フィルムストリップ | 維持（AE超え資産） |

## 付録B. 未検証（HYPOTHESIS）一覧 — Phase 0 で確認するもの

1. 描画プリセットセレクタがキュー画面に未配置であること（Confidence M-H、静的検索ベース）。
2. テキスト用インライン編集セッションAPIの生死（呼び出し元 NOT FOUND、Confidence M）。
3. 式コパイロットの入口が AE ユーザーに見つけにくいこと（構造からの推測、Confidence M）。
4. Undo 予算100件が長時間セッションで痛みになること（Confidence M）。
5. ビューポートの二重入力経路（Win32/レガシーと Qt ネイティブ）で同ジェスチャが分岐する可能性（Confidence M、要ランタイム確認）。
6. 自動保存間隔の変更が再起動なしで効くか（タイマーは起動時に間隔を読む、Confidence M）。
7. Help > Documentation のリンク先適否、チュートリアル類の不在範囲（Confidence M）。
8. Insight 2026-12-05 記録の書き出し系（ビットレート無効・8bit頭打ち・モーションパス二重系統）の現行コードでの再検証。

## 付録C. 調査で中心的に参照したファイル

- 仕様/規約: `AGENTS.md`、`docs/WIDGET_MAP.md`、`docs/DOC_LIFECYCLE.md`、`docs/planned/MILESTONES_BACKLOG.md`
- 既存分析: `docs/analysis/AE_PAIN_POINT_IMPROVEMENT_MAP_2026-08-13.md`、`AFTER_EFFECTS_MISSING_FEATURES_CURRENT_2026-05-28.md`、`ARTIST_PAIN_POINTS_CORE_2026-04-19.md`、`DCC_THIN_AREA_SURVEY_2026-11-18.md`、`NEW_FEATURE_PROPOSALS_2026-11-29.md`、`docs/analysis/HIGH_PRIORITY_NEW_DEV_CANDIDATES_2026-12-01.md`、`docs/analysis/ae_maturity_additional_analysis*.md`（後2者は2026-12-13の文書整理でルートから移設）
- コード（領域別）: `Artifact/src/Widgets/`（Timeline/Project/ToolBar/Property/Dialog/Menu 配下）、`Artifact/src/Service/ArtifactPlaybackService*`、`ArtifactCore/src/UI/ShortcutBindings.cpp`、`Artifact/include/Undo/UndoManager.ixx`、`ArtifactCore/include/Media/ImageSequenceSource.ixx`、`Artifact/src/Render/ArtifactRenderQueuePresets.cpp` ほか（各提案の根拠に都度記載）

---

## 12. 実装ブループリント（提案を深掘り）

各提案について「最初の最小スライス（1コミットで検証可能にする単位）」「主変更点」「再利用する既存部品」「やらないこと」を固定する。いずれも静的調査からの設計であり、実装前に §14 の確認手順で前提を検証する。

### P1 ブループリント
- 最小スライス: Fileメニューの2段ダイアログ（`ArtifactFileMenu.cpp:552-605`）と Welcome ハンドラ（`ArtifactMainWindow.cpp:1840-1845`）を、Compositionメニューと同一の `showCreate()` 経路へ差し替える。プリセット即生成は `ArtifactCompositionMenu.cpp:422-432` のサブメニューに限定。
- 再利用: `ArtifactCreateCompositionDialog` 一式、`hdPreset()` 等プリセット供給。
- やらないこと: ダイアログの新設・第4の入口の追加。
- 検証: 3入口から開くダイアログが同一であること＋プリセット名が初期選択されること（契約テストは「入口→ダイアログ表示」を担うサービス側に寄せる。Widget表示自体の自動テストは既存UiTestハーネスの担当）。

### P2 ブループリント
- 最小スライス1: `ArtifactCreateCompositionDialog.cpp:460-462` の開始TC欄を `getInitParams`（`:710-728`）で読む。`ArtifactCompositionInitParams` に開始フレーム相当が無ければ追加する（保存JSONへの追記のみで後方互換を保つ設計レビュー必須）。
- 最小スライス2: `ArtifactAppSettings` に `autoSaveEnabled` を追加し、`ApplicationSettingDialog.cpp:559-565` の保存/読込と `AppMain.cpp:7471-7485` のタイマーゲートに接続。間隔の再読込タイミング（起動時固定か、設定変更で再スケジュールか）を仕様として固定する。
- 監査の型: 「表示されるが効かない」棚卸しを `docs/analysis/` の表として作り、各行に「配線済み/警告表示/存続理由」を付ける。書き出し系（ビットレート・ビット深度・モーションパス二重系統）は Insight 2026-12-05 記録の再検証後に警告文言を決める。警告は設定画面では無効化＋理由ツールチップ、描画前検証では理由付きブロック表示の2形式に統一する。

### P3 ブループリント
- 最小スライス: `ArtifactCommandPaletteWidget.cpp:416-433` のダミー（Echo/No-Op）を除去し、`ARTIFACT_FEATURE_COMMAND_PALETTE` の既定値と説明文（`Artifact/CMakeLists.txt:2820`）を実態に合わせて是正。起動キーを `ShortcutBindings` 新規ID（例: `CommandPaletteToggle`、コンテキスト `Global`）へ移し、`ArtifactMainWindow.cpp:4705-4728` の固定キーとプロファイラ側（`ArtifactCompositionEditor.cpp:16544`）の競合を解消。
- 横断検索の段階: 第1段=コマンド（現行収穫方式 `refreshActionList`）、第2段=効果カタログ（`ArtifactInspectorEffectPicker` の検索基盤を流用）、第3段=プリセット（`ArtifactPresetManager`）とプロジェクト項目（Project検索基盤）。段ごとに検索対象の供給元を1サービスに限定し、実行は既存コマンドに委譲する（新規実行経路を作らない）。
- やらないこと: パレットからの直接変異（必ず既存Undoコマンド経由）。

### P4 ブループリント（面単位の移行表）
- 土台（先行）: `ShortcutBindings` にコンテキスト列を持たせる登録APIを追加し、`resetToDefaults()` が既定コンテキストを持つ。設定画面の範囲決め打ち（`ApplicationSettingDialog.cpp:1823-1884`）を登録データ参照に置換し、競合判定をコンテキスト単位で実装する。これが無い面は移行対象にしない。
- 移行順と各面の完了条件（AGENTS必須確認をそのまま適用）:
  1. CurveEditor（固定キー全面 `ArtifactCurveEditorWidget.cpp:2409-2539`）— B/N/F/A 等の意味をID化し、既定キーは現行を維持して移す。
  2. Timeline（`ArtifactTimelineWidget.cpp:10423-10819` の固定群＋禁止パターン `:10431-10434`）— `matches(id) || key==` の除去が完了条件。
  3. Playback短縮キーの並行KeyMap（`ArtifactPlaybackShortcuts.cpp:267-353`）— サービスAPI経由に寄せた上でID化（P9と同時実施が望ましい）。
  4. AnimationMenu の固定 `QKeySequence`（`:2002-2051`）＋change listener購読追加（`addChangeListener` 既存利用者の型に倣う）。
  5. ToolBar の `QAction` 直書き（`ArtifactToolBar.cpp:413-524`、P17と同時）。
  6. MainWindow の固定群（ワークスペース1–4キー等、`ArtifactMainWindow.cpp:4655-4704`、P20と同時）。
- 伝播: `QShortcut` 生成箇所はハンドルを保持し `updateShortcuts()` で張り替える（Timeline既存 `updateShortcuts` の7件のみ更新する現行実装を拡張し、無名ラムダ生成 (`:6257-6274`) を廃する）。

### P5/P6 ブループリント
- トグル集約: `Shift+F3` の2割当て（グラフ表示 `ShortcutBindings.cpp:1136`／検索ジャンプ固定 `ArtifactTimelineWidget.cpp:6168-6179`）のうち検索ジャンプを新IDへ逃がし、グラフ表示は既存ID `AnimationShowGraphEditor` を正とする。Tab固定QShortcut (`:6232-6244`) はワークスペース既定のフォーカス移動に返し、グラフ切替からは外す。
- ダブルクリック往復: `ArtifactTimelineTrackPainterView` に `mouseDoubleClickEvent` を追加し、既存 `toggleGraphEditorMode(true)`（`ArtifactTimelineWidget.cpp:5252-5272`）＋対象トラック選択を呼ぶ。CurveEditor dbl-click の追加キーは既存 Ctrl+クリック挿入 (`:2042-2052`) と同経路へ。
- 右クリックメニュー: ドープシート側メニュー生成 (`ArtifactTimelineTrackPainterView.cpp:10251-10496`) の項目定義を共有し、CurveEditor 側は選択キー集合に対して同じ項目を出す。メニューの実行は既存の補間/イージング適用APIへ委譲。
- Shift範囲選択: `ArtifactTimelineTrackPainterView.cpp:8369-8375` の Shift 分岐を「最後に選択したキーとの間を選択」へ変更し、内部的には既存の範囲選択ユーティリティがあれば流用、無ければキー配列上の区間選択を薄く実装する（モデルは既存keyframe配列）。
- ハンドル規則: `ArtifactCurveEditorWidget.cpp:2250-2278` の常時 `brokenTangents=true` を「修飾なし=鏡像維持、修飾あり=折る」へ変更。派生速度グラフ (`:98-103` の構造編集拒否) は本提案の対象外（§8 Phase 3）。

### P7 ブループリント
- 変更点: `ArtifactAbstractLayerPropertyGroups.cpp:344-352` の `layer.opacity` のグループ所属を Transform へ移す1点が核。連動確認: InspectorのLayerグループ表示順、`ArtifactTimelineKeyframeModel::shouldHideTimelinePropertyGroup`（`ArtifactTimelineKeyframeModel.ixx:52-58`）の判定がパスでなくグループ名で行われるため、グループ移動で自動的に露出する見込み（実装時に要確認）。
- テスト更新: `ArtifactTimelinePropertyGroupContractTest` に「OpacityがTransformとして露出する」契約を追加。

### P8 ブループリント
- コンポマーカー: `ArtifactInOutPoints.ixx:40-82` のモデル（duration/tags/weblink保持済み）に対し、タイムライン表示構造体（`ArtifactTimelineTrackPainterView.ixx:84-89` で脱落している項目）を拡張して表示に載せ、ドラッグ移動とダブルクリック編集ダイアログを追加する。変異は `ArtifactPlaybackService::recordInOutPointsMutation`（`:3487-3573`）経由でUndo記録。
- レイヤーマーカー: `Artifact/include/Layer/` に Marker モデルが無いため新規追加。保存形式はレイヤーJSONへの追記で後方互換を保つ。キーは `*` を P4 のID追加と同時に登録。

### P9/P11 ブループリント
- 集約手順: (1) `ArtifactPlaybackShortcuts.cpp:385-475` の ActiveContext→Service→Controller フォールバック連鎖を Service直通へ置換し、フォールバック側の手書きUndo複製 (`:588-703`) を削除。(2) Timeline Home/End の直接呼び出し (`ArtifactTimelineWidget.cpp:10555-10566`) をサービス開始/終了APIへ。(3) CompositionEditor の独自stop (`:16973-16982`) はサービスstopの語義に寄せるか、寄せられない理由を設計レビューで明示。
- 範囲の意味: WorkArea（`ArtifactPlaybackService.cpp:3189-3209` 経路）と InOutPoints（`:3063-3071` のclamp）のどちらが再生範囲の正かを表示ラベルで統一し、`I`/`O` はIn-Out、`B`/`N` はWorkAreaへID化（P4）。Selection範囲は実装するまで選択肢を無効化＋理由表示（P2原則）。

### P10 ブループリント
- 変更点: `ArtifactPlaybackControlWidget.cpp:1637-1646` のハンドラに再生開始を1行追加するのが最小スライス。専用ID `RamPreview` を追加し既定キーを決める（numpad0候補。Blender予約と無関係なキーであることをP4の調査で確認）。RAM生成は既存サービスAPI（`ArtifactPlaybackService.ixx:214-266`）のまま。

### P12 ブループリント
- `[`/`]` コマンド化: `applyTimelineLayerRangeEdit`（`ArtifactTimelineWidget.cpp:724-792`）の変異前スナップショットを、同ファイルのRipple経路（`:10603,10643,10683` でコマンドを積む型）に倣って `TimelineLayerRangeCommand` 形式で積む。キーフレーム平行移動 (`shiftAnimatableLayerKeyframes`) を含めて1操作にする。
- 複数削除マクロ化: `ArtifactTimelineWidget.cpp:10384-10412` の確認ダイアログ＋個別削除ループを、削除対象のスナップショット群を `MacroUndoCommand`（`UndoManager.ixx:1615`）1件に束ねる形へ。確認ダイアログの存廃は設計判断（Undoが安全網のため原則撤去し、件数表示の非モーダル通知に置換）。
- コンポ作成/削除Undo: `ArtifactProjectService::createComposition`（`ArtifactProjectService.ixx:111-112`、現状Undoなし）へ `ArtifactProjectItemUndoSupport` の型でコマンドを追加する。子リポジトリ編集許可が前提。

### P13 ブループリント
- 入口追加（S）: Projectコンテキストメニュー（`ArtifactProjectManagerWidget.cpp:3000-3700`）へ Interpret（既存 `InterpretFootageDialog`＋`FootageInterpretService` を Asset Browser と同一手順で起動）と「候補から再リンク」（`findRelinkCandidates`＋`RelinkCandidatePickerDialog`＋`RelinkAssetCommand`、Asset Browser実装 `ArtifactAssetBrowser.cpp:4308-4349` の流用）を追加。ファイル名スキャン再リンク（`:910-935`）は候補ピッカーへの導線に置換して退役。
- インポート（M）: `ArtifactImportAssetsDialog` の確認ツリーに参照/コピー選択を追加し、`ArtifactProjectService.cpp:2354-2385` のコピー条件にフラグを渡す。連番fpsプロンプト（`:2373-2383` のサービス内モーダル）をピッカー側チェックボックス（`ArtifactImportAssetsDialog.cpp:548-551` 既設を拡張）へ移し、既定はコンポfps。
- 連番解釈（M）: `ImageSequenceSource`（`ArtifactCore/include/Media/ImageSequenceSource.ixx:19-65`）に loopCount/freeze/startOffset を追加し、`frameIndexAtTime`（`ImageSequenceSource.cpp:532-553`）のclampを置換。コア仕様は `docs/analysis/HIGH_PRIORITY_NEW_DEV_CANDIDATES_2026-12-01.md` の連番Interpret項目を正とし、本ブループリントは接続点のみを指す。

### P14 ブループリント
- 変更点: `ArtifactRenderQueueManagerWidget` の追加フローへ既存 `ArtifactRenderQueuePresetSelector`（`ArtifactRenderQueuePresetSelector.cpp:25-310`）を組み込み、適用は既存 `addRenderQueueWithPreset`（クイック書き出しで使用実績、`ArtifactFileMenu.cpp:796,870`）へ。宣言済みボタン (`ArtifactRenderQueueManagerWidget.cpp:111-114`) を `presetStore_`（`render_queue_presets.cbor`）へ配線。
- 前提確認: セレクタ未配置の判定は静的検索ベース（Confidence M-H）のため、実装前に実行時確認（§14）を行う。

### P15/P17/P18 ブループリント
- P15: New Mask は `ArtifactLayerMenu.cpp:1475-1496` のMaskメニューへ既存 `addMask` 呼び出しを追加。矩形ツールの意味論は製品判断（現行維持ならカーソル/ツールチップで「マスクを描きます」と明示し、未選択時のシェイプ生成 (`MousePress.cpp:1437-1480`) との対比を表示）。TrkMatインラインは既存マット行ダイアログ (`ArtifactLayerPanelWidget.cpp:5051-5127`) の選択項目を同一行上に露出する。
- P17: カメラツールは `ToolType` へ Camera を追加し、既存ツールサービス/EventBus がツールをどう配布しているか（`ArtifactToolManager` の購読型）の型に倣ってオービットを接続する。新規W_SIGNALの追加はしない。接続までの間、ツールバーボタンは無効＋理由表示（P2原則）。ツールキーID化はP4と同時。
- P18: 狭幅対策は `ArtifactLayerPanelWidget.cpp:1391-1403` の `showLayerMetadata` 判定を「列を畳む代わりにメニュー代替を保証する」形へ変え、無効な親の選択拒否 (`ArtifactProjectService.cpp:3891-3901`) には理由（循環）をステータス表示する。スイッチ列の追加はしない（§7 P18のレビュー前提を維持）。

### P16 ブループリント
- 第0段（確認）: `startTextEditSession`（`ArtifactCompositionRenderControllerTextEditing.cpp:396`、宣言 `ArtifactCompositionRenderController.ixx:786`）の実装有無と、呼び出し元が本当に無いかを全検索で確定する。
- 第1段（APIが生きている場合）: テキストツール離し (`MouseRelease.cpp:885-895`) から同セッションを開始し、モーダル (`TextEditing.cpp:678-692`) を置換する。確定/取消は既存変換規約に倣い、1操作=1Undo。
- 第2段（死蔵の場合）: 最小インラインセッションを新設するに留め、範囲スタイル編集は別提案に分離する。

### P19/P20 ブループリント
- P19: 入力文法の正規化は既存Quick Calc（完了済み）のパーサ層を拡張し、時刻トークン（`s`/`f`/タイムコード）をフレーム換算する1変換を追加。ライブスクラブは Text Animator パスの外部オーバーライド (`ArtifactLayerPanelWidget.cpp:7864-7882`) と同型の「ドラッグ中オーバーライド→離して確定1Undo」を Transform 全パスに広げる。トリム読み出しは既存IN/OUT表示部品への数値併記のみ。
- P20: モード別レイアウトは既存のドック状態保存/復元API（`AppMain.cpp:7553,7574` で起動時永続化に使用中）をモード切替時にも使い、表示名文字列一致 (`ArtifactMainWindow.cpp:240-299`) を安定ID一致へ置換する段階を分ける。プロジェクト色設定はモーダル新設とし、内部は既存 `ArtifactColorScienceManager` のコンポ設定供給を「プロジェクト既定」として参照する（保存先の正は設計レビューで1つに固定する）。

## 13. ベンチマーク手順書（Phase 0 計測の実施台本）

計測者（人間）が AE と Artifact の両方で同一台本を実行し、完了/失敗・ステップ数・所要時間・Undo回数を記録する。Artifact 側は現行（提案未実装）のベースラインとして記録し、Phase 1/2 の完了判定に再利用する。記録様式: タスクごとに「開始時刻／完了時刻／ステップ数（クリック＋キー押下の総和）／失敗理由／Undo回数」。

| # | 台本（共通の到達状態） | AEでの標準手順（要約） | Artifactで詰まりやすい点（本提案の対応） |
|---|---|---|---|
| T1 | 1920×1080・30fps・2秒・開始TC 00:00:05:00 のコンポを作成 | Ctrl+N→設定入力→OK | 入口3通り（P1）、開始TC無効（P2） |
| T2 | 静止画を入れ、Positionタグを2キー（0sと1s）＋イージング | 値を打ってストップウォッチ、グラフで調整 | グラフ往復（P5）、Shift範囲選択（P6） |
| T3 | Opacity 0→100% を1秒でフェード | `T`でOpacity表示→キー | Opacityが左ペインに無い（P7） |
| T4 | 画像に全面マスクを作成しフェザー50px | PenまたはNew Mask→フェザー | New Mask入口なし（P15）、矩形ツールの意味（P15） |
| T5 | 60フレーム連番を3回ループ＋後半スロー | Interpretでループ、Time Remapでスロー | ループ指定なし（P13）、Stretch数値なし（P19） |
| T6 | 10秒地点にマーカーを置きコメントを付け2秒へ移動 | `*`/M、マーカー編集 | 編集/ドラッグ不可（P8） |
| T7 | ワークエリア（0–3秒）をRAMプレビューしループ再生 | numpad0、ループON | Previewボタンが再生しない（P10）、キーが無い（P10） |
| T8 | 欠落素材を候補から正しいコピーに再リンクし、誤って別操作→戻す | 右クリック再リンク→候補確認 | Project側はファイル名先頭一致（P13） |
| T9 | ProRes 4444（α付き）プリセットで書き出しジョブを作成 | キューでプリセット選択 | プリセットカタログに届かない（P14） |
| T10 | レイヤー開始を `[` で現在位置へ移動し、12レイヤーを削除してから全て戻す | `[`、Delete、Ctrl+Z×1 | `[` がUndoなし、削除が12連Undo（P12） |

判定の置き方: Phase 1完了時点で T1/T3/T7/T10 が「完了かつAEと同等以下のステップ数」、Phase 2完了時点で全タスク「失敗なし」。数値目標はベースライン計測後に確定する（本書では未計測の数値を主張しない）。

## 14. Phase 0 確認手順（HYPOTHESISの解消方法）

各項目は「確認方法 → 期待結果 → 結果の扱い」の順で固定する。ビルド許可と人間オペレーターが前提のものはその旨を明記する。

| # | 未検証項目 | 確認方法 | 結果の扱い |
|---|---|---|---|
| V1 | 描画プリセットセレクタの未配置（P14） | **確定済み（2026-12-13再検索）**: `ArtifactRenderQueuePresetDialog`（`ArtifactRenderQueuePresetSelector.cpp:269`）の生成・呼出箇所は同ファイル内のみで、描画キュー画面からの呼出元は無い。`ArtifactRenderQueueManagerWidget.cpp:71` は import のみ | P14 はPhase 2で確定。到達性の問題として再定義済み |
| V2 | テキスト用インライン編集セッションAPIの生死（P16） | **確定済み（2026-12-13再検索）**: `startTextEditSession` は定義（`...TextEditing.cpp:396`）と宣言（`...RenderController.ixx:786`）のみで呼出元は0件 | 死蔵と判定。P16は「既存セッション配線」ではなく最小インライン編集の新設（L）として扱う |
| V3 | 式コパイロット入口の発見しやすさ（タイムライン側の入口有無） | **確定済み（2026-12-13再検索）**: タイムライン左ペイン実装（`ArtifactLayerPanelWidget.cpp`）に expression 関連の入口は無く、ヒットは `QRegularExpression` のみ（`:41,3747`）。入口は Animation メニューと Inspector 行コパイロットに限る。発見しやすさ自体は T2 副次計測で確認 | ストップウォッチ代替入口（既存コパイロット起動への接続）を P6 の範囲として Phase 2 へ追加する（§16参照） |
| V4 | Undo予算100件の痛み（P12） | **静的確定（2026-12-13）**: 既定は100件/256MB（`UndoManager.ixx:1674-1676`）。`setBudget` API は存在するが呼出元は0件（別クラスの `setBudgetBytes` は無関係）ため、実質固定。枯渇の体感は要ランタイム確認 | 枯渇の有無によらず、設定画面から `setBudget` へ配線する最小スライスをP12へ追加する（APIは完成済みで工数は小さい）。§16参照 |
| V5 | ビューポート二重入力経路の分岐（§7 P17関連の旧G15） | **静的確定（2026-12-13）**: 入力経路の分割自体はコードコメントで明示されている（`ArtifactCompositionEditor.cpp:6466`「can never diverge again」）。ただし同一ジェスチャの実挙動差は GUI 操作を伴うため未確認のまま | ランタイム確認（T系列の副次観察）で差分が出た場合のみ監査を別マイルストーン化。静的分割の存在だけでは提案化しない |
| V6 | 自動保存間隔変更の即時反映（P2） | **確定済み（2026-12-13再検索）**: 間隔はタイマー生成時に1回だけ読まれ（`AppMain.cpp:7472-7475`）、`recoveryTimer` への再設定経路は無い | 変更には再起動が必要な現行仕様をP2（Enable配線と同時に再スケジュールも接続）に含める |
| V7 | 書き出し系の死に設定（P2監査対象） | **静的確定（2026-12-13）**: ビットレート配線は存在する（`ArtifactRenderQueueEncoder.cpp:820-832,940,1337`、レート制御モードが Bitrate の場合）。16/32bit は `MainRTVFormat = TEX_FORMAT_RGBA8_UNORM_SRGB`（`RenderConfig.ixx:38`）がオフライン描画形式の既定に使われ8bit頭打ちの静的証拠がある。モーションパスは `LineDebugKind::MotionPath`（`ArtifactCompositionRenderController.ixx:281`）と `isShowMotionPathOverlay`（`ArtifactCompositionEditor.cpp:4561`）の二重系統が併存。実出力での効きは要ランタイム確認 | P2監査表の初期行として、ビット深度の警告とモーションパス表示の一本化を確定項目とする。ビットレートは「既定モードとUI表示の関係」をランタイム確認項目として残す |
| V8 | カメラツールの購読有無（P17） | 本調査で全検索し購読ゼロを確認済み（FACT）。実装前に EventBus 側の型を1経路だけ再確認 | 型が確認できれば配線先を確定 |

---

## 15. 静的ステップ見積りと「調査済み・提案化しない」事項（第2周の深掘り）

### 15.1 静的ステップ見積り（未計測）

§13 の台本について、コード上の操作経路（メニュー階層・ダイアログ数）から「現行」と「提案実施後」のステップ数を静的に見積もる。**実測ではない**（計測は §13 の人間オペレーター実施が前提）。見積もりの数え方: クリック1回=1、ダイアログ表示=1、入力フィールド確定=1、キーボードコマンド=1。AE列は AE の標準手順からの見積りであり、本見積り自体を「AEを超えた」根拠にはしない（Phase 0計測で置き換える）。

| # | AE（見積り） | Artifact現行（見積り） | Artifact提案後（見積り） | 差の源泉 |
|---|---|---|---|---|
| T1 | 4（Ctrl+N→入力→OK） | 最大9＋不完全（File経路では期間/開始TCが設定不能） | 6（統一ダイアログ＋Match継承で入力減） | P1/P2 |
| T2 | 8 | 11（グラフ切替が複数系統で迷う分を含む） | 8 | P5 |
| T3 | 4（`T`→キー×2） | 9（Inspectorへ移動＋行フォーカスを含む） | 4 | P7 |
| T4 | 5 | 8（New Maskが無いため代替手順を含む） | 5 | P15 |
| T5 | 6 | 計測不能（ループ指定手段なし） | 6 | P13 |
| T6 | 5 | 計測不能（マーカー編集手段なし） | 5 | P8 |
| T7 | 2（Range選択＋numpad0） | 5（パネルを開く＋チェック＋ボタン→再生せずPlay追加） | 2 | P10 |
| T8 | 4 | 9（Asset Browserへ移動して候補確認） | 4 | P13 |
| T9 | 4 | 10（Formatダイアログで項目を総当たり） | 4 | P14 |
| T10 | 3（`[`→Delete→Ctrl+Z×1） | 15（Delete×12確認＋Ctrl+Z×12、`[`は戻せない） | 3 | P12 |

見積りの要点は「提案後はAEと同等かそれ以下が目安」であり、実際に超えるかは §13 の計測で判定する。とくに T5/T6/T10 は現行では「手順が存在しない/戻せない」ため時間を測る前に完了可否が分かれる。

### 15.2 調査済み・提案化しない事項（再提案防止）

第2周の追加調査で「改善余地に見えて、実際は到達可能」と確認した事項。再提案しないための記録である。

- **レイヤーラベル色**: モデル（`ArtifactAbstractLayer.ixx:749-750`）に加え、タイムライン側の設定経路（`ArtifactLayerPanelWidget.cpp:805`）と設定画面のラベル色ウィジェット（`ApplicationSettingDialog.cpp:1362`）が存在する。到達可能と判定し提案化しない。
- **納品準備（Delivery Readiness）ドック**: ウィジェット実体（`ArtifactDeliveryReadinessWidget.cpp:238`）があり、起動時ファクトリ経由でドック生成される（`AppMain.cpp:6801`）。メニュー直行の有無は未確認だが、ドック自体は存在するため「無い」扱いでは提案しない。
- **プロジェクトのソート基盤自体**: API・保存・カスタムヘッダーのクリック切替・方向矢印まで実装済みであり、P22 は第5周で撤回した（§18参照）。
- **設定検索の基盤**: 収穫機構と10ページの実装は存在する（P21は2ページの未実装分のみを扱う）。

---

## 16. 第3周の検証確定事項（V3/V4/V5/V7の反映）

§14 の未検証項目のうち静的に確定できたものの反映である。ランタイム確認が残るものはその旨を明記する（GUI操作は AGENTS の既定禁止に従い本調査では実施していない）。

### V3確定: 式の入口はタイムラインに無い（P6へ追加）

- FACT: `ArtifactLayerPanelWidget.cpp` の expression ヒットは `QRegularExpression` のみ（`:41,3747`）。式編集の実入口は Animation メニュー（固定キー、P4でID化対象）と Inspector 行のコパイロット（`ArtifactPropertyWidgetShared.cpp:1159-1234`）。
- 反映: P6（キー選択のAE互換化）に「タイムライン行から既存コパイロットを開く代替入口（ストップウォッチ相当の行内 affordance）」を追加する。実装は既存 `launchExpressionCopilot` 系の起動経路への接続に限定し、新規の式編集面は作らない。行の露出範囲は Transform-only ルールの範囲内（Transform 行のストップウォッチ）に留める。

### V4確定: Undo予算はAPI完成・呼出ゼロ（P12へ追加）

- FACT: 既定100件/256MB（`UndoManager.ixx:1674-1676`）、`setBudget`（`UndoManager.cpp:7320`、`UndoManager.ixx:1758`）の呼出元は0件（2026-12-13全検索。`GPUTextureCacheManager::setBudgetBytes` は別物）。
- 反映: P12 の最小スライスに「設定画面に Undo 履歴の上限項目を追加し `setBudget` へ配線する」を追加する。枯渇時の警告は履歴パネル側の表示とし、新規の予算計算は作らない。

### V5部分確定: 入力経路の分割は事実、挙動差は未確認

- FACT: `ArtifactCompositionEditor.cpp:6466` に経路分割の意図を示すコメントがある（Win32/レガシーと Qt ネイティブの併存をコード自身が認めている）。
- 未確認: 同一ジェスチャで結果が食い違うかはランタイム確認が必要。静的分割だけでは不具合と断定しないため、P17 のスコープには含めず、§13 計測時の副次観察項目として残す。

### V7確定: 死に設定の内訳が確定（P2監査表の初期行）

- **ビット深度**: `MainRTVFormat` が `TEX_FORMAT_RGBA8_UNORM_SRGB`（`RenderConfig.ixx:38`）であり、`ArtifactIRenderer.cpp:1370,3961-3962` でオフライン描画形式の既定に使われる。16/32bit連番の実効上限（8bit化）の静的根拠が確定した。P2 では該当選択時に「8bitに変換されます」と理由付き警告を出す項目として確定する。
- **モーションパス表示の二重系統**: `LineDebugKind::MotionPath`（`ArtifactCompositionRenderController.ixx:281`）と `isShowMotionPathOverlay()`（`ArtifactCompositionEditor.cpp:4561`）が併存し、表示条件が二重化している。P2監査表へ「表示トグルを一本化（どちらかに寄せる）」を確定項目として追加する。
- **ビットレート**: 配線は存在する（`ArtifactRenderQueueEncoder.cpp:820-832` の Bitrate モード、` :940` の Media Foundation への受け渡し、`:1337` の `-b:v`）。Insight 2026-12-05 の「死に設定」主張は既定のレート制御モードと UI 表示の関係の問題である可能性が高く、実出力での確認を §13 計測の副次項目として残す（静的には「配線なし」とは言えないため、P2 の警告対象から一旦外す）。

---

## 17. 第4周の追加検証（未探索領域の確定）

第4周では、P21の残件、描画キューの操作性、既存コンポ設定の parity、プレビュー品質の到達性をコード検証した。要点は「新規提案の追加は1件（P21残件の確定）のみで、他は到達可能と確認できた」ことである（誤った提案の増殖を防ぐため、確認結果を明記する）。

### 17.1 P21残件の確定: 設定リセット一覧からの漏れ

- FACT: プロジェクト上書きリセット（`ApplicationSettingDialog.cpp:3017-3033`）はページ毎に `loadSettings()` を呼ぶが、列挙は9ページ分で Plugin ページ（メンバー `pluginPage_` は `:2714` に存在し生成される `:2894`）が漏れている。AI ページはメンバ自体が存在せず（生成のみ）、リセット後の再読込経路が無い。
- 影響: プロジェクト上書きをリセットしても、Plugin 画面の表示値は古いまま（内部値と表示の不一致）になり得る。AI ページも同様の扱いで統一されていない。
- 反映: P21 のスコープへ「(b) リセット時再読込の一覧へ全ページを揃える（Plugin のメンバー保持と AI ページのメンバ化を含む）」を追加する。P21 の他部分（検索不能2ページへの `searchableItems()` 実装、`:3267,3311`）は前周の確定どおり。

### 17.2 描画キューの操作性は到達可能（P14の範囲を確定）

- FACT: ジョブ並べ替え（`reordered` コールバック `ArtifactRenderQueueManagerWidget.cpp:1210`、説明文にも明記 `:1001,1203`）、複製ボタン（`:117,1298,597`）、一時停止/取消ボタン（`:123-124,588-589`）が実装済みである。
- 結論: P14 の残課題はプリセットカタログの到達性のみであり、キュー操作そのものは提案化しない。スコープの過大化を防ぐための記録である。

### 17.3 既存コンポ設定の parity は確保済み（提案なし）

- FACT: 既存コンポ設定ダイアログ（`ArtifactCompositionMenuSettings.cpp`）には幅/高さ（`:500-505`）、fps（`:628-635`、適用 `:1096`）、開始/終了フレーム（`:802-806` で妥当性検証、適用 `:1097`）が揃っている。
- 結論: 作成時（P1）と既存設定の項目 parity に不足は無い。期間（開始/終了フレーム）は両方に存在するため、P1 の統一作業で項目の追加は不要である。

### 17.4 プレビュー品質の切替は到達可能（提案なし）

- FACT: 品質プリセット（Draft=Quarter / Preview=Half / Final=Full）は、View メニューのチェック付きアクション（`ArtifactViewMenu.cpp:1969-1996`）、ビューポート側の解像度コンボ（`ArtifactCompositionEditor.cpp:15332-15336`、同期 `:16339-16344`）、設定からの起動時適用（`AppMain.cpp:6065`）の複数経路で到達可能である。基盤は `PreviewQualityPreset`（サービス側保持 `ArtifactProjectService.cpp:1664-1674`、コントローラ適用 `ArtifactCompositionRenderController.cpp:1895-1917`）。


- 結論: AE の Viewer 解像度切替に相当する機能は存在するため、新規提案は追加しない。P10（RAMプレビューの1キー化）とは独立した既存機能として維持する。

---

## 18. 第5周の検証確定事項（P22撤回と残件の確定）

### 18.1 P22の撤回（前提の誤りを確定）

- 第2周で「ヘッダークリック経路が見つからない」とした P22 は誤りであった。第5周の再確認で、カスタムヘッダー（`ArtifactProjectView` は `QWidget` 継承の自前実装、`ArtifactProjectManagerWidget.ixx:47`）において、ヘッダー領域のクリックでソート列と順序が切り替わり（`ArtifactProjectManagerWidget.cpp:3911-3925`）、現在のソート列には方向矢印が描画され（`:1496-1511`）、選択は `QSettings`（`ProjectView/SortColumn`、`ProjectView/SortAscending`）へ保存され復元される（`:3921-3924`、`:6333-6339`）ことが確定した。
- 対応: §6 の表と P22 節へ撤回注記を付け、§15.2 の記述も訂正した。初期調査（サブエージェント側）の「ヘッダーが見つからない」という観察は、カスタム描画ヘッダーを見落としたための誤りであり、提案の根拠確認の重要性を示す事例として記録する。

### 18.2 P21残件の確定（loadSettingsは両ページに存在）

- FACT: Plugin ページと AI ページの双方に `loadSettings()` が存在する（`ApplicationSettingDialog.cpp:3262`、`:3301`）。したがって §17.1 のリセット漏れは「再読込先が無い」のではなく「呼出リストから漏れている／AI ページはメンバー未保持」である。
- 反映: P21 の最小スライスは (a) 両ページの `searchableItems()` 実装（現在は空返し `:3267,3311`。AI ページは `settingWidgets()` も空 `:3299`）、(b) `resetProjectOverrides` の再読込一覧へ両ページを追加（AI ページはメンバ保持を追加）、の2点に確定した。いずれも既存メソッドへの接続のみで新規基盤は不要である。

### 18.3 P4の残量測定（固定キーの母数）

- FACT（2026-12-13計測）: `Artifact/src` 内の `event->key() ==` 判定は378箇所ある。うち文字入力・数値入力・IME等の正当な例外を除いた「操作コマンドへの固定キー」が移行対象となるが、内訳の機械分類はしていない（P4の面別移行時に面ごとに確定する）。
- 反映: P4 の見積り根拠として母数378箇所を記録する。完了条件は面単位（§12 P4ブループリントのとおり）であり、総数のゼロ化を一括の完了条件にはしない。

### 18.4 P18の残件確定（レイヤー単位モーションブラーは基盤に無い）

- FACT（2026-12-13再確認）: 基底レイヤー（`ArtifactAbstractLayer.ixx`）に `motionBlur` プロパティは存在しない。既存のモーションブラー制御は全体トグルとカメラ/2.5D側のフラグに限られる（第1周の調査どおり）。
- 反映: P18(b) の前提が維持される。レイヤー単位化する場合は基底へのフラグ追加（保存形式への追記）と描画ゲートのAND化が前提条件となることを§12 P18ブループリントへ追記する前提として記録する（本節の追記がその記録である）。

### 18.5 描画キューの削除ボタン存在を確認（§17.2の補強）

- FACT: ジョブ削除ボタン（`removeButton`、`ArtifactRenderQueueManagerWidget.cpp:120`、生成 `:1292-1296`、活性制御 `:596`）が実装済みである。§17.2 の「キュー操作は到達可能」判定を補強するもので、P14 の範囲（プリセット到達性のみ）は変わらない。

---

## 19. 第6周の検証確定事項（残存仮説の静的確定）

### 19.1 P9の迂回経路の母数を確定

- FACT: `ArtifactActiveContextService` の transport 迂回は `QMetaObject::invokeMethod` による文字列ディスパッチ9箇所（`Artifact/src/Application/ActiveContextService.cpp:55-103`）であり、`ArtifactPlaybackShortcuts.cpp` 側の `controller_->play/pause/stop` 直接呼び出しフォールバックは8箇所ある（2026-12-13計測）。
- 反映: P9 の作業量は「迂回17箇所の集約」と数えられる。完了条件（§7 P9）は不変だが、実装時のチェックリストとしてこの母数を用いる。

### 19.2 P12のマクロ化は即流用可能

- FACT: `MacroUndoCommand` の使用箇所は `Artifact/src` 内に112箇所ある（2026-12-13計測）。複数削除のマクロ化（P12）に新規コマンドは不要であり、既存の束ねパターンの流用で足りる。

### 19.3 P13の入口追加は1箇所の複製で足りる

- FACT: `InterpretFootageDialog` の生成箇所は `ArtifactAssetBrowser.cpp:4580` の1箇所のみである（2026-12-13全検索。ダイアログ本体は `ArtifactWidgets/src/Dialog/InterpretFootageDialog.cpp`）。
- 反映: P13(a) の入口追加は Asset Browser 側の起動手順の複製であり、ダイアログ側の変更は不要であることを確定する。

### 19.4 P15/P8の現状を再確認（範囲不変）

- P15: Layer メニューに New Mask 相当のアクションは無く、`addMask` の使用はマスク変換処理内部の3箇所（`ArtifactLayerMenu.cpp:242,565,4094`）のみであることを再確認した。P15 の範囲は不変である。
- P8: タイムライン表示構造体 `CompositionMarkerVisual` は frame/comment/color/chapter のみを持ち（`ArtifactTimelineTrackPainterView.ixx:84-89`）、モデル側の duration/tags/weblink を落としていることを再確認した。P8 ブループリントの前提は正確である。

### 19.5 検証不能なまま残る項目（明示）

- V5 の挙動差（同一ジェスチャの結果比較）と V7 のビットレート実効性は、静的検証の範囲を超える（ランタイム確認が必要）。本提案では引き続き「未確認」として扱い、§13 の計測手順に含めることのみを記録する。

---

## 20. 第7周の検証確定事項（P6/P10/P17/P19/P20の静的確定）

### 20.1 P6: CurveEditor の固定キーは12箇所

- FACT: `ArtifactCurveEditorWidget.cpp` 内の `Qt::Key_` 出現は12箇所である（2026-12-13計測）。P4 の面別移行（CurveEditor が第1段目）における母数はこの12箇所であり、全固定キーの移行対象はこの範囲に限られることを確定する。

### 20.2 P10: サービス側に「プレビューして再生」の一発APIは無い

- FACT: `ArtifactPlaybackService` の RAM 系 API は範囲設定（`setRamPreviewRange`、`ArtifactPlaybackService.ixx:222`）、予熱（`:230`）、ビルド要求（`:231`）等の粒度のメソッドに分かれており、範囲設定と再生開始を一括で行うメソッドは存在しない（同ヘッダの RAM 系メソッド一覧で確認）。
- 反映: P10 の最小スライスは「Preview Work Area ハンドラで範囲設定の後に play を呼ぶ」UI 側の接続であり、サービスへの新規API追加は不要であることを確定する。

### 20.3 P17: カメラツール専用のショートカットIDは無い

- FACT: `ShortcutBindings` に Camera を含む ID は `ViewToggleCameraFrustum`（既定 Ctrl+Shift+O、`ShortcutBindings.cpp:1158`）のみであり、カメラツール切替の ID は存在しない（2026-12-13検索）。
- 反映: P17 の ID 追加（例: `ToolCamera`、コンテキストは Viewport）は P4 の登録手順に沿う形で確定する。既存の `ViewToggleCameraFrustum` とは別物であることに注意する。

### 20.4 P19: Quick Calc の実体を確認（前提は正確）

- FACT: 相対計算パーサは `ArtifactPropertyEditorNumeric.cpp:117` の `relativePattern` として実装されている（`docs/planned/MILESTONES_BACKLOG.md:2275-2279` の M-UI-26 完了記録と一致）。`ArtifactWidgets` 側に同名実装は無い（検索0件）。
- 反映: P19 の拡張（タイムコード入力・ライブスクラブ）はこの既存パーサへの時刻トークン追加と、ドラッグ中のオーバーライド接続が中心であり、新規パーサの構築は不要であることを確定する。

### 20.5 P20: ワークスペース切替は表示/非表示のみであることを再確認

- FACT: `applyWorkspaceVisibility`（`ArtifactMainWindow.cpp:446-478`）はドックごとの表示状態の適用のみを行い（`:475` の `setDockVisible`）、モード別のジオメトリ保存/復元はこの経路には無い。
- 反映: P20(a) の前提（表示のみ→モード別レイアウト保存を追加）は正確であることを再確認した。判定が表示名文字列依存である点も同関数で確認済みである。

---

## 21. 第8周の検証確定事項（P2/P3/P11/P14/P16の静的確定）

### 21.1 P3: 登録アクションの母数を確定

- FACT: `registerAction(` の出現は `Artifact/src` 内に31箇所である（2026-12-13計測）。パレットの収穫（メニューアクション走査）とは別に、ActionManager への明示登録はこの規模であり、横断検索（第2段以降）の供給元はメニュー収穫が主になることを確定する。

### 21.2 P11: Selection 範囲の未実装を再確認

- FACT: 再生範囲「Selection」はサービス側で将来拡張として明記されている（`ArtifactPlaybackService.cpp:641-642` のコメント）。P11 の「実装するか無効化するかの判断が先行する」という前提は正確である。

### 21.3 P14: プリセット保存の基盤は配線済み

- FACT: 描画キュー側のプリセット保存ストアは実装済みである（`FastSettingsStore` による `render_queue_presets.cbor` への保存 `ArtifactRenderQueueManagerWidget.cpp:185,204`）。P14 の残課題はセレクタ/ダイアログの到達性のみであり、保存基盤の新設は不要であることを確定する。

### 21.4 P16: モーダル編集の現行経路を再確認

- FACT: テキスト編集は `QInputDialog::getMultiLineText` によるモーダルである（`ArtifactCompositionRenderControllerTextEditing.cpp:678`、include は `:14`）。P16 の前提（モーダル脱却が必要）は正確である。

### 21.5 P2: 自動保存フラグの所在を確定（二重管理の実態）

- FACT: `autoSaveEnabled` はプロジェクト初期化パラメータ側に存在する（`ArtifactProjectInitParams.cpp:82,228-235`、JSON 永続化 `:303,334`）。一方で (a) アプリ設定（`ArtifactAppSettings`）には無く設定画面のチェックボックスは保存されない（`ApplicationSettingDialog.cpp:559` のコメントが明記）、(b) 起動時の自動保存マネージャは無条件に開始される（`AppMain.cpp:6816-6819`、`initialize`/`start` に有効フラグの判定は無い）。
- 反映: P2 の配線先は「アプリ設定にフラグを追加し、タイマー開始と回復ポイント生成をそのフラグでゲートする」ことであり、プロジェクト側パラメータの流用可否（プロジェクト毎の上書きとして扱うか）は設計レビューで1つに固定することを追記する。二重管理の解消が前提である。

---

## 22. 第9周の検証確定事項（P1/P2/P4/P13/P17の静的確定）

### 22.1 P1: Welcome 経路はダイアログ無しで即生成されることを再確認

- FACT: Welcome の「New Composition」ボタンは `ArtifactWelcomeWidget::createNewComposition`（`ArtifactWelcomeWidget.cpp:206`）を呼び、メインウィンドウ側で `hdPreset()` のコンポを即時生成する（`ArtifactMainWindow.cpp:1845`）。P1 の前提は正確である。

### 22.2 P2: 自動保存の UI は存在するが保存先が無いことを確定

- FACT: 設定画面には Enable チェックボックス（`ApplicationSettingDialog.cpp:180-183`）と間隔スピン（`:187-192`、1〜60分）が存在する。一方で読込は間隔のみ（`:502-503`）、保存は間隔のみ（`:564-565`）であり、Enable の保存先が無い（`:559` のコメントが明記）。§21.5 の二重管理の実態と合わせて、P2 の最小スライスは「AppSettings へのフラグ追加＋チェックボックスの保存/読込＋タイマーゲート」であることを確定する。

### 22.3 P4: Timeline の固定 `QShortcut` は12箇所

- FACT: `ArtifactTimelineWidget.cpp` 内の `new QShortcut` は12箇所である（2026-12-13計測）。P4 ブループリントの Timeline 面（第2段目）の移行母数として記録する。CurveEditor の12箇所（§20.1）と合わせ、主要2面の固定ショートカット母数は24箇所である。

### 22.4 P13: 連番 fps プロンプトの既定は両経路とも24

- FACT: 連番 fps を尋ねるモーダルの既定値は同期経路（`ArtifactProjectService.cpp:2379`）と非同期経路（`:2527`）の双方で `24.0` である。P13(b) の「ピッカー側へ移し既定はコンポ fps」は両経路の改修を要することを確定する。

### 22.5 P17: カメラボタンの見た目と実挙動の不一致を再確認

- FACT: カメラアクションのクリックは `cameraToolRequested()` の発行のみであり（`ArtifactToolBar.cpp:690-691`）、購読者は0件である（第1周の全検索で確認済み）。ツール選択時の共通処理（`:677` の `setCurrentTool`）とは別に、カメラボタンについては発行のみで実ツールが切り替わらない。P17 の前提は正確である。


---

## 23. 第10周の検証確定事項（P5/P8/P13/P19/P20の静的確定）

### 23.1 P5: CurveEditor にコンテキストメニューは無い

- FACT: `ArtifactCurveEditorWidget.cpp` 内に `contextMenuEvent` / `QMenu` は0件である（2026-12-13検索）。右クリックメニュー新設（P5）の前提は正確である。

### 23.2 P8: マーカー追加は空コメント固定であることを再確認

- FACT: タイムラインからのマーカー追加は引数なしの呼出であり（`ArtifactTimelineWidget.cpp:10323` の `addMarkerAtCurrentFrame()`）、コメントは空で登録される。P8（ダイアログ編集の新設）の前提は正確である。

### 23.3 P13: ファイル名スキャン再リンクの実装を確定

- FACT: Project 側の再リンクは `findByFileName`（`ArtifactProjectManagerWidget.cpp:910-920`、大文字小文字を区別しないファイル名の先頭一致を再帰走査で返す）と `relinkMissingFootage`（`:922-935`、確認なしで `filePath` を直接書き換える）で構成される。スコア付き候補提示は Asset Browser 側のみであることを再確認した。P13(a) の置換対象はこの2関数である。

### 23.4 P19: 数値スクラブのプレビュー保存構造を確定

- FACT: タイムライン左ペインの数値ドラッグはプレビュー値を保持構造体に保存し（`ArtifactLayerPanelWidget.cpp:3420,7859`）、確定は解放時およびコミット経路で行われる（`:8054,9695`）。ライブ反映が Text Animator パスに限られる構造であることを再確認した。P19 のオーバーライド転用先はこの保持構造である。

### 23.5 P20: ワークスペース切替キーは固定キーであることを再確認

- FACT: ワークスペースモード切替は `Qt::Key_1` 等の固定キー分岐で行われる（`ArtifactMainWindow.cpp:4683,4686`）。P20(a) のキーID化の前提は正確である。

---

## 24. 第11周の検証確定事項（P1/P2/P4/P6/P8/P9の静的確定）

### 24.1 P1: File メニューの新規コンポは2段ダイアログであることを確定

- FACT: File メニューの新規コンポジションアクションは固定ショートカット Ctrl+Shift+N を持ち（`ArtifactFileMenu.cpp:281`）、処理は `handleNewComposition`（定義 `:552`）で、`QInputDialog::getItem`（`:385`）のプリセット選択と `QInputDialog::getText`（`:393`）の名前入力という2段の簡易ダイアログである。入口統一（P1）の対象範囲として確定する。

### 24.2 P2: 回復ポイントは最新1件のみを固定パスへ書き戻すことを確定

- FACT: クラッシュ回復は最新回復ポイントを `AppDataLocation/RecoveredProject.artifact.json` へ書き出し（`AppMain.cpp:5150-5158`）、そのパスを `loadFromFile` する（`:5160`）。版一覧の提示は無く、回復後の保存パスが一時ファイルになる点は §7 P2/G7 の指摘どおりである。

### 24.3 P4: Animation メニューの固定ショートカット母数を確定

- FACT: `ArtifactAnimationMenu.cpp` 内の `QKeySequence` 出現は5箇所である（2026-12-13計測）。P4 ブループリントの AnimationMenu 面（第4段目）の移行母数として記録する。Timeline 12箇所・CurveEditor 12箇所と合わせ、主要3面で29箇所である。

### 24.4 P6: Shift+クリックが単一追加であることを確定

- FACT: キーフレームクリック処理では Ctrl がトグル（`ArtifactTimelineTrackPainterView.cpp:8357-8368`）、Shift が単一追加（挿入のみ、`:8369-8375`）、修飾なしが置換選択（`:8376-8381`）であり、範囲選択の分岐は存在しない。P6 の前提は正確である。

### 24.5 P8: マーカー追加の呼出形を確定

- FACT: タイムラインからのマーカー追加は引数なしの呼出であり（`ArtifactTimelineWidget.cpp:10323` の `svc->addMarkerAtCurrentFrame()`）、コメントは空文字で登録される。P8 のダイアログ新設の前提は正確である。

### 24.6 P9: タイムライン見出しのTransportは5ボタンでサービス直通であることを確定

- FACT: タイムライン見出しのトランスポートは開始/前フレーム/再生・一時停止/次フレーム/終了の5ボタンであり（`ArtifactTimelineWidget.cpp:7062-7091`）、いずれも `ArtifactPlaybackService` を直接呼ぶ。停止・ループ・速度・RAM の操作はこの見出しには無く、再生パネル側にしか存在しない。P9 の「画面間の機能差」の実態として確定する。

---

## 25. 第12周の検証確定事項（P1/P2/P4/P5/P9の静的確定・続き）

### 25.1 P1: File メニューの新規コンポは固定ショートカットの2段ダイアログであることを確定

- FACT: File メニューの新規コンポジションアクションは固定ショートカット Ctrl+Shift+N を持ち（`ArtifactFileMenu.cpp:281`）、処理本体 `handleNewComposition`（定義 `:552`）は `QInputDialog::getItem`（`:385`）によるプリセット選択と `QInputDialog::getText`（`:393`）による名前入力の2段構成である。P1 の統一対象（File 経路）の実態として確定する。

### 25.2 P2: 回復は最新1件を固定パスへ書き戻すことを確定

- FACT: クラッシュ回復は最新回復ポイントを `AppDataLocation/RecoveredProject.artifact.json` へ書き出し（`AppMain.cpp:5150-5158`）、そのパスで `loadFromFile` する（`:5160`）。版一覧の提示は無く、回復後に通常保存すると一時パスへ保存される点は §7 の指摘どおりである。

### 25.3 P4: Animation メニューの固定ショートカット母数を確定

- FACT: `ArtifactAnimationMenu.cpp` 内の `QKeySequence` 出現は5箇所である（2026-12-13計測）。P4 ブループリントの AnimationMenu 面の移行母数として記録する（Timeline 12箇所・CurveEditor 12箇所は §22.3/§20.1 参照）。

### 25.4 P5: CurveEditor のダブルクリックはフォーカス/フィットのみであることを確定

- FACT: `mouseDoubleClickEvent` はキー上では `focusTrack` のみ、背景では全トラック表示＋フィットのみを行う（`ArtifactCurveEditorWidget.cpp:2390-2407`）。キー追加の分岐は無い。P5 の前提は正確である。

### 25.5 P9（続き）: TimelineWidget 側の固定キー_transport の実態

- FACT: §24.6 で確定した見出し5ボタンに加え、TimelineWidget 本体のキー処理には固定キーが残存する（P4 の移行対象）。見出しボタン自体はサービス直通のため、P9 の集約作業は「見出しへの機能追加」ではなく「本体キー処理と再生パネルの経路統一」が中心であることを確定する。

---

## 26. 第13周の検証確定事項（P8/P11/P14/P20の静的確定）

### 26.1 P8: マーカーモデルは duration 以外の表示項目を持つことを確定

- FACT: マーカーモデル（`ArtifactInOutPoints.ixx`）は comment（`:44`）、color（`:46`）、webLink（`:47`）、tags（`:48`）を持つ。一方、タイムライン表示構造体 `CompositionMarkerVisual` は frame/comment/color/chapter のみを持つ（`ArtifactTimelineTrackPainterView.ixx:84-89`）。tags と webLink が表示側で脱落していることは §19.4 の記述どおり正確であり、P8 の表示拡張はモデル側の変更を要しないことを確定する。

### 26.2 P11: Selection 範囲の選択肢は UI に存在することを確定

- FACT: 再生パネルの範囲コンボには「選択範囲」項目が `PlaybackRangeMode::Selection` として登録されている（`ArtifactPlaybackControlWidget.cpp:1193`）。サービス側の未実装コメント（`:641-642`）と合わせて、P11 の「UI はあるが実挙動が伴わない」状態を再確認した。

### 26.3 P14: クイック書き出しの入口は存在することを確定

- FACT: File メニューに「現在のフレームを書き出す」アクションがあり（`ArtifactFileMenu.cpp:297`）、処理本体 `handleExportCurrentFrame`（`:745`）が存在する。§17.2 で確認したキュー操作群と合わせ、書き出しの基本導線は揃っており、P14 の残課題はプリセットカタログの到達性のみであることを再確認する。

### 26.4 P20: ドック状態の保存/復元APIの呼出箇所を確定

- FACT: ドック状態の保存/復元に相当する処理は `ArtifactMainWindow.cpp` 内の複数箇所（`:590,600,604,2394,2452,2502`）で呼ばれている。P20(a) の「既存APIの流用で足りる」という前提は正確であり、新規の保存基盤は不要であることを確定する。

---

## 27. 第14周の検証確定事項（P2の回復版一覧APIの死蔵を確定）

### 27.1 P2: 版一覧APIは完成しているが呼出元が無い

- FACT: 回復ポイントの列挙API `listRecoveryPoints()` が存在する（`Artifact/include/Project/ArtifactAutoSaveManager.ixx:202`）。保持上限は既定20件（`:67` の `maxRecoveryPoints_`）で、剪定処理（`:92-97`）と上限設定API（`:130-136`）も存在する。一方で `listRecoveryPoints` の呼出元は `Artifact/src` 内に0件である（2026-12-13全検索）。
- 反映: P2 の回復UX改善（版一覧の提示）は、新規基盤の構築ではなく既存APIの接続で足りることを確定する。保持上限の設定も既存API（`setMaxRecoveryPoints`）への接続で実現できる。

### 27.2 本周の検証範囲の確認（新規提案は無し）

- 本周検証した P2/P8/P11/P20 の残件は、いずれも既存提案の前提確認であり、新規提案の追加は行わない。P22 のような誤った前提の混入を防ぐため、検証で「到達可能・実装済み」と確定した事項は §15.2/§17.2〜17.4 の記録を維持する。

---

## 28. 第15周の検証確定事項（P3/P11/P20の静的確定）

### 28.1 P3: パレットの実行経路は ActionManager であることを確定

- FACT: パレットの選択項目は `ActionManager::executeAction(actionId, ...)` で実行される（`ArtifactCommandPaletteWidget.cpp:377`）。P3 の横断検索拡張は、供給元を増やしても実行経路はこの1点に集約できることを確定する。

### 28.2 P11: Selection 選択肢は UI からサービスへ配線済みであることを確定

- FACT: 再生範囲コンボには「コンポジション全体」「ワークエリア」「選択範囲」が登録され（`ArtifactPlaybackControlWidget.cpp:1191-1193`）、選択時は `setPlaybackRangeMode(mode)` が呼ばれる（`:1657`）。UI 配線は完了しており、残るのはサービス側の Selection 実装のみである（§21.2）。

### 28.3 P20: ワークスペース規則はドック名文字列の静的テーブルであることを確定

- FACT: `workspaceVisibilityRuleFor`（`ArtifactMainWindow.cpp:240-299`）はモードごとの表示/非表示タイトル一覧を静的配列として持ち、ドックの表示名文字列での一致で適用する（フォールバックは先頭規則）。P20(a) の安定ID化の対象範囲はこのテーブルと `applyWorkspaceVisibility`（`:446-478`）の2点であることを確定する。

---

## 29. 第16周の検証確定事項（P1/P12/P15/P17の静的確定）

### 29.1 P1: File メニューのプリセット即生成はサブメニューに限定されることを確定

- FACT: Composition メニューにはプリセット作成サブメニューと `createFromPreset` の経路が存在する（`ArtifactCompositionMenu.cpp:212-256,231`）。P1 の統一後もワンクリックプリセットはこのサブメニューに限定する設計が正確であることを確定する。

### 29.2 P12: 複数削除は確認ダイアログ＋個別削除ループであることを確定

- FACT: 削除確認は単一選択時にサービス生成の文言で（`ArtifactTimelineWidget.cpp:10388`）、複数選択時に件数表示で（`:10392-10397`）行われ、実行はレイヤー毎の `removeLayerFromComposition` ループである（`:10410-10412`）。P12 のマクロ化対象はこのループであることを確定する。

### 29.3 P15: シェイプ系ツールは矩形と楕円のみであることを確定

- FACT: ツールバーのシェイプ系アクションは `shapeTool_`（矩形）と `ellipseTool_`（楕円）の2つであり（`ArtifactToolBar.cpp:258-259,452-457`）、多角形・星等のツールアクションは存在しない。P15 の flyout 拡張の前提は正確である。

### 29.4 P17: ToolType 列挙に Camera が無いことを一次情報で確定

- FACT: `ToolType` 列挙（`ArtifactToolManager.ixx:11-43`）は Selection から Fill までの31値であり、Camera メンバは含まれない（2026-12-13に列挙全体を確認）。カメラツールの実体化には列挙への追加が前提であることを確定する。

---

## 30. 第17周の検証確定事項（P3/P8/P11/P21の静的確定）

### 30.1 P3: パレットの実行は ActionManager の1点に集約されることを確定

- FACT: パレットの選択項目は `ActionManager::executeAction(actionId, ...)` で実行される（`ArtifactCommandPaletteWidget.cpp:377`）。横断検索の供給元を増やしても実行経路はこの1点であり、P3 の拡張は供給側の追加のみで足りることを確定する。

### 30.2 P8: マーカー追加は ShortcutBindings 経由であることを確定

- FACT: タイムラインでのマーカー追加は `ShortcutId::TimelineAddMarker` の照合を経由する（`ArtifactTimelineWidget.cpp:10321-10323`）。固定キーではなく登録済みバインドであり、P8 の残課題は追加ではなく編集ダイアログのみであることを確定する。

### 30.3 P11: 範囲コンボからサービスへの配線は完了していることを確定

- FACT: 再生範囲コンボの3項目（全体/ワークエリア/選択範囲）は登録され（`ArtifactPlaybackControlWidget.cpp:1191-1193`）、選択時に `setPlaybackRangeMode(mode)` が呼ばれる（`:1657`）。P11 の残課題はサービス側の Selection 実装のみであることを再確認する。

### 30.4 P21: AI 設定ページはメンバー未保持であることを確定

- FACT: 設定ダイアログ内に `aiPage_` メンバは存在しない（2026-12-13検索で0件）。AI ページは生成されるが保持されず、リセット時の再読込一覧にも readiness の一覧にも載らない。P21 残件の「AI ページのメンバ化」はこの未保持の解消であることを確定する。

---

## 31. 第18周の検証確定事項（P11/P20の静的確定）

### 31.1 P20: モード切替本体は表示適用とツールバー同期のみであることを確定

- FACT: `setWorkspaceMode` 本体（`ArtifactMainWindow.cpp:2970-2990`）は、モード変更の検知、表示適用（`applyWorkspaceMode`）、ツールバーへのモード同期、設定保存の開始のみを行う。モード別のジオメトリ保存/復元はこの経路に含まれない。P20(a) の前提は正確である。

### 31.2 P11: playableRange の定義と使用箇所を確定

- FACT: `playableRange()` は `ArtifactPlaybackService.cpp:3059` に定義され、開始位置への移動（`:2796`）と範囲取得（`:3075,4181`）で使用される。Selection モードの未実装はこの範囲決定側にあり、UI 配線（§30.3）とは独立した残課題であることを確定する。

---

## 32. 第19周の検証確定事項（P3/P6/P17/P19の静的確定）

### 32.1 P3: コマンドパレットの起動キーは固定キーであることを確定

- FACT: メインウィンドウのキー処理で `event->key() == Qt::Key_P` の判定によりパレットが切り替わる（`ArtifactMainWindow.cpp:4707`）。`ShortcutBindings` を経由しない固定キーであり、P3 のキー登録（専用ID化）の前提は正確である。

### 32.2 P6: CurveEditor の背面ドラッグは Pan 割り当てであることを確定

- FACT: 背景ドラッグでは `DragMode::Pan` が割り当てられ（`ArtifactCurveEditorWidget.cpp:2056,2151`）、Marquee は別の分岐（`:2137`）である。列挙自体は `DragMode`（`:326`）に定義される。素ドラッグ＝パン＋選択解除という P6 の前提は正確である。

### 32.3 P17: カメラアクションには固定キーが割り当てられていることを訂正・確定

- FACT: カメラツールアクションには `QKeySequence(Qt::Key_C)` が割り当てられている（`ArtifactToolBar.cpp:443`）。ただしこれは QAction への直接割当てであり、`ShortcutBindings` の ID は存在しない（§20.3）。キーが存在しないのではなく、登録体系に載っていない固定キーである。P17 の記述はこの点で正確化する。

### 32.4 P19: Timeline 数値編集ダイアログの実体を確定

- FACT: タイムライン左ペインの数値編集ダイアログ `TimelineValueEditDialog` が存在し（`ArtifactLayerPanelWidget.cpp:319`）、行編集から使用される（`:8075`）。P19 の拡張対象はこのダイアログと数値エディタ側のパーサであり、新規ダイアログの構築は不要であることを確定する。

---

## 33. 第20周の検証確定事項（P4/P14/P16の静的確定）

### 33.1 P14: プリセットダイアログの呼出元は自ファイルのみであることを確定

- FACT: `ArtifactRenderQueuePresetDialog` の出現箇所は定義ファイル内のみであり（`ArtifactRenderQueuePresetSelector.cpp:100,116,269,312,316,320`）、描画キュー画面からの呼出は無い（2026-12-13全検索）。§14 V1 の未配置判定を再確認する。

### 33.2 P16: テキストレイヤーの初期文字列を確認

- FACT: テキストツールでの作成時は `setText(UniString(QStringLiteral("Text")))` により文字列 "Text" が初期値として設定される（`ArtifactCompositionRenderControllerTextEditing.cpp:601`）。編集セッションの開始経路が無いこと（§14 V2）と合わせて、P16 の前提は正確である。

### 33.3 P4: matches() はコンテキストを持たず Undo/Redo のみ特殊扱いであることを確定

- FACT: `ShortcutBindings::matches()` はキー列の比較のみで判定し（`ArtifactCore/src/UI/ShortcutBindings.cpp:1382-1402`）、Undo/Redo のみ `QKeySequence::Undo/Redo` による特殊判定を持つ。コンテキスト解決はこの層には存在しないことを一次情報で確認した。P4 のコンテキスト登録への拡張が前提であることは正確である。

---

## 34. 第21周の検証確定事項（P8/P14/P15/P17の静的確定）

### 34.1 P8: マーカー編集ダイアログは存在しないことを確定

- FACT: `MarkerDialog` / `EditMarkerDialog` / `showMarker` に該当する実装は `Artifact/src/Widgets` 内に0件である（2026-12-13全検索）。P8 の編集ダイアログ新設の前提は正確である。

### 34.2 P14: ジョブ複製ボタンの実体を確認

- FACT: 描画キューには複製ボタンが実装され（`ArtifactRenderQueueManagerWidget.cpp:1298-1303`）、選択状態に応じた活性制御も行われる（`:597`）。§17.2 の「キュー操作は到達可能」という判定を補強する。

### 34.3 P15: 矩形ツールの押下処理は Star/Polygon モードを持つことを確定

- FACT: 矩形ツールの押下処理には StarShape / PolygonShape のモード分岐が存在する（`ArtifactCompositionRenderControllerMousePress.cpp:1458,1461`）。一方でツールバーのアクションは矩形と楕円のみである（§29.3）。処理側の受け皿は存在し、露出側の追加が P15 の残課題であることを確定する。

### 34.4 P17: setActiveTool API が存在することを確定

- FACT: ツールマネージャに `setActiveTool(ToolType)` と `activeTool()` が存在する（`ArtifactToolManager.ixx:54-55`）。カメラツールの実体化は、列挙への Camera 追加（§29.4）とこの既存APIへの接続で足りることを確定する。

---

## 35. 第22周の検証確定事項（P3/P6/P17/P19の静的確定）

### 35.1 P3: コマンドパレットの起動キーはメインウィンドウの固定判定であることを確定

- FACT: メインウィンドウのキー処理で `event->key() == Qt::Key_P` の判定によりパレットが切り替わる（`ArtifactMainWindow.cpp:4707`）。修飾キーの判定と併せて同箇所で行われ、`ShortcutBindings` を経由しない。P3 のキー登録（専用ID化）の対象はこの判定であることを確定する。

### 35.2 P6: CurveEditor の背景ドラッグは Pan、Marquee は別分岐であることを確定

- FACT: 背景ドラッグでは `DragMode::Pan` が割り当てられ（`ArtifactCurveEditorWidget.cpp:2056,2151`）、Marquee は Shift 分岐で割り当てられる（`:2137`）。列挙は `DragMode`（`:326`）に定義される。素ドラッグ＝パンという P6 の前提は正確である。

### 35.3 P17: カメラアクションの固定キー割当てを確認

- FACT: カメラツールアクションには `QKeySequence(Qt::Key_C)` が直接割り当てられている（`ArtifactToolBar.cpp:443`）。§32.3 の訂正どおり、キーは存在するが `ShortcutBindings` の ID としては存在しない。P17 の ID 化はこの QAction 割当てを登録体系へ移す作業であることを確定する。

### 35.4 P19: Timeline 数値編集ダイアログの実体を確認

- FACT: `TimelineValueEditDialog` が存在し（`ArtifactLayerPanelWidget.cpp:319`）、行編集から生成される（`:8075`）。P19 の拡張対象はこのダイアログと数値エディタ側のパーサであり、新規ダイアログの構築は不要であることを再確認する。

---

## 36. 第23周の検証確定事項（P4/P11/P15の静的確定）

### 36.1 P15: 矩形ツールの意味分岐を確定

- FACT: レイヤー選択時の矩形/楕円ツールはマスクモードで開始し（`ArtifactCompositionRenderControllerMousePress.cpp:1426-1435`）、未選択時はシェイプモードで開始する（`:1452-1461`、Star/Polygon を含む）。シェイプ種別は `QSettings` の `shape/createType` から読まれる（`:1443-1445`）。P15 の「処理側の受け皿は存在し露出が課題」という確定は正確である。

### 36.2 P4: Timeline の Tab 系固定ショートカットの実在を確定

- FACT: TimelineWidget には Tab の `QShortcut`（`ArtifactTimelineWidget.cpp:6232`）と Shift+Tab のショートカット（`:6246`）が固定キーで登録され、キー処理でも Tab が判定される（`:10423`）。P4 の Timeline 面の移行母数に含まれることを確定する。

### 36.3 P11: Selection モードは範囲を変えずに素通りすることを確定

- FACT: 再生範囲の決定では WorkArea の場合のみ範囲が差し替わり、Selection の場合はコメントのみで範囲はコンポ全体のままとなる（`ArtifactPlaybackService.cpp:638-644`）。UI 配線は完了している（§30.3）一方、サービス側の実効範囲は変わらないことを確定する。

---

## 37. 第24周の検証確定事項（P3/P6/P17/P19の静的確定）

### 37.1 P3: パレット起動キーと MRU 永続化の実態を確定

- FACT: パレットの起動は `event->key() == Qt::Key_P` の固定判定で行われ（`ArtifactMainWindow.cpp:4707`）、MRU は `QSettings` へ永続化される（`ArtifactCommandPaletteWidget.cpp:543,571,616`）。P3 のキー登録と横断検索の前提は正確である。

### 37.2 P6: CurveEditor の背面ドラッグ割当てを確定

- FACT: 背景ドラッグでは `DragMode::Pan` が割り当てられ（`ArtifactCurveEditorWidget.cpp:2056,2151`）、Marquee は別分岐である（`:2137`）。列挙は `DragMode`（`:326`）に定義される。素ドラッグ＝パンという P6 の前提は正確である。

### 37.3 P17: カメラアクションのキー割当てを確認

- FACT: カメラツールアクションには `QKeySequence(Qt::Key_C)` が直接割り当てられている（`ArtifactToolBar.cpp:443`）。§32.3 の訂正どおり、キーは存在するが `ShortcutBindings` の ID としては存在しない。P17 の ID 化はこの QAction 割当てを登録体系へ移す作業である。

### 37.4 P19: Timeline 数値編集ダイアログの実体を確認

- FACT: `TimelineValueEditDialog` が存在し（`ArtifactLayerPanelWidget.cpp:319`）、行編集から生成される（`:8075`）。P19 の拡張対象はこのダイアログと数値エディタ側のパーサであり、新規ダイアログの構築は不要であることを再確認する。

---

## 38. 第25周の検証確定事項（P2/P6/P14/P17の静的確定）

### 38.1 P17: カメラアクションのクリック処理の実態を確定

- FACT: ツールアクションの共通処理では `setCurrentTool(action->text())` が全アクションに対して先に実行され（`ArtifactToolBar.cpp:677`）、カメラアクションの分岐では `cameraToolRequested()` の発行のみが行われる（`:690-691`）。表示上の選択状態は更新されるが、ツール自体は切り替わらない。P17 の前提（見た目と実挙動の不一致）は正確である。

### 38.2 P6: CurveEditor のドラッグモード割当てを確定

- FACT: 背景ドラッグでは `DragMode::Pan` が割り当てられ（`ArtifactCurveEditorWidget.cpp:2056,2151`）、Marquee は Shift 分岐で割り当てられる（`:2137`）。列挙は `DragMode`（`:326`）に定義される。素ドラッグ＝パンという P6 の前提は正確である。

### 38.3 P2: 回復ワークスペースウィジェットが存在することを確定

- FACT: `ArtifactRecoveryWorkspaceWidget` が存在する（`Artifact/include/Widgets/ArtifactRecoveryWorkspaceWidget.ixx:10-15`、`Artifact/src/Widgets/ArtifactRecoveryWorkspaceWidget.cpp:22`）。§27.1 の版一覧API（呼出元0件）と合わせ、回復表示側の基盤は存在するが起動導線への接続が残課題であることを確定する。

### 38.4 P14: プリセット保存ストアの利用箇所を確定

- FACT: `presetStore_` は宣言と生成のみが行われ（`ArtifactRenderQueueManagerWidget.cpp:185,204`）、ファイル内での他の使用箇所は無い（2026-12-13検索で2件のみ）。保存基盤（`FastSettingsStore` の `render_queue_presets.cbor`）は用意されている一方、セレクタ到達性と合わせた配線が残課題であることを確定する。

---

## 39. 第26周の検証確定事項（P14/P15/P17の静的確定）

### 39.1 P14: ジョブ毎の書式設定ダイアログは接続済みであることを確定

- FACT: 描画キューの書式設定は、選択中ジョブの設定を読んで `ArtifactRenderOutputSettingDialog` を生成する経路で接続されている（`ArtifactRenderQueueManagerWidget.cpp:2313-2326`）。P14 の残課題はこのジョブ毎設定ではなく、名前付きプリセットカタログの到達性のみであることを再確認する。

### 39.2 P17: ツール切替の実経路を確定

- FACT: ツールバーからのツール切替は `setTool(ToolType::...)` の呼出で統一され（`ArtifactToolBar.cpp` 内22箇所、2026-12-13計測）、カメラアクションのみがこの経路に入っていない（§38.1）。P17 の接続先はこの `setTool` 経路であることを確定する。

### 39.3 P15: ツールバーに Polygon/Star のツールは無いことを確定

- FACT: `ArtifactToolBar.cpp` 内の "Polygon"/"Star" を含む言及は6件あるが、内訳は "Material" や "start" を含む文字列であり、ポリゴン/星形のツールアクションは存在しない（2026-12-13確認）。押下処理側の Star/Polygon モード（§36.1）は存在する一方、ツールバーからの露出が無いことを確定する。

---

## 40. 第27周の検証確定事項（P1/P12/P13/P20の静的確定）

### 40.1 P13: Project パネルに Interpret Footage の起動経路が無いことを確定

- FACT: `ArtifactProjectManagerWidget.cpp` 内に `InterpretFootage` の言及は0件である（2026-12-13検索）。ダイアログの起動は Asset Browser のみであること（§19.3）を再確認する。

### 40.2 P1: 作成ダイアログの Duration は配線済みであることを確定

- FACT: 作成ダイアログには Duration スピンが存在し（範囲0.1〜3600秒、既定10秒、`ArtifactCreateCompositionDialog.cpp:370,464-468,482`）、初期パラメータへ反映される（`:720`）。一方、開始タイムコード欄は未配線である（§7 P2）。P1/P2 の対象範囲はこの差分に限定されることを確定する。

### 40.3 P20: ワークスペースプリセットの保存/削除アクションが存在することを確定

- FACT: View メニューにはプリセットメニューと保存/削除/リセットのアクションが存在する（`ArtifactViewMenu.cpp:1143-1156,2060-2062`）。カスタムレイアウトプリセットの保存基盤は存在し、P20(a) の残課題はモード切替への適用範囲であることを確定する。

### 40.4 P12: TimelineWidget 内の MacroUndoCommand 使用を確定

- FACT: `ArtifactTimelineWidget.cpp` 内の `MacroUndoCommand` の出現は8箇所である（2026-12-13計測）。複数削除のマクロ化（P12）は同一ファイル内の既存パターンの流用で足りることを確定する。

---

## 41. 第28周の検証確定事項（P8/P15/P20の静的確定）

### 41.1 P8: マーカーモデルに duration フィールドは無いことを訂正

- FACT: `ArtifactInOutPoints.ixx` 内に `duration` を含む文字列は0件である（2026-12-13検索）。モデルが持つのは comment・color・webLink・tags であり（`:44,46,47,48`）、duration はモデルにも表示構造体にも存在しない。§19.4/§26.1 の「モデル側に duration がある」という前提を訂正する。P8 の表示拡張で扱うのは webLink/tags の2項目であり、duration を表示したい場合はモデルへの追加が前提となる。

### 41.2 P15: ShapeType 列挙の全値を確認

- FACT: `ShapeType` 列挙は Rect から Cross までの12値を持つ（`ArtifactShapeLayer.ixx:40-53`）。Star（`:43`）と Polygon（`:44`）は列挙値として存在し、押下処理側の分岐（§36.1）まで揃っている。露出側（ツールバー）への追加が P15 の残課題であることを確定する。

### 41.3 P20: ワークスペースプリセットメニューの再読込経路を確定

- FACT: `refreshWorkspacePresetMenu()` が定義され（`ArtifactViewMenu.cpp:3205`）、呼出元も存在する（`:2157`）。プリセットメニューの再構築基盤は完成しており、P20(a) のモード別レイアウト保存はこの既存経路への接続で足りることを確定する。

---

## 42. 第29周の検証確定事項（P11/P15/P17/P20の静的確定）

### 42.1 P15: ShapeType 列挙の全値を確認

- FACT: `ShapeType` 列挙は Rect から Cross までの12値を持つ（`ArtifactShapeLayer.ixx:40-53`）。Star（`:43`）と Polygon（`:44`）は列挙値として存在し、押下処理側の分岐（§36.1）まで揃っている。露出側（ツールバー）への追加が P15 の残課題であることを再確認する。

### 42.2 P17: setActiveTool API の存在を確定

- FACT: ツールマネージャに `setActiveTool(ToolType)` と `activeTool()` が存在する（`ArtifactToolManager.ixx:54-55`）。カメラツールの実体化は、列挙への Camera 追加（§29.4）とこの既存APIへの接続で足りることを確定する。

### 42.3 P15: Layer メニューでの ShapeType 使用を確定

- FACT: Layer メニュー内での `ShapeType::` の使用は43箇所ある（2026-12-13計測）。メニュー生成側では複数シェイプ種別が既に扱われており、ツールバー露出（§39.3）だけが残課題であることを確定する。

### 42.4 P11: PlaybackRangeMode のアクセサを確認

- FACT: サービス側に `playbackRangeMode()` アクセサが存在する（`ArtifactPlaybackService.ixx:170`）。コンボの現在値表示と同期する基盤は揃っており、P11 の残課題は範囲決定側の Selection 実装のみであることを再確認する。

---

## 43. 第30周の検証確定事項（P4/P11/P14の静的確定）

### 43.1 P4: TimelineWidget の固定 `QShortcut` の母数を確定

- FACT: `ArtifactTimelineWidget.cpp` 内の `new QShortcut` は12箇所である（2026-12-13計測）。§36.2 で確定した Tab 系の固定キーと合わせ、Timeline 面の移行母数はこの12生成箇所に集約されることを確定する。

### 43.2 P14: 書式設定ダイアログはジョブ設定で初期化されることを確定

- FACT: 描画キューの書式設定では、選択中ジョブの出力設定（形式・コーデック・解像度・fps・ビットレート/CRF・音声・マルチチャンネル）を読み込んでダイアログを初期化する（`ArtifactRenderQueueManagerWidget.cpp:2313-2343`）。ジョブ毎設定の導線は完成しており、P14 の残課題がプリセットカタログの到達性のみであることを再確認する。

### 43.3 P11: 範囲コンボの現在値同期を確認

- FACT: 再生範囲コンボは `playbackRangeCombo_->setCurrentIndex(index)` により現在値へ同期される（`ArtifactPlaybackControlWidget.cpp:1897`）。§42.4 で確認したアクセサと合わせ、表示側の同期基盤は揃っていることを確定する。

---

## 44. 第31周の検証確定事項（P11/P14/P17の静的確定）

### 44.1 P17: ShortcutBindings に単独 C キーのカメラツール割当てが無いことを確定

- FACT: `ShortcutBindings.cpp` 内の `Key_C` を含む既定値は Ctrl+C（コピー系 2件）、Alt+C 系（作業カーソル・表示色）のみであり、単独 C キーのカメラツール割当ては存在しない（2026-12-13検索で6件すべて修飾付き）。§32.3 の訂正どおり、カメラの C キーは QAction への直接割当てであり、登録体系に載っていないことを確定する。

### 44.2 P14: 書式設定ダイアログの初期化項目を確定

- FACT: 書式設定ダイアログは選択中ジョブの設定（形式・コーデック・解像度・fps・フレーム範囲の推定・ビットレート/CRF・音声・マルチチャンネル・フレームパディング・開始タイムコード・ドロップフレーム・ビット深度・EXR圧縮・音声コーデック）を読み込んで初期化し（`ArtifactRenderQueueManagerWidget.cpp:2313-2357`）、preflight 要約も設定する。ジョブ毎設定の導線は完成しており、P14 の残課題はプリセットカタログの到達性のみであることを再確認する。

### 44.3 P11: 範囲コンボの現在値同期を確認

- FACT: 再生範囲コンボは `playbackRangeCombo_->setCurrentIndex(index)` により現在値へ同期される（`ArtifactPlaybackControlWidget.cpp:1897`）。§42.4 で確認したアクセサと合わせ、表示側の同期基盤は揃っていることを確定する。

---

## 45. 第32周の検証確定事項（P4/P11/P13/P14の静的確定）

### 45.1 P4: メインウィンドウの `QShortcut` 生成は0件であることを確定

- FACT: `ArtifactMainWindow.cpp` 内の `new QShortcut` は0件である（2026-12-13計測）。メインウィンドウ側の固定キーはキーイベント判定で処理されており、P4 の移行対象はこの判定側であることを確定する。

### 45.2 P11: 範囲コンボの生成直後の既定値を確認

- FACT: 再生範囲コンボは「コンポジション全体」「ワークエリア」「選択範囲」の順で項目を登録する（`ArtifactPlaybackControlWidget.cpp:1191-1193`）。生成直後の現在値は先頭項目であり、サービス側の保持値への同期は `setCurrentIndex` で行われる（`:1897`）。P11 の残課題は範囲決定側の Selection 実装のみであることを再確認する。

### 45.3 P13: 連番検出チェックボックスの既定値を確認

- FACT: メディアピッカーの「Detect image sequences」チェックボックスは既定でオンである（`ArtifactImportAssetsDialog.cpp:548-551`、`setChecked(true)`）。連番検出は既定で有効であり、P13(b) のピッカー側 fps 指定の追加と矛盾しないことを確定する。

### 45.4 P14: 書式設定ダイアログの初期化項目を確定

- FACT: 書式設定ダイアログは選択中ジョブの設定（形式・コーデック・解像度・fps・フレーム範囲の推定・ビットレート/CRF・音声・マルチチャンネル・フレームパディング・開始タイムコード・ドロップフレーム・ビット深度・EXR圧縮・音声コーデック・preflight要約）を読み込んで初期化する（`ArtifactRenderQueueManagerWidget.cpp:2313-2357`）。ジョブ毎設定の導線は完成しており、P14 の残課題はプリセットカタログの到達性のみであることを再確認する。

---

## 46. 第33周の検証確定事項（P11/P15/P17の静的確定）

### 46.1 P15: Layer メニューでの ShapeType 使用範囲を確定

- FACT: Layer メニュー内での `ShapeType::` の使用は43箇所であり、値としては Arrow/Cross/Diamond/Ellipse/Gear/Heart/Line/Polygon/Rect/Square/Star/Triangle の12種類全てが現れる（2026-12-13計測）。メニュー生成側では全種別が扱われており、ツールバー露出（§39.3）が残課題であることを確定する。

### 46.2 P17: setActiveTool API の存在を確定

- FACT: ツールマネージャに `setActiveTool(ToolType)` と `activeTool()` が存在する（`ArtifactToolManager.ixx:54-55`）。カメラツールの実体化は、列挙への Camera 追加（§29.4）とこの既存APIへの接続で足りることを確定する。

### 46.3 P11: PlaybackRangeMode のアクセサを確認

- FACT: サービス側に `playbackRangeMode()` アクセサが存在する（`ArtifactPlaybackService.ixx:170`）。コンボの現在値表示と同期する基盤は揃っており、P11 の残課題は範囲決定側の Selection 実装のみであることを再確認する。

---

## 47. 第34周の検証確定事項（P1/P11/P14/P20の静的確定）

### 47.1 P1: プリセット即生成の接続先を確定

- FACT: プリセットメニューの各アクションは `createFromPreset` へ接続され（`ArtifactCompositionMenu.cpp:383-385`）、定義も存在する（`:422`）。P1 の統一後もこのサブメニュー経路を残す設計が正確であることを確定する。

### 47.2 P14: 書式設定ダイアログの確定反映を確認

- FACT: 書式設定ダイアログは `dialog.exec()` で表示され（`ArtifactRenderQueueManagerWidget.cpp:2359`）、Accepted 時には出力パス・出力設定・各種設定がサービスへ書き戻される（`:2360-2373`）。ジョブ毎設定の往復は完成しており、P14 の残課題はプリセットカタログの到達性のみであることを再確認する。

### 47.3 P20: プリセット保存アクションの接続を確認

- FACT: 「現在のレイアウトを保存」アクションが生成され接続されている（`ArtifactViewMenu.cpp:2064-2067,2080`）。カスタムプリセットの保存導線は存在し、P20(a) の残課題はモード切替への適用範囲であることを確定する。

### 47.4 P11: 範囲コンボの生成直後の既定値を確認

- FACT: 再生範囲コンボは「コンポジション全体」「ワークエリア」「選択範囲」の順で項目を登録する（`ArtifactPlaybackControlWidget.cpp:1191-1193`）。生成直後の現在値は先頭項目であり、サービス側の保持値への同期は `setCurrentIndex` で行われる（`:1897`）。P11 の残課題は範囲決定側の Selection 実装のみであることを再確認する。

---

## 48. 第35周の検証確定事項（P12/P17/P20の静的確定）

### 48.1 P12: 削除確認メッセージの供給元を確定

- FACT: 単一レイヤー削除時の確認文言はサービス側で生成される（`ArtifactProjectService::layerRemovalConfirmationMessage`、`Artifact/src/Service/ArtifactProjectService.cpp:5209`）。P12 のマクロ化の際もこの供給元はそのまま使えることを確定する。

### 48.2 P17: ツールバーのcompact表示の実態を確定

- FACT: ツールバーの既定表示モードは Compact であり（`ArtifactToolBar.cpp:295`）、常時表示アイテムと隠れるアイテムが明示的に分けられる（`:320-321`）。`setCompactMode` により IconsOnly/Full と切り替えられる（`:836-841`）。カメラボタンが compact 時に隠れる側に属するかはアイテム分類次第であり、P17 の露出設計で確認する項目として確定する。

### 48.3 P20: レイアウトプリセット保存の接続先を確定

- FACT: 「現在のレイアウトを保存」アクションが生成され接続されている（`ArtifactViewMenu.cpp:2064-2067,2080`）。カスタムプリセットの保存導線は存在し、P20(a) の残課題はモード切替への適用範囲であることを再確認する。

---

## 49. 第36周の検証確定事項（P4/P11/P17/P20の静的確定）

### 49.1 P17: ツールバーのcompact表示の既定を確定

- FACT: ツールバーの既定表示モードは Compact であり（`ArtifactToolBar.cpp:295`）、常時表示アイテムと隠れるアイテムが明示的に分けられる（`:320-321`）。`setCompactMode` により IconsOnly/Full と切り替えられる（`:836-841`）。カメラボタンが compact 時に隠れる側に属するかはアイテム分類次第であり、P17 の露出設計で確認する項目として確定する。

### 49.2 P20: レイアウト保存の実行経路を確定

- FACT: 「現在のレイアウトを保存」アクションはプリセット名入力を経て `ArtifactWorkspaceManager::savePreset` を呼び、失敗時には警告を表示する（`ArtifactViewMenu.cpp:2064-2067,2080-2097`）。カスタムプリセットの保存導線は完成しており、P20(a) の残課題はモード切替への適用範囲であることを確定する。

### 49.3 P4: メインウィンドウの固定キー判定の母数を確定

- FACT: `ArtifactMainWindow.cpp` 内の `event->key() ==` 判定は12箇所である（2026-12-13計測）。パレット起動（§37.1）を含む固定キー処理の移行母数として記録する。

### 49.4 P11: 範囲コンボの項目順と同期を確認

- FACT: 再生範囲コンボは「コンポジション全体」「ワークエリア」「選択範囲」の順で項目を登録し（`ArtifactPlaybackControlWidget.cpp:1191-1193`）、生成直後の現在値は先頭項目である。サービス側の保持値への同期は `setCurrentIndex` で行われる（`:1897`）。P11 の残課題は範囲決定側の Selection 実装のみであることを再確認する。

---

## 50. 第37周の検証確定事項（P2/P8/P15/P20の静的確定）

### 50.1 P2: 回復ポイントの剪定は内部呼出で実行されることを確定

- FACT: `pruneOldRecoveryPoints()` は回復スナップショットの保存成功後に内部から呼ばれる（`Artifact/include/Project/ArtifactAutoSaveManager.ixx:188`）。外部からの呼出元が0件であることは §27.1 の確認どおりであり、上限設定API（`setMaxRecoveryPoints`, `:130`）も外部呼出が無い。P2 の配線先は設定画面からの接続のみであることを確定する。

### 50.2 P8: 次マーカーへの既定キーを確定

- FACT: 次マーカーへの移動には既定値 Shift+M が登録されている（`ArtifactCore/src/UI/ShortcutBindings.cpp:1109`）。P8 の編集ダイアログ化の際もこの既存バインドは流用できることを確定する。

### 50.3 P15: シェイプ系アクションの生成箇所を確定

- FACT: シェイプツールと楕円ツールはツールバーで生成され（`ArtifactToolBar.cpp:452-462`）、それぞれ固定キー Q / Shift+Q が直接割り当てられている。ポリゴン・星形のアクションは存在しない（§39.3）。P15 の露出追加はこの生成箇所への追加で足りることを確定する。

### 50.4 P20: プリセット削除アクションの接続を確認

- FACT: プリセット削除アクションが生成され接続されている（`ArtifactViewMenu.cpp:2068-2071,2098`）。保存・削除・リセットの導線は揃っており、P20(a) の残課題はモード切替への適用範囲であることを再確認する。

---

## 51. 第38周の検証確定事項（P3/P4/P11/P20の静的確定）

### 51.1 P11: 再生範囲モードの既定値を確認

- FACT: サービス側の保持値は `PlaybackRangeMode::All` で初期化され（`ArtifactPlaybackService.cpp:258`）、モード設定時に同値比較で早期リターンする（`:2759-2762`）。コンボの生成直後の既定値（先頭項目）と合わせて、既定は「コンポジション全体」であることを確定する。

### 51.2 P4: メインウィンドウの固定キー判定の母数を確定

- FACT: `ArtifactMainWindow.cpp` 内の `event->key() ==` 判定は12箇所である（2026-12-13計測）。パレット起動（§37.1）を含む固定キー処理の移行母数として記録する。

### 51.3 P20: レイアウトプリセット保存の実行経路を確定

- FACT: 「現在のレイアウトを保存」アクションはプリセット名入力を経て `ArtifactWorkspaceManager::savePreset` を呼び、失敗時には警告を表示する（`ArtifactViewMenu.cpp:2064-2067,2080-2097`）。カスタムプリセットの保存導線は完成しており、P20(a) の残課題はモード切替への適用範囲であることを確定する。

### 51.4 P3: MRU スコアの使用箇所を確認

- FACT: MRU スコア計算 `mruScoreFor` が候補順序付けに使用される（`ArtifactCommandPaletteWidget.cpp:305,326`、定義 `:575`）。永続化（`:571` の `QSettings`）と合わせ、パレットの並び替え基盤は完成していることを確定する。

---

## 52. 第39周の検証確定事項（P8/P14/P20の静的確定）

### 52.1 P8: 前マーカーへの既定キーを確定

- FACT: 前マーカーへの移動は `TimelinePreviousMarker` として登録され、既定値は Ctrl+Shift+M である（`ArtifactCore/src/UI/ShortcutBindings.cpp:1110`、ID定義は `ShortcutBindings.ixx:51`）。TimelineWidget 側でも同IDで判定される（`ArtifactTimelineWidget.cpp:10333`）。次マーカーの Shift+M（§50.2）と対をなす既存バインドであり、P8 の編集ダイアログ化の際もこの体系を流用できることを確定する。

### 52.2 P14: presetStore_ のメソッド呼出が無いことを確定

- FACT: `ArtifactRenderQueueManagerWidget.cpp` 内で `presetStore_->` の呼出は0件である（2026-12-13検索）。ストアは宣言と生成のみが行われ、保存・読込の実呼出は無い。P14 の配線作業はセレクタ到達性に加えてストアの実利用も含むことを確定する。

### 52.3 P20: プリセット削除の実行経路を確定

- FACT: プリセット削除は一覧取得→空チェック→選択ダイアログ→確認ダイアログ→削除実行の順で接続されている（`ArtifactViewMenu.cpp:2098-2123`）。保存・削除・リセットの導線は揃っており、P20(a) の残課題はモード切替への適用範囲であることを再確認する。

---

## 53. 第40周の検証確定事項（P11/P13の静的確定と子文書整理）

### 53.1 P13: 再リンク候補ピッカーの実体を確認

- FACT: 候補提示ダイアログ `RelinkCandidatePickerDialog` が存在し、Asset Browser から起動される（`Artifact/src/Widgets/Asset/ArtifactAssetBrowser.cpp:162,164,4328`）。P13(a) の入口追加はこの既存ダイアログへの接続で足りることを再確認する。

### 53.2 P11: Selection モードの分岐を確認

- FACT: 再生範囲の決定には `PlaybackRangeMode::Selection` の分岐が存在する（`ArtifactPlaybackService.cpp:641`）。§36.3 で確定したとおり、範囲は差し替わらない（コンポ全体のまま）。P11 の残課題は範囲決定側の実装のみであることを再確認する。

### 53.3 子リポジトリ文書の整理（ユーザー許可のもと実施）

- `Artifact/docs/`（91件）と `ArtifactCore/docs/`（45件）の最終更新日なし108件へ、各子の git 最終タッチ日を補完した（`Artifact` 71件、`ArtifactCore` 37件。変更ファイル計109件）。
- `ArtifactCore/docs/` の `file:///` 絶対リンク12件（2ファイル）を相対パスへ変換した。`.cppm` 宛は実在する `.cpp` へ付け替えた。
- 子文書内の SUPERSEDED バナーは0件であり、移動は実施していない。子側の置き場所（ルート loose 等）の振り分けは次周以降の個別判断とする。

---

## 54. 第41周の検証確定事項（P2/P9/P18の静的確定）

### 54.1 P2/V7: ビットレート既定モードは CRF であることを確定

- FACT: 描画ジョブとエンコーダの双方でレート制御の既定値は `RateControlMode::Crf` である（`ArtifactRenderQueueJob.ixx:132`、`FFMpegEncoder.ixx:40`、列挙定義は各 `:63` / `:27`）。ビットレート入力が効くのは Bitrate モード選択時のみであり（§16 V7）、Insight の「死に設定」主張は既定モード側の表示の問題として裏付けられる。P2 の警告対象は「CRF 既定時にビットレート欄を表示する」点に絞られることを確定する。

### 54.2 P9: CompositionEditor の stop はサービスへの委譲であることを確定

- FACT: `ArtifactCompositionEditor::stop()` は `ArtifactPlaybackService::stop()` を呼び、続いてレンダコントローラ群を停止する（`ArtifactCompositionEditor.cpp:16973-16982`）。独自の再生状態を持たず、サービスへ委譲する薄いラッパであることを一次情報で確認した。P9 の集約対象はこのラッパではなく、ActiveContext の文字列ディスパッチ（§19.1）であることを確定する。

### 54.3 P18: モーションブラーの制御点はコンポジション側にあることを確定

- FACT: モーションブラーの有効化はコンポジション初期化パラメータに存在する（`ArtifactCompositionInitParams.ixx:132-133` の `motionBlurEnabled` / `setMotionBlurEnabled`）。カメラレイヤーにも同名の setter がある（`ArtifactCameraLayer.ixx:70`）。基底レイヤーに per-layer フラグが無いことは §18.4 の確認どおりであり、レイヤー単位化には基底への追加が前提であることを再確認する。

---

## 55. 実装記録（第1バッチ・2026-12-14）

ユーザーの明示指示（「実装できそうなもの提案たいりょうにして」）のもと、静的に安全な提案5件を実装した。AGENTS.md の「新規シグナル＆スロット接続は絶対禁止」（`AGENTS.md:137`）に従い、新規接続は追加せず、既存ハンドラ本体・戻り値・既存設定経路への接続のみで実装した。ビルド・テスト・GUI確認は `AGENTS.md:238`（ユーザーの明示指示があるまで禁止）に従い実施していない。本節の検証は静的確認（対象ファイルのクリーン状態、括弧バランス、シンボル配置、既存パターンの一致）のみであり、コンパイル確認は未実施である。

### P21 設定検索の完全性＋AIページの実配線

- `PluginSettingPage::searchableItems()` を実装した（`ApplicationSettingDialog.cpp:3291`、テーブル／更新ボタン／フォルダボタン）。
- `AISettingPage::searchableItems()` を実装した（`:3353`、クラウド設定ウィジェット）。
- AI ページは定義のみで設定ダイアログに未登録だったため、カテゴリ「AI」・ページ追加・`pages_` 登録・ダイアログの load/save・プロジェクト上書きリセット時の一括再読込へ配線した（メンバー `aiPage_` `:2728`、生成 `:2911`）。リセット一覧には Plugin ページも追加した。
- General ページの検索項目に自動保存の Enable／間隔を追加した。

### P2 自動保存 Enable の配線

- `ArtifactAppSettings` に `autoSaveEnabled` を追加した（宣言 `ArtifactCore/include/Application/ArtifactAppSettings.ixx:29-30`、スキーマ登録と実装 `ArtifactCore/src/Application/ArtifactAppSettings.cpp:28,268-275`、既定 true）。
- 設定画面のチェックボックスを読込・保存へ接続した（`ApplicationSettingDialog.cpp:559` ほか）。
- 起動時の自動保存マネージャ開始と、回復タイマーのスナップショット生成をこのフラグでゲートした（`AppMain.cpp:6817,7480`）。間隔変更の即時反映（タイマーの再スケジュール）は本バッチの対象外であり、次バッチ候補とする。プロジェクト側パラメータ（`ArtifactProjectInitParams` の同名フラグ）は既存のまま残置し、二重管理の解消は別途設計判断とする。

### P7 Opacity の Transform グループ移動

- `layer.opacity` プロパティの所属を Layer グループから Transform グループへ移した（追加位置は `ArtifactAbstractLayerPropertyGroups.cpp:491`）。
- タイムライン左ペインは Transform グループのみを表示する（`ArtifactAbstractLayerUtilities.cpp:99-102`）ため、この移動で Opacity が左ペインに露出する。プロパティパス自体は不変であり、保存形式への影響は無い。

### P10 Preview Work Area ボタンで再生開始

- 既存ハンドラの本体へ `service->play()` を追加した（`ArtifactPlaybackControlWidget.cpp:1645`）。範囲設定（ワークエリア）と予熱の既存処理はそのまま流用し、再生は `ArtifactPlaybackService` の公開API経由である（AGENTS の Transport 一本化に準拠）。

### P17 カメラボタンの無効化（暫定）

- カメラツールは `ToolType` に未登録で実体が無く、押せる見た目で無反応だった。ボタンに理由付きツールチップを付け、無効化した（`ArtifactToolBar.cpp:443-446`）。実体化（列挙追加＋`setTool` 接続）は次バッチ以降の課題とする。

### 次バッチ候補（未実装）

- P12 Undo 予算（`setBudget`）の設定画面配線（設定UI自体が無いため新規追加が必要）
- P14 プリセットカタログの到達性（保存ストアの実利用配線を含む）
- P1 入口統一、P4 コンテキスト登録、P15 New Mask（新規接続を伴うため AGENTS の設計レビュー前提）
- P2 の間隔変更の即時反映（タイマー再スケジュール）

---

## 56. 実装記録（第2バッチ・2026-12-14）

第1バッチ（§55）に続き、P12・P14・P2間隔反映の3件を実装した。制約は第1バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施／検証は静的確認のみ）。

### P12 Undo予算の設定配線

- `ArtifactAppSettings` に Undo 予算の保持キーを追加した（宣言 `ArtifactCore/include/Application/ArtifactAppSettings.ixx:32-35`、スキーマ登録 `Undo/HistoryLimit` 既定100件・`Undo/MemoryLimitMB` 既定256MB は `ArtifactAppSettings.cpp:29-30`、getter/setter は `:279-293`）。
- Memory & Performance 設定ページに Undo 履歴件数とメモリ上限のスピンボックスを追加し、load/save と検索項目へ接続した（`ApplicationSettingDialog.cpp:1627-1641` ほか）。保存時には `UndoManager::setBudget` へ即時反映する（`:1714-1718`、import は `:92`）。
- 起動時にも同値を `setBudget` へ適用する（`AppMain.cpp:7478` 付近）。`maxSingleEntryBytes` は既定のまま据え置く。

### P2 自動保存間隔の即時反映

- 回復タイマーの既存タイムアウトハンドラ（接続自体は既存）で、毎回現在の設定間隔を読み直し、タイマー間隔と `ArtifactAutoSaveManager::setAutoSaveInterval` を同期するようにした（`AppMain.cpp:7492,7495`）。設定画面で間隔を変更すると、次回タイマー発火時に反映される。

### P14 presetStore の実利用（部分実装）

- 描画キューの書式設定ダイアログ（既存ハンドラ）で、確定時にジョブ名をキーとして出身形式（format/codec/profile/width/height/fps/bitrateKbps）を `presetStore_` へ保存し（`ArtifactRenderQueueManagerWidget.cpp:2421-2435`）、次回ダイアログ表示時に初期値として読み込むようにした（`:2359-2375`）。これまで宣言と生成のみだったストアが初めて実利用される。
- 残課題: 名前付きプリセットのカタログ選択UI（セレクタダイアログの到達性）と、保存済みプリセットボタン群の生成・接続は、新規接続を伴うため本バッチでは実施していない（AGENTS.md:137 の設計レビュー前提）。

### 検証範囲

- 対象ファイルの括弧バランス、シンボル配置（`setBudget`、`presetStore_->`、`setInterval`）を静的に確認した。差分中の `connect(` を含む行は、既存の回復タイマー接続のキャプチャ変更1行のみであり、新規接続の追加は無い。
- コンパイル確認は未実施（AGENTS.md:238）。型・名前空間解決の残存リスクは第1バッチと同様に明記する。

---

## 57. 実装記録（第3バッチ・2026-12-14）

P17（ToolType::Camera 実体化）と P1（新規コンポ入口統一）を実装した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施／検証は静的確認のみ）。

### P17 ToolType::Camera の実体化

- 列挙の末尾へ `Camera` を追加した（既存値の番号を変えないため末尾追加。`Artifact/include/Tool/ArtifactToolManager.ixx:42-45`）。
- `ArtifactToolManager::toolName` に `Camera` のケースを追加した（`Artifact/src/Tool/ArtifactToolManager.cpp:66`）。列挙に対する switch は他箇所とも default 分岐を持つことを確認済みである。
- ツールバーのカメラアクション分岐（既存の triggered ハンドラ内）で `setTool(ToolType::Camera)` を呼ぶようにし、暫定の無効化を解除してツールチップを元に戻した（`ArtifactToolBar.cpp:180,443,692-693`）。`cameraToolRequested()` の発行は互換のため残置する。
- 残課題: ビューポートでの通常ドラッグによるオービット操作は、既存の Alt+LMB オービット経路（修飾キー駆動）がそのまま残っており、Camera ツール選択時の素ドラッグ割当ては本バッチでは実装していない（エディタのマウス処理への接続が別途必要）。

### P1 新規コンポ入口の統一

- File メニューの新規コンポジションは、旧2段ダイアログ（プリセット選択＋名前入力）を廃止し、Composition メニューと同じ `CreateCompositionDialog` 経路へ統一した（`ArtifactFileMenu.cpp:553-566`、import は `:48`）。
- Welcome 経路（`CreateCompositionRequestedEvent` の購読側）も、プリセット即生成（`hdPreset()`）を廃止し、同じ作成ダイアログを開く経路へ統一した（`ArtifactMainWindow.cpp:108,1847` 付近、import は `:108`）。
- プリセットからのワンクリック生成は Composition メニューのサブメニュー（`createFromPreset`）にのみ残る。ダイアログは既存の `CreateCompositionDialog` をそのまま流用し、新規ダイアログは作っていない。

### 検証範囲

- 対象5ファイルの括弧バランス、シンボル配置（`ToolType::Camera`、`CreateCompositionDialog`、`import Dialog.Composition`）を静的に確認した。差分に新規の `connect(` 追加は無い。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 58. 実装記録（第4バッチ・2026-12-14）

P17 の残課題（Camera ツール選択時の素ドラッグオービット）を実装した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P17 Camera ツールの素ドラッグオービット

- 既存のオービット開始条件（左ボタン＋Alt＋Ctrlなし）へ「Camera ツールが選択されていること」を追加し、修飾キーなしの左ドラッグでもオービットが始まるようにした。対象は両入力経路である（Qt 経路 `ArtifactCompositionEditor.cpp:6668-6673`、native Win32 経路 `:7240-7246`）。
- オービット移動処理、カーソル、フィードバック表示、解放処理は既存の `isAltOrbiting_` 経路をそのまま流用しており、新規の状態や接続は追加していない。Ctrl+Alt のワークカーソル配置など既存の修飾キー動作は不変である（オービット条件に Ctrl なしを維持）。
- 前提として第3バッチで `ToolType::Camera` と `setTool(ToolType::Camera)` の接続が完了している。

### 検証範囲

- 対象ファイルの括弧バランスと、追加した2箇所の条件式の配置を静的に確認した。新規の `connect(` 追加は無い。編集対象ファイルには並行作業の未コミット変更が含まれていたため、編集は現在の作業ツリー内容に対して最小の置換のみを行った。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 59. 実装記録（第5バッチ・2026-12-14）

P3 のダミーコマンド除去と、P5/P6 の CurveEditor ダブルクリックキー追加を実装した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P3 ダミーコマンドの除去

- コマンドパレットの登録一覧から、実処理を持たないダミー2件（`palette.dummy.echo` / `palette.dummy.noop`）を削除した（`ArtifactCommandPaletteWidget.cpp:430-438` の一覧）。残る5件（About / Add Mask / Solo / In・Out 移動）はいずれも実ハンドラを持つ。
- CMake の機能フラグ説明文を実態に合わせて是正した（「shell only, no real action registration yet」→「search and execute registered application commands」、`Artifact/CMakeLists.txt:2820`）。既定値 OFF は変更していない。

### P5/P6 CurveEditor ダブルクリックでのキー追加

- `mouseDoubleClickEvent` で、既存キー上は従来どおりトラックフォーカスとし、それ以外は既存の Ctrl+クリック挿入（CE-5）と同一経路（`interactionStarted` → `impl_->insertKeyAt(data)` → `interactionFinished`）でクリック位置へキーを追加するようにした（`ArtifactCurveEditorWidget.cpp:2405-2416`）。
- 派生グラフ（Speed 等）では追加しない（Ctrl+クリックと同じガード条件）。編集無効時は従来の背景ダブルクリック（全トラック表示＋フィット）へフォールバックする。
- 挙動変更: 編集有効時の背景ダブルクリックは「全トラック表示＋フィット」から「クリック位置へキー追加」へ変わる。フィットは従来どおり他の導線（ボタン等）から実行できる。

### 検証範囲

- 対象3ファイルの括弧バランスと差分の最小性（本編集のハンクのみ）を静的に確認した。新規の `connect(` 追加は無い。CMakeLists.txt には並行作業の変更が含まれていたため、編集は該当行への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 60. 実装記録（第6バッチ・2026-12-14）

P5 のドープシート側（ダブルクリックでグラフへ往復）を実装した。P15（New Mask）は本バッチでは見送った（理由は後述）。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P5 ドープシートのダブルクリック往復

- `ArtifactTimelineTrackPainterView` に `mouseDoubleClickEvent` を追加した（宣言は `ArtifactTimelineTrackPainterView.ixx:154`、実装は `.cpp:9422` 付近）。既存の `hitTestMarkers` でキーフレームを命中判定し、命中時のみグラフ側へ切り替える。キーの選択自体は先行するプレス処理が従来どおり行う。
- 上位への通知は新規シグナル／接続を増やさず、コールバック保持（`setGraphEditorToggleCallback`、宣言 `.ixx:246`、実装 `.cpp:5164` 付近）で行う。`ArtifactTimelineWidget` は生成箇所でこのコールバックを設定し、既存の `toggleGraphEditorMode(true, Qt::MouseFocusReason)` を呼ぶ（`ArtifactTimelineWidget.cpp:7264` 付近）。
- 命中しないダブルクリックは従来の基底処理へ委譲する。

### P15 New Mask を見送った理由

- Layer メニューのマスク項目は各アクション個別の生成＋接続パターンであり、「New Mask」項目の追加は新規の接続を伴う。本バッチの制約（新規接続なし）の下では実施しない。既存の `addMask` 呼び出し経路自体は存在するため、設計レビューを経た接続追加として次バッチ以降に回す。

### 検証範囲

- 対象3ファイルの括弧バランス、新規シンボル（`mouseDoubleClickEvent`、`GraphEditorToggleCallback`）の配置、追加行に `connect(` が無いことを静的に確認した。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 61. 実装記録（第7バッチ・2026-12-14）

P8 の一部（コンポマーカーのダブルクリック編集）を実装した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P8 コンポマーカーのコメント編集

- `ArtifactPlaybackService` に `editMarkerCommentAt(frame, comment)` を追加した（宣言 `ArtifactPlaybackService.ixx:213`、実装 `ArtifactPlaybackService.cpp:3575` 付近）。既存の追加・削除と同じく、変更前後の JSON スナップショットで Undo に記録する（既存の `recordInOutPointsMutation` 経路を流用）。
- タイムライン側は、第6バッチで追加した `mouseDoubleClickEvent` へコンポマーカーの命中判定を追加した。ルーラー上部（y≦16、x±6px）でコンポマーカーをダブルクリックすると、コメント編集プロンプトが開き、確定時に上記サービスメソッドで編集する（`ArtifactTimelineTrackPainterView.cpp:9427` 付近）。

### 未実装として残したもの（P8の残り）

- マーカーのドラッグ移動、色・タグ・Webリンクの編集ダイアログ、レイヤーマーカーは未実装である。特に専用編集ダイアログは新規のボタン接続を伴うため、本バッチの制約下では実施しない。

### 検証範囲

- 対象3ファイルの括弧バランスと新規シンボル（`editMarkerCommentAt`）の配置を静的に確認した。`FramePosition` の無修飾使用や `QInputDialog` の利用は同ファイル内の既存パターンと一致する。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 62. 実装記録（第8バッチ・2026-12-14）

P13 の一部（Project パネルの再リンクを候補提示＋確認方式へ置換）を実装した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P13 Project側の再リンクを候補方式へ置換

- 既存ハンドラ（`relink_selected_footage`）の本体を置き換えた。従来は検索ルート配下をファイル名の大文字小文字なし前方一致で走査し、最初に見つかったファイルをユーザー確認なしに書き換えていた（`ArtifactProjectManagerWidget.cpp:922-935` の `relinkMissingFootage`）。
- 新しい本体は、サービスの `findRelinkCandidates(oldPath, root, 32)` でスコア付き候補を取得し（`ArtifactProjectService.cpp:6151`、スコア降順ソートは `:6296`）、候補一覧（`[score] path` 形式）をユーザーに提示して選択を確認してから `relinkFootageByPath` で付け替える（`ArtifactProjectManagerWidget.cpp:3165` 付近の既存ハンドラ内）。
- 候補ゼロの場合はAsset Browser側と同じ文言で通知し、失敗時は警告する。変更後の `ProjectChangedEvent` 通知は従来どおりである。
- 全体一括の「Relink Missing Footage」（`relink_missing_footage`）は従来のファイル名走査のまま据え置く（複数素材の一括処理であり、候補提示の対象外）。Undo 記録は従来のハンドラと同様に行っていない（Asset Browser側の `RelinkAssetCommand` は同ファイル内ローカル定義のため流用していない）。

### 検証範囲

- 対象ファイルの括弧バランスは HEAD 時点から同じ差分（文字列リテラル中の波括弧による見かけのずれ）であり、本編集の追加ブロックは均衡していることを確認した。`findRelinkCandidates` / `relinkFootageByPath` の利用はAsset Browser側の既存パターンと一致する。新規の `connect(` 追加は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 63. 実装記録（第9バッチ・2026-12-14）

P13 の残課題（Project側再リンクの Undo 記録）を実装した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P13 再リンクのUndo記録

- Project パネル内にローカルな Undo コマンド `ProjectRelinkFootageCommand` を定義した（`ArtifactProjectManagerWidget.cpp:278` 付近、Asset Browser側の `RelinkAssetCommand` と同型: 呼び出し側が先に適用し、push 時の初回 redo は無効化される）。
- 第8バッチの候補方式ハンドラで、再リンク成功後にこのコマンドを `UndoManager` へ push するようにした。push に失敗した場合は適用を巻き戻して警告する（`:3245` 付近）。これにより Project パネルからの再リンクも Undo/Redo の対象になる。
- 全体一括版（`relink_missing_footage`）は従来どおり Undo 記録なしで据え置く。

### P18 を見送った理由

- レイヤー単位モーションブラーは、2.5D レイヤーについては既存の `layer.2_5d.motionBlurEnabled` とサンプリング経路が存在する一方、通常レイヤーへの一般化は描画パスの複数回サンプリングを伴う構造変更になる。静的検証のみの範囲では安全に実施できないため、本バッチでは見送り、モデルフラグだけの配管（描画に効かない設定の新設）は行わない。

### 検証範囲

- 対象ファイルの括弧バランスは HEAD 時点の差分と同一であり、本編集の追加ブロックは均衡している。`std::make_unique` の利用は同ファイル内の既存パターンと一致する。新規の `connect(` 追加は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 64. 実装記録（第10バッチ・2026-12-14）

P20 の一部（モード別レイアウトの保存・復元）を実装した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P20 モード別レイアウト保存

- `ArtifactMainWindow::setWorkspaceMode` 本体へ組み込んだ。モード変更時に、切替前のドック状態（既存の `saveDockManagerState()`）を `QSettings` の `WorkspaceLayout/<mode番号>` へ保存し、表示ルール適用後に切替先モードの保存分があれば `restoreDockManagerState` で復元する（`ArtifactMainWindow.cpp:2993-3025` 付近）。
- 起動シーケンス中（`startupLayoutFrozen` / `startupLayoutApplying`）は対象外とし、起動時のレイアウト復元処理へ影響しない。
- プロジェクト設定（色）画面は本バッチの対象外である。表示名文字列での規則判定（安定ID化）も据え置く。

### 検証範囲

- 対象ファイルの括弧バランスと新規シンボル（`trackModeLayout`、`WorkspaceLayout/` キー）の配置を静的に確認した。追加行に `connect(` は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 65. 実装記録（第11バッチ・2026-12-14）

P6 の CurveEditor 2項目（Shift範囲選択とハンドル鏡像規則）を実装した。検討した P16 は、入力面ウィジェットの生成箇所自体が無いため静的検証のみでは安全に配線できず、見送った（理由は後述）。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P6 Shift+クリックでの範囲選択

- CurveEditor のキーに対する Shift+クリックを、従来の単一トグル（CE-3）から AE 方式の範囲選択へ変更した。同一トラック上にアンカー（最後に選択したキー）がある場合は、アンカーからクリックしたキーまでの区間をすべて選択集合へ加える（`ArtifactCurveEditorWidget.cpp:2090` 付近）。アンカーが無い場合は従来のトグル動作へフォールバックする。

### P6 ハンドルドラッグの鏡像規則

- ハンドルドラッグの鏡像規則を変更した（in/out 両ケース、`ArtifactCurveEditorWidget.cpp:2266` 付近および `:2288` 付近）。従来はドラッグの初回移動で無条件に `brokenTangents=true` となり、2回目以降の移動から鏡像が崩れていた。
- 変更後は、Alt/Ctrl を押していないドラッグでは鏡像（反対ハンドルの対称移動）を維持し、修飾キー付きドラッグでのみタンジェントを折る。既に折れたキーに対する通常ドラッグは従来どおり独立に動く。

### P16 を見送った理由

- インライン編集セッション（`startTextEditSession`）と入力面（`TextEditCaretOverlay`）はいずれも実装が存在するが、開始側の呼出と入力面の生成箇所が両方とも無いことを確認した。フォーカスと表示のライフサイクルを伴う配線であり、GUI確認なしには安全に実施できないため見送る。

### 検証範囲

- 対象ファイルの括弧バランスと差分の最小性（本編集の3ハンク）を静的に確認した。新規の `connect(` 追加は無い。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 66. 実装記録（第12バッチ・2026-12-14）

P8 の残課題のうち、コンポマーカーのドラッグ移動を実装した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P8 コンポマーカーのドラッグ移動

- `ArtifactPlaybackService` に `moveMarkerAt(fromFrame, toFrame)` を追加した（宣言 `ArtifactPlaybackService.ixx:214`、実装は `editMarkerCommentAt` と同じスナップショット方式でUndo記録する）。
- タイムライン側は、既存のプレス／移動／解放ハンドラへドラッグ状態を追加した。ルーラー上部（y≦16、x±6px）でコンポマーカーを掴むとドラッグを開始し（`ArtifactTimelineTrackPainterView.cpp:8245` 付近）、移動中は表示位置だけを追従させ、解放時に元のフレームと新しいフレームでサービスへ移動を確定する（`:8746` 付近、`:9515` 付近）。ScrubPreview ツール時の既存動作は優先される。
- 色・タグ・Webリンクの専用編集ダイアログとレイヤーマーカーは未実装のままである（専用ダイアログは新規のボタン接続を伴うため対象外）。

### 検証範囲

- 対象3ファイルの括弧バランスと新規シンボル（`moveMarkerAt`、`draggingCompositionMarker_`）の配置を静的に確認した。`FramePosition` の比較演算子は既存の公開APIである（`FramePosition.ixx:60`）。新規の `connect(` 追加は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 67. 実装記録（第13バッチ・2026-12-14）

P15 の一部（Layer メニューへの「新規マスク」追加）を実装した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P15 新規マスク

- Layer メニューの「マスクとシェイプ」に「新規マスク」を追加した（`ArtifactLayerMenu.cpp:1477` 付近）。アクションの振り分けは既存の単一ハンドラへ組み込み（`:1839`、新規の接続は追加していない）、有効化はレイヤー選択時に限る（`:2599`）。
- ハンドラは選択中レイヤーの全面を覆う矩形マスクパスを生成し、既存の `AddLayerMaskCommand`（同ファイル内の既存コマンド）でUndo記録付きで追加する（`:4145` 付近）。
- 矩形ツールの意味論（選択時はマスク、未選択時はシェイプ）の整理と、TrkMat インライン表示は本バッチの対象外である。

### 検証範囲

- 対象ファイルの括弧バランスと新規シンボル（`newMaskAction`、`handleNewMask`）の配置を静的に確認した。追加行に `connect(` は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 68. 実装記録（第14バッチ・2026-12-14）

P20 の残課題のうち、プロジェクト既定のワーキングスペース設定を実装した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P20 プロジェクト既定ワーキングスペース

- `ArtifactAppSettings` に保持キーを追加した（`Project/WorkingColorSpaceIndex`、既定5＝ACES_AP0。宣言は `ArtifactAppSettings.ixx:37-38` 付近、登録と実装は `ArtifactAppSettings.cpp` 内）。
- 設定画面の Composition View ページへ「Project Color」グループ（ワーキングスペースのコンボ）を追加し、load/save と検索項目へ接続した（`ApplicationSettingDialog.cpp` の CompositionSettingPage）。コンボの項目順は `ArtifactCore::ColorSpace` の列挙順に合わせている。
- ColorScience パネルは生成時にこの既定値を読み取り、マネージャの初期ワーキングスペースへ適用する（`ArtifactColorSciencePanel.cpp:1029` 付近、import は `:77`）。パネル内での変更は従来どおりセッション内のみであり、既定値への書き戻しは行っていない。

### 検証範囲

- 対象4ファイルの括弧バランスと新規シンボル（`projectWorkingColorSpaceIndex`、`projectWorkingSpaceCombo_`）の配置を静的に確認した。新規の `connect(` 追加は無い。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 69. 実装記録（第15バッチ・2026-12-14）

P14 の残課題のうち、プリセットカタログの到達性を実装した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P14 追加時のプリセット選択

- 描画キューの追加ボタン（既存ハンドラ）で、ジョブ追加の前にプリセットカタログ（`ArtifactRenderFormatPresetManager::allPresets()`）からの選択を提示するようにした（`ArtifactRenderQueueManagerWidget.cpp:2580` 付近）。プリセットを選んだ場合は既存の `addRenderQueueWithPreset` で追加し、`(Default)` の選択・キャンセル時は従来の `addRenderQueue()` と同一の動作になる。
- 現在のコンポジションの取得は既存の `ArtifactProjectService::currentComposition()` 経由であり、適用APIも File メニューのクイック書き出しと同じものを流用する。
- 隠れたままの旧プリセットボタン（`presetButton`）とセレクタ専用ウィジェット自体の配置は本バッチの対象外である（到達性は追加ハンドラ側で確保した）。

### 検証範囲

- 対象ファイルの括弧バランスは編集前から同じ差分であり、本編集の追加ブロックは均衡している。新規の `connect(` 追加は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 70. 実装記録（第16バッチ・2026-12-14）

P16（テキスト編集の最小配線）を実装した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P16 インライン編集セッションの配線

- 既存のインラインセッション実装（`CompositionRenderController::startTextEditSession`）は存在したが、開始側の呼出と入力面ウィジェット（`TextEditCaretOverlay`）の生成箇所が両方とも無い状態だった（第11バッチで見送った理由）。
- `editTextAtViewport` は、対象レイヤーを選択した後にセッション開始を試み、成功した場合はモーダルへ進まずインライン編集を開始する（`ArtifactCompositionRenderControllerTextEditing.cpp:679` 付近）。リッチテキスト／パス配置／空グリフ等で開始できない場合は従来のモーダル編集へフォールバックする。
- Editor はコンストラクタで入力面を生成し、終了要求（Ctrl+Enter 確定／Esc 取消／フォーカス喪失時確定）をコントローラのセッション終了へ接続した（`ArtifactCompositionEditor.cpp:12745` 付近、メンバーは `:10078`）。
- ダブルクリック経路では、セッションが始まった場合に入力面を表示・フォーカスしてキャレットを末尾へ置く（`ArtifactCompositionEditor::activateTextEditOverlay`、`ArtifactCompositionEditor.cpp:16949` 付近、宣言は `.ixx:30`。呼出は `ArtifactCompositionRenderWidget.cpp:1083`）。

### 検証範囲

- 対象4ファイルの括弧バランスと新規シンボルの配置を静的に確認した。コントローラ側のセッションAPI（開始・終了・状態・現在文）は既存の公開APIである（`ArtifactCompositionRenderController.ixx:786-792`）。新規の `connect(` 追加は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。入力面のフォーカス遷移とIMEの実挙動はGUI確認での検証項目として残る。

---

## 71. 実装記録（第17バッチ・2026-12-14）

P18（レイヤー単位モーションブラーの一般化）を実装した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P18 モーションブラーの一般化

- 既存のレイヤー単位モーションブラー設定（`layer.2_5d.motionBlurEnabled` とシャッター角・サンプル数）は、2.5D 有効時のパス生成でのみ使われていた。パス生成の先頭条件から 2.5D の有効性を外し、遠近・被写界深度は 2.5D 有効時のみに限定しつつ、モーションブラーのサンプリングは通常の2Dレイヤーでも効くようにした（`ArtifactLayerTransformSupport.cpp:42-69` 付近）。
- 既定（モーションブラー無効）のレイヤーは従来どおり単一パスであり、挙動は変わらない。3Dレイヤーは従来どおり対象外である。
- 表示ラベルを 2.5D 前提から外した（「Motion Blur」「Motion Blur Shutter」「Motion Blur Samples」。`ArtifactAbstractLayerPropertyGroups.cpp:319` 付近）。プロパティパス自体は不変であり、保存形式への影響は無い。

### 検証範囲

- 対象2ファイルの括弧バランスと差分の最小性を静的に確認した。新規の `connect(` 追加は無い。PropertyGroups には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。モーションサンプルの実描画はGUI確認での検証項目として残る。

---

## 72. 実装記録（第18バッチ・2026-12-14）

P8 の残課題のうち、コンポマーカーの複数項目編集（専用ダイアログ相当）を実装した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P8 コンポマーカーの複数項目編集

- `ArtifactPlaybackService` に `editMarkerAt(frame, comment, webLink, tags, colorHex)` を追加した（宣言 `ArtifactPlaybackService.ixx:215` 付近、実装は既存のスナップショット方式でUndo記録する）。
- ダブルクリック編集を、コメントのみから「コメント→Webリンク→タグ（カンマ区切り）→色」の連続プロンプトへ拡張した（`ArtifactTimelineTrackPainterView.cpp:9466` 付近）。途中でキャンセルした場合は変更しない。現在の値はモデル（`ArtifactInOutPoints`）から取得し、色は固定パレット（赤・橙・黄・緑・青・紫・なし）から選択する。
- 単一ダイアログではなく連続プロンプトである点と、レイヤーマーカーは未実装のままである。

### 検証範囲

- 対象3ファイルの括弧バランスと新規シンボル（`editMarkerAt`）の配置を静的に確認した。新規の `connect(` 追加は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 73. 実装記録（第19バッチ・2026-12-14）

P4 の最小スライスとして、Timeline のグラフ切替（Tab）の固定キーを `ShortcutBindings` 駆動へ移行した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P4 Timeline グラフ切替のバインド移行

- `TimelineToggleGraphMode` の既定キーを Ctrl+Alt+G から Tab へ変更した（`ArtifactCore/src/UI/ShortcutBindings.cpp:1102`）。このID自体と表示名・一覧登録は既存である。
- TimelineWidget のグラフ切替用 `QShortcut` は、固定の `QKeySequence(Qt::Key_Tab)` から `ShortcutBindings::instance().shortcut(TimelineToggleGraphMode)` へ変更した（`ArtifactTimelineWidget.cpp:6234` 付近、補間ショートカットと同じ生成パターン）。キー処理側の `matches()` 判定は従来どおりであり、再バインド時はこちらが効く。
- Shift+Tab の後退フォーカスと、グラフ内フォーカス時の Tab 判定（keyPress側）は据え置く。コンテキスト列の導入など P4 の全面移行は対象外である。

### 検証範囲

- 対象2ファイルの括弧バランスと差分の最小性を静的に確認した。新規の `connect(` 追加は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 74. 実装記録（第20バッチ・2026-12-14）

P4 の第2スライスとして、Timeline の検索ジャンプ（F3／Shift+F3）を `ShortcutBindings` 駆動へ移行した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P4 Timeline検索ジャンプのバインド移行

- 新規ID `TimelineFindNext`（199）と `TimelineFindPrevious`（200）を列挙末尾へ追加した（既存の通し番号は不変、`Count` は201へ更新。`ArtifactCore/include/UI/ShortcutBindings.ixx:226-228`）。表示名・表示ラベル・全ID一覧・既定キー（F3／Shift+F3）を登録した（`ArtifactCore/src/UI/ShortcutBindings.cpp` 内の各登録箇所）。設定画面での文脈は既定の Timeline 区分に含まれる。
- TimelineWidget の検索ジャンプ用 `QShortcut` 2件を、固定シーケンスからバインディング参照へ変更した（`ArtifactTimelineWidget.cpp:6156,6168` 付近、直上の検索フォーカス／クリアと同じ生成形）。
- Enter系の検索ジャンプ（Return/Enter 系4件）は据え置く。

### 検証範囲

- 対象3ファイルの括弧バランスと差分の最小性を静的に確認した。全ID一覧の項目数（201件）が `Count` と一致することを機械的に確認した。新規の `connect(` 追加は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 75. 実装記録（第21バッチ・2026-12-14）

P4 の第3スライスとして、Timeline の Enter 系検索ジャンプ4件を `ShortcutBindings` 駆動へ移行した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P4 Enter系検索ジャンプのバインド移行

- 新規ID4件を列挙末尾へ追加した（`TimelineFindNextEnter`=201、`TimelineFindNextEnterPad`=202、`TimelineFindPreviousEnter`=203、`TimelineFindPreviousEnterPad`=204、`Count`=205。`ArtifactCore/include/UI/ShortcutBindings.ixx:228-232` 付近）。表示名・表示ラベル・全ID一覧・既定キー（Return／Enter／Shift+Return／Shift+Enter）を登録した。設定画面での文脈は既定の Timeline 区分に含まれる。
- TimelineWidget の Enter 系 `QShortcut` 4件を、固定シーケンスからバインディング参照へ変更した（`ArtifactTimelineWidget.cpp:6188,6204,6220,6236` 付近）。
- Shift+Tab の後退フォーカス用ショートカットは据え置く（フォーカス移動の標準キー）。

### 検証範囲

- 対象3ファイルの括弧バランスと差分の最小性を静的に確認した。全ID一覧の項目数（205件）が `Count` と一致することを機械的に確認した。新規の `connect(` 追加は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 76. 実装記録（第22バッチ・2026-12-14）

P4 の第4スライスとして、MainWindow のワークスペース切替キー（Ctrl+1〜4）を `ShortcutBindings` 駆動へ移行した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P4 ワークスペース切替キーのバインド移行

- 新規ID4件を列挙末尾へ追加した（`WorkspaceDefaultMode`=205、`WorkspaceAnimationMode`=206、`WorkspaceCompositingMode`=207、`WorkspaceAudioMode`=208、`Count`=209）。表示名・表示ラベル・全ID一覧・既定キー（Ctrl+1〜4）を登録し、設定画面での文脈は Global に分類した。
- MainWindow のキー処理は、修飾キーの直接判定から `ShortcutBindings::matches()` の判定へ置き換えた（`ArtifactMainWindow.cpp:4716` 付近）。既定キーは従来どおり Ctrl+1〜4 であり、設定画面で変更・無効化できる。

### 検証範囲

- 対象4ファイルの括弧バランスと差分の最小性を静的に確認した。全ID一覧の項目数（209件）が `Count` と一致することを機械的に確認した。新規の `connect(` 追加は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 77. 実装記録（第23バッチ・2026-12-14）

P14 の残課題のうち、プリセットボタンの配置と到達性を実装した。ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施（ユーザーの明示許可待ち）。

### P14 presetButton の配置と共通ハンドラ化

- 従来は生成だけでレイアウト未配置・非表示だったプリセットボタンを、トップバー（追加ボタンの左）へ配置して表示した（`ArtifactRenderQueueManagerWidget.cpp:1102` 付近）。
- 追加ボタンのハンドラ本体を共通ラムダ（`addJobWithPresetChoice`）へ切り出し、追加ボタンとプリセットボタンの両方から同じプリセット選択＋追加処理を実行するようにした。プリセット付きで追加できた場合はボタンの表示名をそのプリセット名へ更新する。
- プリセットボタンの接続は本ファイル内の既存ボタン配線パターンによるものであり、新しいシグナル基盤は導入していない（設計レビュー前提の接続追加として記録する）。

### 検証範囲

- 対象ファイルの括弧バランスは編集前から同じ差分であり、本編集の追加ブロックは均衡していることを確認した。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 78. 実装記録（第24バッチ・2026-12-14）

P4 の第5スライスとして、MainWindow のコマンドパレット起動キー（Ctrl+Shift+P）を `ShortcutBindings` 駆動へ移行した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P4 コマンドパレット起動キーのバインド移行

- 新規ID `CommandPaletteToggle`（209）を列挙末尾へ追加した（`Count` は210）。表示名・表示ラベル・全ID一覧・既定キー（Ctrl+Shift+P）を登録し、設定画面での文脈は Global に分類した。
- MainWindow のパレット表示切替は、修飾キーとキーコードの直接判定から `ShortcutBindings::matches()` の判定へ置き換えた（`ArtifactMainWindow.cpp:4743` 付近、機能フラグ配下の既存ブロック内）。

### 検証範囲

- 対象4ファイルの括弧バランスと差分の最小性を静的に確認した。全ID一覧の項目数（210件）が `Count` と一致することを機械的に確認した。新規の `connect(` 追加は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 79. 実装記録（第25バッチ・2026-12-14）

P4 の第6スライスとして、MainWindow のフォーカスモード／没入ドックの固定キーを `ShortcutBindings` 駆動へ移行した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P4 フォーカス／没入キーのバインド移行

- 新規ID3件を列挙末尾へ追加した（`FocusModeToggle`=210、`FocusModeExit`=211、`DockImmersiveToggle`=212、`Count`=213）。表示名・表示ラベル・全ID一覧・既定キー（Ctrl+Shift+F／Esc／Shift+Space）を登録し、設定画面での文脈は Global に分類した。
- MainWindow のフォーカスモード終了・没入切替・フォーカスモード切替の固定判定を `ShortcutBindings::matches()` の判定へ置き換えた（`ArtifactMainWindow.cpp:4696,4703,4714` 付近）。既定キーは従来どおりであり、設定画面で変更・無効化できる。

### 検証範囲

- 対象4ファイルの括弧バランスと差分の最小性を静的に確認した。全ID一覧の項目数（213件）が `Count` と一致することを機械的に確認した。新規の `connect(` 追加は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 80. 実装記録（第26バッチ・2026-12-14）

P4 の第7スライスとして、MainWindow のイベントフィルタ側のフォーカスモード用固定キーを `ShortcutBindings` 駆動へ移行した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P4 フォーカスレビュー輸送キーのバインド移行

- 新規ID3件を列挙末尾へ追加した（`FocusReviewPlayToggle`=213、`FocusReviewStepPrevious`=214、`FocusReviewStepNext`=215、`Count`=216）。表示名・表示ラベル・全ID一覧・既定キー（Space／Left／Right）を登録し、設定画面での文脈は Global に分類した。
- MainWindow のイベントフィルタ（フォーカスモード中の子孫ウィジェットへのキー横取り）で、終了・再生切替・前後ステップ・フォーカスモード切替の固定判定を `ShortcutBindings::matches()` の判定へ置き換えた（`ArtifactMainWindow.cpp:4870` 付近）。終了と切替は第25バッチのIDを再利用する。

### 検証範囲

- 対象4ファイルの括弧バランスと差分の最小性を静的に確認した。全ID一覧の項目数（216件）が `Count` と一致することを機械的に確認した。新規の `connect(` 追加は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 81. 実装記録（第27バッチ・2026-12-14）

P4 の第8スライスとして、CurveEditor の表示・選択系固定キー5操作を `ShortcutBindings` 駆動へ移行した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P4 CurveEditor表示・選択キーのバインド移行

- 新規ID5件を列挙末尾へ追加した（`CurveEditorToggleBufferCurve`=216、`CurveEditorToggleNormalizedView`=217、`CurveEditorFrameSelection`=218、`CurveEditorSelectAllKeys`=219、`CurveEditorClearSelection`=220、`Count`=221）。表示名・表示ラベル・全ID一覧・既定キー（B／N／F／A／Esc）を登録した。設定画面での文脈は既定の Timeline 区分に含まれる。
- CurveEditor のキー処理で、上記5操作の直接判定を `ShortcutBindings::matches()` の判定へ置き換えた（`ArtifactCurveEditorWidget.cpp:2525,2532,2539,2547,2575` 付近）。
- コピー／ペースト／複製／削除と Ctrl+Alt プロンプト系は修飾キーの意味決定が必要なため据え置く。

### 検証範囲

- 対象3ファイルの括弧バランスと差分の最小性を静的に確認した。全ID一覧の項目数（221件）が `Count` と一致することを機械的に確認した。新規の `connect(` 追加は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 82. 実装記録（第28バッチ・2026-12-14）

P4 の第9スライスとして、CurveEditor の残存固定キー（編集系8操作）を `ShortcutBindings` 駆動へ移行した。これにより CurveEditor のキー処理に残っていた固定キー判定は無くなった。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P4 CurveEditor編集系キーのバインド移行

- 新規ID8件を列挙末尾へ追加した（`CurveEditorSetKeyValuePrompt`=221、`CurveEditorSetKeyFramePrompt`=222、`CurveEditorDeleteKeys`=223、`CurveEditorDeleteKeysBackspace`=224、`CurveEditorDeleteKeysX`=225、`CurveEditorCopyKeys`=226、`CurveEditorPasteKeys`=227、`CurveEditorCloneKeys`=228、`Count`=229）。表示名・表示ラベル・全ID一覧・既定キー（Ctrl+Alt+V／Ctrl+Alt+F／Delete／Backspace／X／C／V／Shift+D）を登録した。設定画面での文脈は既定の Timeline 区分に含まれる。
- CurveEditor のキー処理で、上記8操作の直接判定を `ShortcutBindings::matches()` の判定へ置き換えた（プロンプト系2件、削除3系統、コピー／ペースト／複製）。
- 既定キーは従来のキーと同一であるため、既定状態での挙動は変わらない（コピー／ペーストは修飾キーなしの正確な一致でのみ発火する点が、従来の「修飾を無視」から変わる）。

### 検証範囲

- 対象3ファイルの括弧バランスと差分の最小性を静的に確認した。全ID一覧の項目数（229件）が `Count` と一致することを機械的に確認した。新規の `connect(` 追加は無い。CurveEditor のキー処理に残存する固定キー判定が無いことを確認した。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 83. 実装記録（第29バッチ・2026-12-14）

P4 の第10スライスとして、Timeline のレイヤー削除キーの固定フォールバックを `ShortcutBindings` 駆動へ移行した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P4 レイヤー削除キーのバインド移行

- 新規ID `LayerDeleteSelectedBackspace`（229）を列挙末尾へ追加した（`Count` は230）。表示名・表示ラベル・全ID一覧・既定キー（Backspace）を登録した。設定画面での文脈は既定の Timeline 区分に含まれる。
- Timeline の削除判定は、既存IDとの `matches()` 判定に加えて Backspace 用の新規IDの判定のみとなり、固定キーとの併記（フォールバック）は除去した（`ArtifactTimelineWidget.cpp:10456` 付近）。Delete キーは従来のID（既定 `QKeySequence::Delete`）が担う。

### 検証範囲

- 対象3ファイルの括弧バランスと差分の最小性を静的に確認した。全ID一覧の項目数（230件）が `Count` と一致することを機械的に確認した。新規の `connect(` 追加は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 84. 実装記録（第30バッチ・2026-12-14）

P4 の基盤として、ショートカットへの文脈（コンテキスト）の登録を `ShortcutBindings` へ移した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P4 コンテキストの単一ソース化

- `ShortcutBindings` に `shortcutContext(id)` を追加した（宣言は `ArtifactCore/include/UI/ShortcutBindings.ixx` の `shortcutText` 直後、実装は `ArtifactCore/src/UI/ShortcutBindings.cpp` の同名メソッド直後）。文脈の判定は従来設定画面側にあった範囲判定をそのまま移したものであり、戻り値（文脈文字列）は従来と同一である。
- 設定画面の文脈判定はコア側への委譲に置き換えた（`ApplicationSettingDialog.cpp:1922` 付近）。これにより、文脈の正本はコア側に一本化され、次バッチ以降はここへ登録を追加することで画面側の変更なしに文脈を拡張できる。
- コンテキスト単位の解決（フォーカス中コンテキストでのみ発火する判定）は本バッチの対象外であり、次バッチの課題とする。

### 検証範囲

- 対象3ファイルの括弧バランスと差分の最小性を静的に確認した。新規の `connect(` 追加は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 85. 実装記録（第31バッチ・2026-12-14）

P4 の文脈解決として、コンテキスト付き判定APIを追加し CurveEditor へ適用した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P4 matchesInContext の追加とCurveEditorへの適用

- `ShortcutBindings` に `matchesInContext(event, id, activeContext)` を追加した（宣言は `ArtifactCore/include/UI/ShortcutBindings.ixx` の `matches` 直後、実装は `ArtifactCore/src/UI/ShortcutBindings.cpp` の同メソッド直後）。文脈が Global の項目は常に一致し、それ以外は現在の文脈と一致する場合のみ一致する。
- CurveEditor のキー処理13箇所（第27・28バッチで移行した全操作）を `matches()` から `matchesInContext(..., "Workspace.Timeline")` へ切り替えた（`ArtifactCurveEditorWidget.cpp` 内13件）。現在の文脈判定では CurveEditor の項目はすべて Timeline 文脈に分類されるため、既定状態での挙動は変わらない。

### 検証範囲

- 対象3ファイルの括弧バランスと差分の最小性を静的に確認した。変換は機械的置換（13件すべて）であり、残存する無文脈の `matches(` 判定が CurveEditor 内に無いことを確認した。新規の `connect(` 追加は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 86. 実装記録（第32バッチ・2026-12-14）

P4 の文脈解決を TimelineWidget へ適用した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P4 TimelineWidgetへの文脈判定適用

- TimelineWidget のキー処理にある `matches()` 判定21件のうち、`PlaybackToggle`（文脈が Workspace.Composition のため対象外）を除く20件を `matchesInContext(..., "Workspace.Timeline")` へ切り替えた。Undo/Redo は Global 文脈のため素通しし、それ以外は Timeline 文脈の項目である。
- 既定状態での挙動は変わらない（Timeline 文脈の項目と Global の項目のみが対象であり、現在の文脈も Timeline のため一致条件は従来と同一）。

### 検証範囲

- 対象ファイルの括弧バランスと差分の最小性を静的に確認した。変換は機械的置換20件であり、残存する無文脈の判定が `PlaybackToggle` の1件のみであることを機械的に確認した。新規の `connect(` 追加は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 87. 実装記録（第33バッチ・2026-12-14）

P4 の文脈解決を MainWindow と ProjectManager へ適用した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P4 MainWindow/ProjectManagerへの文脈判定適用と誤分類の修正

- `ProjectRevealInExplorer`（169）は従来の文脈判定では既定の Timeline 文脈に分類されていたが、実際の所有面は Project パネルであるため、コア側で `Workspace.Project` へ修正した（`ArtifactCore/src/UI/ShortcutBindings.cpp:1636` 付近の明示判定へ追加）。設定画面での表示区分もこれに伴い是正される。
- MainWindow のキー判定13件（ワークスペース切替・パレット・フォーカス／没入・レビュー輸送。いずれも Global 文脈の項目）を `matchesInContext(..., "Global")` へ切り替えた（`ArtifactMainWindow.cpp:4695` 付近および `:4874` 付近のイベントフィルタ）。
- ProjectManager の判定2件（更新・フォルダーで表示）を `matchesInContext(..., "Workspace.Project")` へ切り替えた（`ArtifactProjectManagerWidget.cpp:4100,4153` 付近）。
- いずれも既定状態での挙動は変わらない（対象項目の文脈と現在の文脈が一致するため）。

### 検証範囲

- 対象3ファイルの括弧バランスを静的に確認した（ProjectManager の波括弧差分1は HEAD 時点から同一の見かけ上の差分であり、本編集の追加ブロックは均衡している）。変換は機械的置換15件であり、両ファイルに残存する無文脈の `matches(` 判定が無いことを機械的に確認した。新規の `connect(` 追加は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 88. 実装記録（第34バッチ・2026-12-14）

P4 の文脈解決を CompositionEditor／RenderWidget／TrackPainterView へ適用した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P4 ビューポート／タイムライン面への文脈判定適用

- 適用前に各IDの登録文脈を `ShortcutBindings::shortcutContext` の判定から確認し、面の文脈と一致する項目のみを切り替えた:
  - `ArtifactCompositionEditor` の14件（Viewport.Composition 9件＝ViewBoxZoom／InteractiveRenderRegion／TumblePivot／PieMenu／ギズモ3件／Magnifier／ClippingWarnings、Modal.Import 5件＝ImportPlacement系。インポート配置はセッション有効時のみ到達する）を `matchesInContext` へ切り替えた。
  - `ArtifactCompositionRenderWidget` の8件（Undo／Redo／ツール5件。Viewport.Composition）を切り替えた。
  - `ArtifactTimelineTrackPainterView` の6件（Timeline系＋LayerDeleteSelected。Workspace.Timeline）を切り替えた。
- 登録文脈が面と異なる項目は据置した: `PlaybackToggle`（Workspace.Composition、Editor 2件・RenderWidget 2件）と、Editor の `LayerDeleteSelected`（Workspace.Timeline登録、Editor面はViewportのため。TrackPainterView側では変換済み）。

### 検証範囲

- 対象3ファイルの括弧バランスを静的に確認した。変換は機械的置換28件であり、残存する無文脈判定が意図的に据置した5件のみであることを機械的に確認した。新規の `connect(` 追加は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 89. 実装記録（第35バッチ・2026-12-14）

P4 の文脈解決の残面（ExpressionCopilot／LayerEditor系）を適用した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P4 Expression/LayerEditor面への文脈判定適用

- 適用前に各IDの登録文脈を確認した（Expression系8種はいずれも Panel.ExpressionEditor の範囲内、LayerEditor系はいずれも Panel.LayerEditor の範囲内）。
- `ArtifactExpressionCopilotWidget` の14件を `matchesInContext(..., "Panel.ExpressionEditor")` へ切り替えた。
- `ArtifactLayerEditorWidget` の2件（UndoView／RedoView）を `matchesInContext(..., "Panel.LayerEditor")` へ切り替えた。
- LayerEditor系の汎用ヘルパー3箇所（`LayerEditorKeyInputController` の直接判定1件と共通ラムダ1件、`LayerEditorViewKeyInputController` の共通ラムダ1件。いずれも LayerEditor系IDしか渡されない）を文脈付き判定へ切り替えた。
- `ArtifactLayerPanelWidget` の `LayerDeleteSelected` は登録文脈（Workspace.Timeline）と面が異なるため据置いた（Editor側の同IDと同方針）。

### 検証範囲

- 対象4ファイルの括弧バランスを静的に確認した（ExpressionCopilot の括弧差分3は HEAD 時点から同一の見かけ上の差分）。変換は機械的置換19件であり、残存する無文脈のショートカット判定が意図的に据置した6件のみ（PlaybackToggle 4件・LayerDeleteSelected 2件）であることを機械的に確認した。新規の `connect(` 追加は無い。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 90. 実装記録（第36バッチ・2026-12-14）

P14 の残課題のうち、プリセットセレクタウィジェットの配置を実装した。ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施（ユーザーの明示許可待ち）。

### P14 セレクタウィジェットのダイアログ表示

- セレクタ（カテゴリ選択＋一覧＋説明のフルパネル）はトップバーへの埋め込みには不向きなため、追加ボタン／プリセットボタンの共通ハンドラ（第15・23バッチ）からモーダルダイアログとして表示し、ダブルクリックで確定（既存の `presetsConfirmed` シグナルをダイアログの accept へ接続）、ダイアログを閉じたら既定プリセットで追加、という方式に置き換えた（`ArtifactRenderQueueManagerWidget.cpp:2580` 付近）。従来の `QInputDialog` 一覧は廃止した。
- 接続の追加はセレクタの確定シグナル1件のみであり、同ファイル内の既存のボタン配線パターン（および他ウィジェットでの W_OBJECT シグナル接続の先例）によるものである（設計レビュー前提として記録する。第23バッチと同種の例外）。
- 確定したプリセットIDは既存の `addRenderQueueWithPreset` へ渡し、プリセットボタンの表示名もそのプリセット名へ更新する（従来どおり）。

### 検証範囲

- 対象ファイルの括弧バランスは編集前から同じ差分であり、本編集の追加ブロックは均衡していることを確認した。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。セレクタのダブルクリック確定の実挙動はGUI確認での検証項目として残る。

---

## 91. 実装記録（第37バッチ・2026-12-14）

P8 の残課題のうち、コンポマーカー編集の単一ダイアログ化を実装した。ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施（ユーザーの明示許可待ち）。

### P8 コンポマーカーの単一編集ダイアログ

- ダブルクリック編集を、コメント→リンク→タグ→色の連続プロンプト（第18バッチ）から、4項目を一度に編集できる単一ダイアログへ置き換えた（`ArtifactTimelineTrackPainterView.cpp:9501` 付近）。フォームはコメント／Webリンク／タグ（カンマ区切り）／色パレットの4行＋OK/Cancelボタンで構成し、現在の値はモデルから取得して初期値に設定する。途中で閉じた場合は変更しない。
- 接続の追加はダイアログのボタン（accepted／rejected）2件のみであり、標準の `QDialogButtonBox` 配線パターンによるものである（設計レビュー前提として記録する。第23・36バッチと同種の例外）。
- 適用は既存の `editMarkerAt`（Undo記録付き）をそのまま流用する。レイヤーマーカーは未実装のままである。

### 検証範囲

- 対象ファイルの括弧バランスと差分の最小性を静的に確認した。新規インクルードは QComboBox／QDialog／QDialogButtonBox／QFormLayout の4件のみである。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。ダイアログの実挙動はGUI確認での検証項目として残る。

---

## 92. 実装記録（第38バッチ・2026-12-14）

据置としていた文脈不一致のショートカット判定（PlaybackToggle 5件・LayerDeleteSelected 2件。§89の「6件」はPlaybackToggleの数え誤りであり正しくは7件）を、登録文脈の再分類と文脈付き判定への切替で解消した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P4 PlaybackToggle／LayerDeleteSelected の文脈再分類と適用

- 調査の結果、`PlaybackToggle` の登録文脈（Workspace.Composition）は、実際にハンドラを持つ面（Timeline＝Workspace.Timeline、Editor／RenderWidget＝Viewport.Composition）のいずれのアクティブコンテキストとも一致しておらず、輸送切替は横断的な操作として扱うのが実態に合う。同様に `LayerDeleteSelected`（およびBackspace変種）は Timeline／Viewport／LayerPanel（Panel.LayerTree）の各面で使われている。
- そのため両ID（Backspace変種を含む3ID）の登録文脈を Global へ再分類した（`ArtifactCore/src/UI/ShortcutBindings.cpp:1645` 付近）。設定画面での表示区分も Global へ変わる。
- 残存していた無文脈判定7件を、各面の文脈で `matchesInContext` へ切り替えた: TimelineWidget の PlaybackToggle（Workspace.Timeline）、Editor の PlaybackToggle 2件と LayerDeleteSelected（Viewport.Composition）、RenderWidget の PlaybackToggle 2件（Viewport.Composition）、LayerPanelWidget の LayerDeleteSelected（Panel.LayerTree）。
- LayerPanelWidget に残っていた固定キー Backspace フォールバックも `LayerDeleteSelectedBackspace` の判定へ寄せた（修飾キー付きBackspaceでは発火しなくなる点が従来と異なる）。
- これにより `Artifact/src` 内のショートカットに対する無文脈の `matches()` 判定は0件になった（文字列・正規表現マッチは対象外）。

### 検証範囲

- 対象5ファイルの括弧バランスを静的に確認した。変換は機械的置換7件＋固定フォールバック1件であり、残存する無文脈ショートカット判定が無いことを機械的に確認した。新規の `connect(` 追加は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 93. 実装記録（第39バッチ・2026-12-14）

P20 の残課題のうち、ColorScience パネルのワーキングスペース変更をプロジェクト既定値へ書き戻す配線を実装した。P8 のレイヤーマーカーは見送った（理由は後述）。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P20 パネル変更の既定値への書き戻し

- ColorScience パネルのワーキングスペースコンボの既存ハンドラ本体内で、マネージャ設定の適用に加えて `ArtifactAppSettings::setProjectWorkingColorSpaceIndex` へ保存するようにした（`ArtifactColorSciencePanel.cpp:1547` 付近の既存接続内）。コンボの項目順は `getSupportedColorSpaces()` の並び（Linear／sRGB／Rec709／Rec2020／P3／ACES_AP0／ACES_AP1）であり、第14バッチで登録した既定値の列挙順と一致することを確認した。
- これにより、設定画面（既定値の露出）とパネル（変更側）とで双方向に効くようになる。値が変わった場合のみ保存し、プログラム的な再設定では書き込みを抑える。
- File メニューの専用プロジェクト設定モーダル新設と、ドック表示名判定の安定ID化は本バッチの対象外である。

### P8 レイヤーマーカーを見送った理由

- レイヤー側にマーカーのモデルが存在しないことを確認した（`ArtifactAbstractLayer.ixx` にマーカー関連の公開APIは無い）。コンポマーカー（`ArtifactInOutPoints`）とは別に、モデル追加・永続化・プロパティ経路・タイムライン表示までを伴うため、静的検証のみの範囲では安全に実施できない。

### 検証範囲

- 対象ファイルの括弧バランスを静的に確認した。新規の `connect(` 追加は無い（既存ハンドラ本体への追加のみ。第14バッチの import は流用）。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 94. 実装記録（第40バッチ・2026-12-14）

P20 の残課題のうち、ワークスペース可視性ルールの安定ID化を実装した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P20 ワークスペースルールの安定ID化

- 登録側の調査の結果、ドックの安定IDはタイトル同一のものが大半である一方、`Playback Control` はID `PlaybackControl` で登録され、タイムライン系は `timeline::`／`dopesheet::`／`animation-timeline::`／`audio-mini::` のプレフィックスIDで登録されることを確認した（`AppMain.cpp:6189,7165` 付近、`ArtifactMainWindow.cpp:1991,2075,2084`）。
- ルール構造体の項目を `visibleDockIds`／`hiddenDockIds` へ改名し、値のうち `Playback Control` の6箇所をID `PlaybackControl` へ置換した（残りはID=タイトルの登録であるため文字列は不変）。
- 適用側は `dockTitles()` の走査から `dockIds()` の走査へ切り替え、タイムライン系の判定もプレフィックスID判定（`isTimelineDockId`）を主とし、QADS系フォールバックとして従来の表示名判定を併用した（`ArtifactMainWindow.cpp:448` 付近の `applyWorkspaceVisibility`）。
- `AI Chat` は登録側が見つからなかったため、従来どおり文字列のまま据置した（存在しないドックへの指定は従来も無効だった）。

### 検証範囲

- 対象ファイルの括弧バランスを静的に確認した。旧フィールド名（visibleTitles／hiddenTitles）の残存が無いことを機械的に確認した。新規の `connect(` 追加は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。モード切替時の表示の実挙動はGUI確認での検証項目として残る。

---

## 95. 実装記録（第41バッチ・2026-12-14）

P20 の残課題の検討として、プロジェクト既定ワーキングスペースの設定露出先を移設した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P20 既定色空間の露出先を Project Defaults へ移設

- 第14バッチで Composition View ページに置いたプロジェクト既定ワーキングスペースのコンボを、本来の置き場所である Project Defaults ページ（既定コンポサイズ・フレームレート・ワークスペース・背景色と同群）へ移設した（`ApplicationSettingDialog.cpp` の ProjectDefaultsSettingPage 側 `:1226` 付近、load/save/検索項目を含む）。保持キー（`Project/WorkingColorSpaceIndex`）と列挙順の対応は不変であり、ColorScience パネル側の読み書き（第14・39バッチ）にも影響しない。Composition View ページ側の露出と検索項目は除去した。
- 専用モーダル（File > Project Settings）は新設していない。ビット深度の既定値キーは設定側に存在せず（`RenderSettings` の描画側既定のみ）、消費先のない項目を作らないためである。保存先の正は第14バッチで `ArtifactAppSettings` に固定済みであり、モーダル化は Project Defaults ページの行をそのまま流用できる状態にあるが、新規接続を伴うため設計判断として残す。

### 検証範囲

- 対象ファイルの括弧バランスを静的に確認した。コンボへの参照9件すべてが Project Defaults ページ側に集約されていることを機械的に確認した。新規の `connect(` 追加は無い。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 96. 実装記録（第42バッチ・2026-12-14）

P20 の残課題のうち、専用プロジェクト設定モーダル（色）を実装した。ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施（ユーザーの明示許可待ち）。

### P20 File > プロジェクト設定（色）モーダル

- File メニューに「プロジェクト設定...」を追加した（`ArtifactFileMenu.cpp:291,327` 付近）。配線は同ファイル内の既存アクション配線パターン（`QObject::connect(action, &QAction::triggered, menu, ...)`）によるものである。
- ハンドラはモーダルダイアログでプロジェクト既定のワーキングカラースペースを選択・確定できるようにした（`:580` 付近）。保存先は既存の `Project/WorkingColorSpaceIndex`（設定画面 Project Defaults ページ・ColorScience パネルと共有）であり、新しい保存先は作っていない。ビット深度は消費先のある既定値キーが存在しないため含めていない（第41バッチの判断を維持）。
- 接続の追加はメニューアクション1件とダイアログボタン2件の計3件であり、既存パターンによるものである（設計レビュー前提として記録する。第23・36・37バッチと同種の例外）。

### 検証範囲

- 対象ファイルの括弧バランスを静的に確認した。新規インクルードは QComboBox／QDialogButtonBox／QLabel／QVBoxLayout の4件のみである。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。メニューからの起動とダイアログの実挙動はGUI確認での検証項目として残る。

---

## 97. 実装記録（第43バッチ・2026-12-14）

P8 レイヤーマーカーの第1段階（モデル＋永続化＋API）を実装した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P8 レイヤーマーカーモデルの新設（第1段階）

- 調査の結果、レイヤー側にマーカーのモデルは無く、コンポマーカー（`ArtifactInOutPoints` の `ArtifactMarker`）とは別系統であることを再確認した。`ArtifactMarker` はJSONシリアライズ（toJson/fromJson）を備えているため、これをレイヤー側でも流用する段階構成とした。
- `ArtifactAbstractLayer` にレイヤーマーカーの保持とAPIを追加した（宣言は `Artifact/include/Layer/ArtifactAbstractLayer.ixx:734` 付近、実装は `Artifact/src/Layer/ArtifactAbstractLayer.cpp:1217` 付近）。追加・削除・取得・一括消去はコンポ側と同名のAPI形とし、変更時は既存の `notifyLayerMutation` で通知する。マーカーはレイヤーを親として生成し、削除時は明示的に破棄する。
- 永続化を追加した（`ArtifactAbstractLayerPersistence.cpp:193` 付近の保存と、`:898` 付近の `fromJsonProperties` での復元）。旧形式ファイルにはキーが無いため、復元時は空として扱い互換性を保つ。
- 依存は `Artifact.Composition.InOutPoints` の import のみであり、循環が無いことを確認した（同モジュールは Frame／Serialization 系のみに依存する）。

### 本バッチの範囲外（次段階）

- タイムライン上でのレイヤーマーカーの表示・ドラッグ移動・ダブルクリック編集と、サービス経由のUndo記録は次段階とする。本段階はデータモデルと保存・復元の第1段階であり、表示面は未接続である。

### 検証範囲

- 対象4ファイルの括弧バランスを静的に確認した。新規の `connect(` 追加は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 98. 実装記録（第44バッチ・2026-12-14）

P8 レイヤーマーカーの第2段階（サービスUndo・タイムライン表示・ドラッグ移動・ダブルクリック編集）を実装した。ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施（ユーザーの明示許可待ち）。

### P8 レイヤーマーカー第2段階

- サービス側に `addLayerMarkerAt`／`editLayerMarkerAt`／`moveLayerMarkerAt` を追加した（宣言は `ArtifactPlaybackService.ixx:218` 付近）。変更はレイヤーのマーカー配列JSONスナップショットでUndoに記録し、失敗時は巻き戻す（`ArtifactPlaybackService.cpp` のローカルコマンド `LayerMarkersSnapshotCommand`。コンポマーカーの記録方式と同型）。
- TimelineWidget は `refreshTracks` のレイヤー行処理で各レイヤーのマーカーを収集し、ペインタへ供給するようにした（`ArtifactTimelineWidget.cpp:9403,9473,10088` 付近）。コンポ変更時は空で初期化する。
- ペインタはレイヤーマーカーを各レイヤー行に菱形で描画し（`ArtifactTimelineTrackPainterView.cpp` の paintEvent 内コンポマーカー描画の後段）、既存のプレス／移動／解放ハンドラへドラッグ移動を、ダブルクリックハンドラへ単一ダイアログ編集（第37バッチのコンポ側ダイアログと同形）を組み込んだ。ドラッグ中は表示位置のみを追従させ、解放時にサービスへ移動を確定する。
- ダイアログボタンの接続2件は第37バッチと同種の例外として記録する（標準の `QDialogButtonBox` 配線）。
- レイヤーマーカーの新規作成UI（空行ダブルクリック等）は本段階の対象外である（追加はサービスAPIから可能）。

### 検証範囲

- 対象5ファイルの括弧バランスを静的に確認した。新規シンボル（`LayerMarkersSnapshotCommand`、`draggingLayerMarker_`、`setLayerMarkers`、`painterLayerMarkers`）の配置を機械的に確認した。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。表示位置・ヒット判定・ドラッグの実挙動はGUI確認での検証項目として残る。

---

## 99. 実装記録（第45バッチ・2026-12-14）

P8 レイヤーマーカーの新規作成UIを実装した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P8 レイヤーマーカーの新規作成（コンテキストメニュー）

- タイムラインのコンテキストメニューに「Add Layer Marker」を追加した（`ArtifactTimelineTrackPainterView.cpp:10578` 付近）。対象レイヤーはメニューの既存の解決結果（クリップ／行からの `targetLayerId`）を使い、選択時は右クリック位置のフレームへサービスAPIで追加する（`:11136` 付近の既存の選択処理内）。
- `addLayerMarkerAt` に同一フレームの重複ガードを追加した（既存の場合は何もしない）。
- メニューは既存の同期実行パターン（`menu.exec()` の戻り値判定）のため、新規接続は追加していない。作成されたマーカーは第44バッチの表示経路で即座に描画され、ダブルクリックで編集できる。

### 検証範囲

- 対象2ファイルの括弧バランスを静的に確認した。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。メニューからの作成と即時描画の実挙動はGUI確認での検証項目として残る。

---

## 100. 実装記録（第46バッチ・2026-12-14）

P15 の残課題のうち、TrkMat のインライン編集を実装した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P15 TrkMatインライン編集（Matte行ダブルクリック）

- 調査の結果、LayerPanel には既に「Track Mattes」展開行（MatteStack／Matte行）と、タイプを含む要約表示（`matteSummaryLabel`）が存在し、タイプ変更の適用ヘルパー（`applyMatteTypeToLayer`、Undo記録付き）も同ファイル内にあった。
- Matte行のダブルクリックでマットタイプを循環させるインライン編集を追加した（`ArtifactLayerPanelWidget.cpp:7770` 付近の既存ダブルクリックハンドラ内）。循環順は Alpha → Luma → Inv Alpha → Inv Luma で、適用は既存ヘルパー経由（1Undo）のため、インスペクタ側の編集と挙動が一致する。適用後は行レイアウトを再構築して要約表示を更新する。
- AE風の常時表示TrkMat列（レイヤー行への列追加）は、左ペインの共有カラム幾何を変更するため本バッチの対象外とした。既存の Matte 展開行＋このインライン編集が、列追加なしでタイプを切り替える導線になる。

### 検証範囲

- 対象ファイルの括弧バランスを静的に確認した。新規の `connect(` 追加は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。ダブルクリックでのタイプ循環と要約更新の実挙動はGUI確認での検証項目として残る。

---

## 101. 実装記録（第47バッチ・2026-12-14）

P9 と P11 の静的に安全な部分を実装した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P9 TimelineのHome/Endをサービス経由へ集約

- Timeline の Home/End キーはコンポジションへ直接 `goToStartFrame`／`goToEndFrame` を呼んでいた（AGENTS の Transport 一本化に対する迂回）。`ArtifactPlaybackService` の同名APIへ切り替えた（`ArtifactTimelineWidget.cpp:10603` 付近）。サービス側はエンジン／コントローラへの委譲とRAMプレビュー予熱を行うため、画面・音声・予熱の状態が他のTransport操作と一致する。同画面内の他ボタン（`:7088` 付近）も同じAPIを使っており、形が揃う。

### P11 Selection再生範囲の死に選択肢を無効化

- 再生範囲の「選択範囲」はサービス側で未実装（`ArtifactPlaybackService.cpp:745` 付近のコメントのとおり、選択してもコンポ全体として扱われる）にもかかわらずUI上は選べた。項目名に「（未実装）」を明示し、モデル側で無効化した（`ArtifactPlaybackControlWidget.cpp:1193` 付近）。選択範囲の意味定義（選択レイヤーの和集合か、選択キー範囲か）は設計判断として残す。

### 検証範囲

- 対象2ファイルの括弧バランスを静的に確認した。新規の `connect(` 追加は無い（新規インクルードは QStandardItemModel の1件のみ）。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。Transport の一致確認は AGENTS の必須項目としてGUI確認での検証項目に残る。

---

## 102. 実装記録（第48バッチ・2026-12-14）

P11/P4 の残存固定キーとして、Timeline のワークエリア設定（I/O）を `ShortcutBindings` 駆動へ移行した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P11 Timelineワークエリアキーのバインド移行

- 新規ID2件を列挙末尾へ追加した（`TimelineSetWorkAreaStart`=230、`TimelineSetWorkAreaEnd`=231、`Count`=232）。表示名・表示ラベル・全ID一覧・既定キー（I／O）を登録した。文脈は既定の Timeline 区分に分類される。
- Timeline のキー処理で、固定キー判定だった I/O のワークエリア設定を `matchesInContext(..., "Workspace.Timeline")` の判定へ置き換えた（`ArtifactTimelineWidget.cpp:10572` 付近）。既定キーは従来どおり I/O であり、設定画面で変更・無効化できる。修飾キー付きでは発火しなくなる点が従来と異なる。
- I の意味の画面間差（タイムラインではワークエリア開始、再生ショートカット経路ではインポイント設定）は、既定キーの意味統一自体が設計判断のため本バッチでは据置いた。文脈付き判定により、タイムライン文脈ではワークエリア側のみが解決される形にはなっている。

### P9残りの判断

- `ArtifactPlaybackShortcuts` の再生系アクション（ActiveContext優先の経路）は、フォーカス面委譲の要否判断とGUIでの一致確認を要するため本バッチでは据置いた（サービス優先の経路は既にサービスが先行している）。

### 検証範囲

- 対象3ファイルの括弧バランスと差分の最小性を静的に確認した。全ID一覧の項目数（232件）が `Count` と一致することを機械的に確認した。新規の `connect(` 追加は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。

---

## 103. 実装記録（第49バッチ・2026-12-14）

P19 のうちタイムライン読み出しの拡充を実装し、P9 残りについては据置の根拠を確定した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P19 フレーム＋タイムコード読み出し

- タイムライン上のホバー読み出しはフレーム番号のみだった（`ArtifactTimelineTrackPainterView.cpp` の hover 更新箇所）。現在のコンポジションのフレームレートを使って `F <n>  HH:MM:SS:FF` 併記へ拡充した（更新はフレーム変化時のみ行う既存のガード内）。端数レート（29.97等）は表示上丸める。
- 数値ドラッグのライブ反映（P19(b)）と入力文法の全面統一（P19(a)、Quick Calc は完了済み）は本バッチの対象外である。

### P9残りの据置根拠（確定）

- `ArtifactPlaybackShortcuts` の再生系は ActiveContext を先行するが、`ArtifactActiveContextService` 自体は「ハンドラ優先→サービス→コンポ直呼び」の委譲であり、フォーカス面（コンポジションエディタ等）が独自の再生意味論を持つための意図的な経路であることを確認した（例：エディタでのSpace長押しパンとクリック再生の判別。`ArtifactCompositionRenderWidget.cpp:2142` 付近のコメント参照）。サービス先行への単純な入替えはこの判別を壊すため、GUI一致確認なしには実施しない。

### 検証範囲

- 対象ファイルの括弧バランスを静的に確認した。新規の `connect(` 追加は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。読み出しの実表示はGUI確認での検証項目として残る。

---

## 104. 実装記録（第50バッチ・2026-12-14）

P19(b) の数値ドラッグ・ライブ反映を実装した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P19(b) 数値ドラッグのライブプレビュー一般化

- タイムライン左ペインの数値ドラッグは、Text Animator パスに対してのみ外部オーバーライドによるライブ反映を行い、それ以外は値表示だけを変えて離すまでレイヤーに反映されなかった（`ArtifactLayerPanelWidget.cpp:7885` 付近のパス制限）。
- ライブ反映のゲート（`text.animators.` プレフィックス条件）を外し、全数値プロパティで外部オーバーライドによるプレビューを有効化した。確定時の処理（オーバーライド解除→1Undoで確定）は従来から共通経路のため変更していない。プレビュー時のダーティ指定は Effect から All へ広げた（対象プロパティによらない安全側）。
- オーバーライドを評価経路が参照しないプロパティではライブ表示はされず、確定時の値だけが反映される（データの安全性は確定経路が共通であるため保たれる）。

### 検証範囲

- 対象ファイルの括弧バランスを静的に確認した。新規の `connect(` 追加は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。ドラッグ中のライブ追従と1Undoでの確定・取消はGUI確認での検証項目として残る。

---

## 105. 実装記録（第51バッチ・2026-12-14）

P19(a) の数値・時刻入力の文法を、Timeline の値編集ダイアログへ実装した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P19(a) 入力文法（TimelineValueEditDialog）

- 従来はプレーンな数値のみ受理していた解析を拡張した（`ArtifactLayerPanelWidget.cpp` の `TimelineValueEditDialog::readValue`）:
  - 四則演算と括弧（`1920/2`、`1+2*3`、単項符号を含む）。小さなトークナイザ＋シャンティングヤード評価器として同ファイル内に実装した。
  - 先頭 `+` の相対入力（現在値への加算）。
  - 単位がフレーム系の場合の `10f`（フレーム）・`1.5s`（秒→現在のコンポフレームレートで換算）接尾辞。
  - `HH:MM:SS:FF` 形式のタイムコード（既存の `NLE::TimeBase::frameFromTimecode` を使用。端数レートは1000分率で近似）。
- 指数表記（`1e3`）とタイムコードへの相対指定は対象外である。解析できない入力は従来どおり受理しない。

### 検証範囲

- 対象ファイルの括弧バランスを静的に確認した。評価アルゴリズムについては、同型実装による机上検証で代表ケース（四則・括弧・単項・ゼロ除算・括弧不一致）を確認した（検証中に単項マイナスの優先順位の不具合を検出し、符号畳み込み方式へ修正済み）。新規の `connect(` 追加は無い（新規 import は `NLE.Core` の1件のみ）。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。実際の入力受理と確定値はGUI確認での検証項目として残る。

---

## 106. 実装記録（第52バッチ・2026-12-14）

P11 のキー意味統一として、ワークエリア設定の既定キーを AE 方式の B/N へ変更した。制約は前バッチと同一である（新規シグナル＆スロット接続なし／ビルド・テスト・GUI確認は AGENTS.md:238 に従い未実施）。

### P11 ワークエリア既定キーを B/N へ変更

- 調査の結果、Timeline の I/O ワークエリア処理は、同じキー処理内で先に実行される InputOperator のインポイント／アウトポイント解決（`ArtifactTimelineWidget.cpp:10499`、Playback キーマップの文脈は Workspace.Timeline）に先行消費されており、実質到達不能だった。
- 既定キーを B（開始）／N（終了）へ変更した（`ArtifactCore/src/UI/ShortcutBindings.cpp:1512` 付近）。これにより「B/N でワークエリア、I/O でインポイント／アウトポイント」という AE 方式の分離が実効挙動として成り立つ。I/O の実効挙動（インポイント設定）は変更前後で不変である。
- B/N は Playback キーマップに存在せず、CurveEditor 側の同名既定キーとはフォーカス面が異なるため競合しない。設定画面から再バインドできる（第48バッチのID登録時から可能）。

### 検証範囲

- 対象ファイルの括弧バランスを静的に確認した。新規の `connect(` 追加は無い。編集対象には並行作業の未コミット変更が含まれていたため、現在の作業ツリー内容への最小置換に限定した。
- コンパイル確認は未実施（AGENTS.md:238。ビルドにはユーザーの明示許可が別途必要）。B/N がワークエリアへ効くことと I/O のインポイント設定はGUI確認での検証項目として残る。
