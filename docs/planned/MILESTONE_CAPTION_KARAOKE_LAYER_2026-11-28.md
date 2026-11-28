# MILESTONE: Caption / Karaoke Layer（字幕・Karaoke） (2026-11-28)

**最終更新:** 2026-11-28
**ステータス:** Not Started（設計のみ・2026-11-28 実コード照合で前提を修正済み）
**関連:** `docs/analysis/MINOR_FORMAT_IMPORT_EXPORT_AUDIT_2026-11-20.md`, `docs/planned/MILESTONE_TEXT_ANIMATOR_ADD_WORKFLOW_2026-09-21.md`, `docs/technical/HOT_PATH_RULES.md`, `docs/technical/LAYER_PROPERTY_PRIORITY_RULES.md`, `ArtifactCore/docs/MILESTONE_TEXT_SYSTEM_2026-03-12.md`

## 1. 目的

作品に**字幕**を載せ、**単語単位の追従（Karaoke）**まで表現できる制作機能を成立させる。

ただし 2026-11-28 の実コード照合で、**字幕の pipeline は既に相当実装済み**だった（本 mile の最大の学びは §2.1）。したがって本 mile の主題は「字幕を足す」ではなく、

- 既存の字幕 pipeline を**制作可能な品質**に整える（cue 単位の編集 UI、多言語、スタイル、書き出し）
- **単語単位のタイミング**という決定的に欠けているデータを導入して Karaoke を可能にする
- 字幕を**専用レイヤ種別**として昇格させるか、既存 Text レイヤ運用で十分かを根拠付きで決める

の 3 点である。

## 2. 現状（2026-11-28 実コード照合で確定した事実）

### 2.1 既に存在するもの（設計の前提を差し替える最重要事実）

**字幕の取込・書き出し UI が既に終了している。**

- `Artifact/src/Widgets/Render/ArtifactCompositionEditor.cpp:4243` にメニュー `"Import SRT/WebVTT as Text Keyframes..."`
  - フィルタ `:4251` `"Subtitles (*.srt *.vtt);;SubRip subtitles (*.srt);;WebVTT (*.vtt);;All Files (*.*)"`
  - 取り込み `:4270-4275`（`importWebVtt` / `importSrt`）
  - Text レイヤ生成 `:4283-4284`（`ArtifactTextLayerInitParams params(QStringLiteral("Imported Subtitles"));`）
  - cue ごとのキーフレーム書き込み `:4298-4304`（`text.value` に `InterpolationType::Constant`）
  - 末尾に消去キーフレーム `:4305-4309`
- `Artifact/src/Widgets/Render/ArtifactCompositionEditor.cpp:4316` に `"Export Selected Text Keyframes as SRT/WebVTT..."`
  - `sourceTextKeyframeFrames()` 読み `:4330` → `SubtitleCue` 組み立て `:4345-4359` → `exportWebVtt` / `exportSrt` `:4360-4364`

つまり **「SRT を読み → 字幕として合成 → SRT へ書き戻す」経路は既に動く**（ただし実機未確認。§6）。

**Core 側の字幕モデルと codec も既に存在。**

- `ArtifactCore/include/NLE/Core.ixx:147-155` `struct SubtitleCue`（`range` / `text` / `name` / `language` / `speaker` / `forced` / `closedCaption`）
- 同 `:225` `Sequence::subtitles`、`:454-457` `addSubtitle` / `updateSubtitle` / `removeSubtitle` / `clearSubtitles`
- 同 `:30-46` `TimeBase`（`timecodeString(frame)` / `frameFromTimecode()`、';' と ':' の両方を受け付ける）
- `ArtifactCore/include/NLE/OTIO.ixx:33-52` `importSrt` / `importWebVtt` / `exportSrt` / `exportWebVtt` / `importSrtFileIntoSequence` / `exportSrtFromSequence`（実装 `ArtifactCore/src/NLE/OTIO.cpp:676-860`、WebVTT は SRT に正規化してから委譲 `:763`）
- `enum class TrackKind` に `Subtitle`（`Core.ixx:74`）

**テキスト側の基盤。**

- `Artifact/include/Layer/ArtifactTextLayer.ixx:88-93` `setText` / `text()` / `setSourceTextAtFrame()` / `sourceTextAtFrame()` / `sourceTextKeyframeFrames()` / `hasSourceTextKeyframes()`
- 実装 `Artifact/src/Layer/ArtifactTextLayer.cpp:1664-1707`（`text.value` に Constant 補間でキーフレーム追加）
- Text Animator: `ArtifactCore/include/Text/TextAnimator.ixx` に `TextAnimatorEngine`（`:171-271`）、`RangeSelector`（`:60-72`）、`AnchorPointGrouping`（`:38-46`、**`Word` を含む**）、`SelectorUnits`（`:20-26`：Percentage / Index / Cluster / Line / Tag）、`AnimatorProperties`（`:128-158`）、`SelectorEvaluationContext`（`:79-91`）
- プロパティパス規約は `text.animators.<index>.<field>`（`ArtifactTextLayer.cpp:4094` / `:1426`、`ArtifactTextGizmo.cpp:41`）。`<group>.<prop>` ではない点に注意。
- 範囲指定での着色 primitive が既に存在: `ArtifactTextLayer::applyColorToSelectorRange(int charStart, int charEnd, const FloatRGBA&)`（`ArtifactTextLayer.ixx:207`）— ただし**静的な文字区間**であり、時刻駆動ではない。

**音声解析（Karaoke 側の材料）。**

- `Artifact/include/Audio/ArtifactAudioWaveform.ixx`: `AudioAnalyzer::computeBands`（`:149`）/ `computeLevel`（`:136`）/ `computeSpectrogram`（`:125`）、`AudioSyncTools::align`（`:224`）/ `detectBeats`（`:228`）/ `detectTempo`（`:231`）
- `ArtifactCore/include/Audio/LipSyncTrack.ixx:18-47`: 音素単位の `PhonemeEvent` 列（`intensity` / `confidence` / フォルマント）— **Karaoke の単語タイミングに最も近い既存構造**
- `Artifact/include/Layer/ArtifactAudioLayer.ixx:113-121`: `duration()` / `buildWaveformData()` / **`buildLipSyncTrack()`** / `applyLipSyncToSwitchLayer()`

**UI / 診断 / 翻訳の基盤。**

- 診断: `ArtifactCore/include/Diagnostics/DiagnosticEngine.ixx` に `IValidationRule`（`:19-32`）と `ValidationRuleRegistry`（`:37-50`）。実ルールは `Artifact/include/Diagnostics/AppValidationRules.ixx` の MissingFile / Performance / MatteReference の 3 種。登録は 2 箇所: `Artifact/src/Service/ArtifactProjectService.cpp:490-492` と `Artifact/src/Project/ArtifactProjectManagerValidationRules.cpp:31-35`。
- 問題一覧 UI: `Artifact/include/Widgets/ArtifactProblemViewWidget.ixx:16-40`（`loadDiagnostics` / `loadProjectHealth` / `onNavigateToProblem`）。
- 翻訳: `Artifact/translations/` に 11 ロケール（`ja` / `en` / `zh` / `zh-TW` / `ko` / `fr` / `de` / `es` / `pt` / `ru` / `ar`）。参照は `TranslationManager::instance().tr("section.key", fallback)`（`Artifact/include/Translation/TranslationManager.ixx:14-47`）。

### 2.2 欠けているもの（実装対象）

1. **Caption レイヤ種別が無い。** `enum class LayerType`（`Artifact/include/Layer/ArtifactAbstractLayer.ixx:195-230`、最大値は `MpmSand2D = 33`）に Caption / Subtitle が無い。工場の switch（`Artifact/src/Layer/ArtifactLayerFactory.cpp:90-305`）にも JSON の型エイリアス連鎖（`:424-600`）にも無い。default は `:303` で**未知型は黙って null レイヤ**になる。
2. **単語単位のタイミングモデルが無い。** `SelectorUnits` に `Word` が無い（`Word` は `AnchorPointGrouping` のピボット用途のみ）。`WordCue` / `WordTiming` に相当する型はリポジトリに存在しない。
3. **Karaoke のハイライト状態が無い。** `sung` / `activeWord` / `karaokeProgress` に相当する概念は無し。`applyColorToSelectorRange` は時刻駆動でない。
4. **音声→字幕の整列が無い。** `align` / `detectBeats` / `computeBands` は存在するが、字幕や単語タイミングへ対応づけるコードパスは無い。`LipSyncTrack` は Switch レイヤ専用（`ArtifactSwitchLayer.ixx:60`）。
5. **字幕の編集 UI が無い。** cue 一覧の編集パネル、字幕スタイルピッカー、字幕専用トラック行が無い。現状は Composition Editor のメニュー 2 個と汎用 Property Editor のみ。
6. **字幕用の検証ルールが無い。** cue 重なり・最小表示時間・画面外・単語タイミング欠落を検出するルールは無い。
7. **字幕 UI の翻訳キーが無い。** SRT 取込／書き出しのメニュー文字列（`ArtifactCompositionEditor.cpp:4243` / `:4316`）は**ハードコード英語**で、`TranslationManager` を経由していない。`caption.*` / `karaoke.*` キーも存在しない。
8. **字幕の書き出しが成果物と結び付いていない。** SRT/VTT 出力は明示メニュー操作のみ。Render Queue の成果物（burn-in 画像／動画 + sidecar SRT）としての出力は無い。
9. **可読性チェックが無い。** cue の最小継続時間、最小間隔、文字数/秒（CPS）制限を計算するコードは無い。

### 2.3 登録・保存・Undo の接続点（実装時に触る場所）

- 既存「新規 Text レイヤ」の流れ: `ArtifactCompositionEditor.cpp:4235-4242` → `ArtifactProjectService::addLayerToCurrentComposition` → `ArtifactProjectManager::addLayerToComposition`（`Artifact/src/Project/ArtifactProjectManager.cpp:1595-1607`）→ `ArtifactProject::createLayerAndAddToComposition`（`Artifact/src/Project/ArtifactProject.cpp:1679-1709`）→ `ArtifactAbstractComposition::Impl::appendLayerTop`（`Artifact/src/Composition/ArtifactAbstractComposition.cpp:2775-2834`）
- Undo: `AddLayerCommand`（`Artifact/include/Undo/UndoManager.ixx:510-512`、実装 `Artifact/src/Undo/UndoManager.cpp:2350/2532/2574`）、`SetLayerPropertyKeyframesCommand`（`:674-707`）、`MacroUndoCommand`（`:1640-1660`）
- 保存: レイヤ単位 `ArtifactAbstractLayer::toJson`（`Artifact/src/Layer/ArtifactAbstractLayerPersistence.cpp:159`）／読み込み dispatch `ArtifactLayerFactory.cpp:339`（数値 `type` が正準 `:411-423`）／`ArtifactLayerJsonFactory` フック（`:154`）／Composition 単位 `ArtifactAbstractComposition::toJson`（`Artifact/include/Composition/ArtifactAbstractComposition.ixx:614-615`）
- `GuideSemanticTag::CaptionBottom`（`Artifact/include/Layer/ArtifactAbstractLayer.ixx:287`）— 字幕配置用の意味ガイド枠が既に存在

## 3. 設計の分岐（要ユーザー判断）

字幕の実装軸は 2 つある。**ここが本 mile の最大の判断点**。

| 軸 | 概要 | 利点 | 欠点 |
|---|---|---|---|
| **(A) 既存 Text レイヤ運用を拡張** | 現状の「Text レイヤ + `text.value` キーフレーム」方式を正式に字幕仕様として整える。cue 編集 UI・スタイルプロパティ・単語タイミング sidecar・Karaoke 表現を Text レイヤ側に足す | 取込→合成→書き出しの経路が既に完成済み。レイヤー種別の追加（CMake 再スキャン）が不要。既存プロジェクトとの互換性問題なし | 字幕固有の扱い（safe area、max lines、背景ボックス、cue 単位スタイル）が Text レイヤの汎用プロパティに混ざる。AGENTS.md の「通常 Property Widget はレイヤー固有の主要項目を優先」方針との調整が必要 |
| **(B) 専用 `LayerType::Caption` を新設** | `SubtitleCue` を保持する専用レイヤ種別を新設し、cue 一覧の編集・スタイル・単語タイミングをこの型が持つ | 字幕の責務が型として明確。cue 単位スタイルや複数言語 track の表現が自然。`Sequence::subtitles`（NLE）との将来接続が素直 | 新規 module 登録 → `Artifact/CMakeLists.txt` 編集 → 全体再スキャン要因（AGENTS.md）。JSON 形式の新設と移行。既存 Text キーフレーム方式との二重表現問題 |

**推奨（暫定）: (A) を既定、(B) を長期形として明示する二段構え。**

理由: (A) は「既に動いている経路を壊さない」ため受入リスクが最も低く、(B) は cue 単位スタイルや多言語 track の必要が高まった段階で再検討できる。両者の中核データ（cue 列・単語タイミング・スタイル）は**どちらでも同じ構造**にしておき、あとから (A) → (B) の移行をデータ変換だけで済むようにする。**この判断は設計レビューで確定する**（AGENTS.md: 新規レイヤ種別の追加は設計レビューを経る）。

### 3.1 共通データモデル（(A)(B) 共通の核）

```cpp
// 案: Artifact 側（親リポジトリ）に置く。ArtifactCore / ArtifactWidgets は変更しない。
namespace Artifact {

// 字幕ソース。SRT / WebVTT ファイル、またはインライン cue 列。
struct ArtifactCaptionSource {
    enum class Kind : int { File = 0, InlineCues = 1 };
    Kind kind = Kind::File;
    QString path;
    ArtifactCore::NLE::TimeBase timeBase;
};

// 単語単位の追従タイミング。cueIndex / wordIndex で cue 列に対応づける。
struct ArtifactCaptionWordTiming {
    int cueIndex = 0;
    int wordIndex = 0;
    ArtifactCore::FramePosition start;
    ArtifactCore::FramePosition end;
    double confidence = 1.0;
};

}
```

- canonical は **Core の `SubtitleCue`**（既に存在、JSON 化も既存）。cue 列は `SubtitleCue` の列として保持し、Artifact 側は参照＋スタイルのみを持つ。
- 単語タイミングは **sidecar**（cue 配列 + word timing 配列）として持ち、cue 本体には混ぜない（cue の再取込で単語情報が失われないため）。
- 保持コンテナは AGENTS.md「独自コンテナ優先」に従い `NamedVector` 等の既存型を優先（`std::vector` の新規採用は避ける）。

## 4. スコープ（Phase 計画）

| Phase | 内容 | 状態 | 主な対象 |
| --- | --- | --- | --- |
| P0 | 字幕 spec の確定（分岐 (A)/(B) と §3.1 データモデル） | **要ユーザー判断** | 設計レビュー |
| P1 | 字幕スタイル（safe area / 背景 / max lines / 折返し / 行位置）の導入 | Not Started | Text レイヤ or Caption 型 / Property Widget |
| P2 | cue 編集 UI（cue 一覧・開始終了・言語・forced） | Not Started | 新規 dock or Property Widget（`docs/WIDGET_MAP.md` 更新が要る） |
| P3 | 単語タイミング sidecar と Karaoke 表現 | Not Started | §3.1 の型 + 評価（Text Animator の流用可否は §5 の判断事項） |
| P4 | 既存 SRT 取込／書き出し経路の整備（i18n・警告・cue 境界） | Not Started | `ArtifactCompositionEditor.cpp:4243-4371` |
| P5 | 字幕の書き出し（Render Queue で burn-in + sidecar SRT） | Not Started | Render Queue / 出力設定 |
| P6 | 字幕の検証ルール（cue 重なり・短すぎる cue・画面外・sidecar 不整合） | Not Started | `Artifact.Diagnostics.AppValidationRules` + 2 箇所の registerRule |

### P1 — スタイル

- 対象プロパティ: font family / size / weight、fill / stroke / outline / shadow、background box（不透明度・角丸）、alignment、line spacing、max lines、safe-area inset、vertical position、forced 表示。
- **AGENTS.md 整合**: 通常 Property Widget にはレイヤー固有の主要項目だけを出し、cue 一覧や補助設定は専用面（Components 相当の dock）に寄せる。
- 描画は既存テキスト描画経路（glyph 整形 → `ImageF32x4_RGBA`）を**呼び出して再利用**。`QPainter` による新規合成・`QImage` の本流化はしない（AGENTS.md）。
- 整形結果のフレーム跨ぎキャッシュが要る可能性（`docs/technical/HOT_PATH_RULES.md`）。P1 で実測してから P3 へ進む。

### P2 — cue 編集 UI

- cue 一覧（テキスト / 開始 / 終了 / 言語 / forced）をどこで編集するかを決める。Property Widget の property group では大量 cue 時に重いので、**専用の cue リスト UI**が妥当。`docs/WIDGET_MAP.md` に責務境界を追記する。
- 1 Undo で cue 編集が往復すること。差分ではなく **cue 列全体の snapshot** を持つ専用 command（Text Animator stack の snapshot 思想に揃える）。

### P3 — Karaoke（単語単位）

- sidecar の入力形式を 1 つに固定する: `cueIndex` / `wordIndex` / 開始終了フレーム / confidence。**生成側（ASR 等）は本 mile の scope 外**。手入力または外部ツール出力を想定。
- 表現の実装軸（要判断）:
  - (i) 字幕が word 単位の Text Layer 相当へ分解し、既存 Text Animator の per-glyph 評価器を使う
  - (ii) 字幕専用の per-word 評価器を別途持つ
  - (iii) 表現を色・背景・下線・スケールに限定して軽量に保つ
- `SelectorUnits` に `Word` が無い点（`TextAnimator.ixx:20-26`）は (i) の制約。`AnchorPointGrouping::Word`（`:41`）はピボット用途であり流用不可。
- 候補として、既存 `applyColorToSelectorRange`（`ArtifactTextLayer.ixx:207`）を時刻駆動に拡張する案もある（静的な文字区間 → 動的な範囲）。
- 音素レベルの手掛かりとして `LipSyncTrack`（`ArtifactCore/include/Audio/LipSyncTrack.ixx:18`）と `AudioAnalyzer::computeBands`（`ArtifactAudioWaveform.ixx:149`）がある。**両者は Core 側**であり、本 mile では import して読むだけにする（Core 変更はユーザー承認が要る）。

### P4 — 既存取込／書き出し経路の整備

- メニュー文字列が**ハードコード英語**（`ArtifactCompositionEditor.cpp:4243` / `:4316`）なので、`caption.*` キーとして `TranslationManager` 経由に寄せる。
- 取り込み時の警告（cue 順序の逆転、ゼロ長 cue、時間軸の不一致）を `warnings` として表示する。
- `AssetImporter::isSupported` と実取り込み経路の乖離（`docs/analysis/MINOR_FORMAT_IMPORT_EXPORT_AUDIT_2026-11-20.md:28`）は**本 mile の対象外**（字幕は専用取込 UI を通るため）。ただし `.srt` を Project へドロップした際の扱いは決定が必要。

### P5 — 書き出し

- burn-in: 字幕レイヤが有効な合成結果には既に字幕が含まれるため、追加の burn 経路は不要のはず。**要確認**。
- sidecar: 字幕 cue 列から `OtioAdapter::exportSrt` / `exportWebVtt` を使う。Render Queue の成果物として SRT を同時出力できるかは要設計。

### P6 — 検証ルール

- 既存 3 ルールに続けて `ArtifactCaptionRule` を追加し、登録は `Artifact/src/Service/ArtifactProjectService.cpp:490-492` と `Artifact/src/Project/ArtifactProjectManagerValidationRules.cpp:31-35` の 2 箇所。
- 検出対象: cue の重なり／接触、表示時間が短すぎる、画面外、sidecar の cueIndex 不整合、未使用の sidecar。
- 結果は `ArtifactProblemViewWidget::loadDiagnostics` へ流れる（既存経路）。

## 5. リスクと未解決事項

| # | 項目 | 影響 | 対処 |
| --- | --- | --- | --- |
| R1 | (A)/(B) の分岐未確定 | データモデルと UI の設計が転ぶ | §3 の推奨案を前提に、Phase 0 でユーザー承認を得る |
| R2 | 字幕整形の毎フレームコスト | ホットパスのアロケーション禁止に抵触 | 整形結果のフレーム跨ぎキャッシュ。P1 で計測してから P3 へ |
| R3 | CJK / 日本語の単語 segmentation | Karaoke の精度に直結 | P3 は cue 単位 pop を既定とし、単語境界は sidecar 前提。生成を後段に分離 |
| R4 | `ar`（RTL）の折返し・整列 | 字幕の可読性 | P1 の受入観点に含める（AGENTS.md のロケールマトリクス: ja / en / zh / zh-TW / ar） |
| R5 | 新規 `LayerType` を採る場合の CMake 登録 | 全体再スキャン要因 | 分岐 (B) を採る場合のみ発生。`Artifact/CMakeLists.txt` 編集はユーザー承認を条件とする |
| R6 | `zh` / `zh-TW` の既存キー欠落 1536 件 | 新キー追加が後退を誘発 | 新キーは `en` / `ja` を正として追加。既存ロケール整備は別 mile |
| R7 | `ArtifactCore` / `ArtifactWidgets` の変更 | 子リポジトリ運用ルール | 本 mile は Core 型を import して読むだけ。Core 変更が要る判断が出たら作業を止め承認を取る |
| R8 | 既存の「Text レイヤ方式」と専用型の二重表現 | 保存形式の混乱 | §3.1 の共通モデルを核にし、cue 列は canonical な `SubtitleCue` へ寄せる |

## 6. 検証状況

- 2026-11-28: 設計のみ。実コード照合（Core の `SubtitleCue` / `Sequence::subtitles` / `OtioAdapter` の SRT・WebVTT 実装、`ArtifactCompositionEditor` の既存 SRT 取込／書き出し UI、`LayerType` と工場 dispatch、`TextAnimator` の selector 一式、`AudioAnalyzer` / `LipSyncTrack`、診断の rule 登録 2 箇所、`TranslationManager`）を根拠に記述。
- **当初の想定を修正した点**: 「SRT 取り込みと Text キーフレーム化は未実装」が誤りで、**既に実装済み**。backlog 側の記述も本 mile の findings を反映して更新した。
- **未実施**: ビルド、テスト、CMake 実行、module hygiene チェック、実機での字幕取込〜書き出し確認、SRT→Text キーフレーム経路の実行確認。いずれも AGENTS.md によりユーザーの明示指示が必要。
- **未検証の前提**: `ArtifactCompositionEditor.cpp:4243-4371` の取込／書き出し経路が実機で破綻なく動くか、テキスト描画基盤を字幕で再利用できるか（glyph 整形・キャッシュの境界）、`QPainter` 回避が成立するか。

## 7. 関連文書

- `docs/analysis/MINOR_FORMAT_IMPORT_EXPORT_AUDIT_2026-11-20.md`（Core に SRT/WebVTT が既にある／取り込み経路の乖離／UI フィルタ重複）
- `docs/planned/MILESTONE_TEXT_ANIMATOR_ADD_WORKFLOW_2026-09-21.md`（per-glyph 評価・snapshot Undo の既存思想）
- `docs/technical/HOT_PATH_RULES.md`（字幕整形のキャッシュ方針）
- `docs/technical/LAYER_PROPERTY_PRIORITY_RULES.md`（通常 Property Widget に出してよい範囲）
- `docs/technical/GPU_TEXT_AND_SHAPE_RENDERING_REPORT_2026-04-19.md`（テキスト描画の GPU 化の現状）
- `docs/WIDGET_MAP.md`（cue 編集 UI を置く dock の責務境界）
- `ArtifactCore/include/NLE/Core.ixx` / `ArtifactCore/include/NLE/OTIO.ixx` / `ArtifactCore/include/Text/TextAnimator.ixx` / `ArtifactCore/include/Audio/LipSyncTrack.ixx`
