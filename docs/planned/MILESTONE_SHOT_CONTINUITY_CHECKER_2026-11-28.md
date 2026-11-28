# MILESTONE: Shot Continuity（作品横断のスタイル一貫性チェック） (2026-11-28)

**最終更新:** 2026-11-28
**ステータス:** Not Started（設計のみ・2026-11-28 実コード照合済み）
**関連:** `docs/analysis/DCC_THIN_AREA_SURVEY_2026-11-18.md`, `docs/planned/MILESTONE_CAPTION_KARAOKE_LAYER_2026-11-28.md`, `docs/technical/LAYER_PROPERTY_PRIORITY_RULES.md`, `docs/WIDGET_MAP.md`

## 1. 目的

作品（Project）単位で**ショット＝コンポジション間の見た目の一貫性**を検査する。

現状 Quality チェックは 1 コンポジション単位、またはプロジェクト全体の「壊れ」中心で、**複数のショットを並べて見たとき、それぞれは正常でも作品としてズレている**ことを検出できない。揃えるべきもの（解像度・fps・背景色・フォント・タイトル位置・フェード時間など）のズレを、レポートと明示的な適用操作で扱う。

本 mile は「新しい QC サブシステム」ではなく、**既存 `ArtifactProjectHealthChecker` への検査追加**として成立させる（§3）。

## 2. 現状（2026-11-28 実コード照合で確定した事実）

### 2.1 既に存在するもの

**プロジェクト全体の品質チェックは既に実装済み。**

- `Artifact/include/Project/ArtifactProjectHealthChecker.ixx`
  - `struct HealthIssue { HealthIssueSeverity severity; QString message; QString targetName; QString category; }` — `category` は `"CircularReference"`, `"InvalidID"`, `"FrameRange"` 等の文字列
  - `struct ProjectHealthReport { bool isHealthy; QVector<HealthIssue> issues; }`
  - `struct AutoRepairOptions { repairFrameRanges; removeMissingAssets; normalizeCompositionRanges; removeBrokenReferences; }` / `AutoRepairResult { fixedCount; skippedCount; QVector<HealthIssue> appliedFixes; }`
  - `class ArtifactProjectHealthChecker`: `check()` / `checkAndRepair()` / `hasBlockingErrors()`
- 実検査 7 種（`Artifact/src/Project/ArtifactProjectHealthChecker.cpp`）:
  - `checkCircularReferences` `:91`（全コンポを DFS して閉路検出）
  - `checkDuplicateIDs` `:167`
  - `checkFrameRanges` `:204`
  - `checkBrokenReferences` `:235`
  - `checkNamingIssues` `:276`
  - `checkSpellingIssues` `:480`
  - `checkMissingAssets` `:611`
- 自動修復 3 種: `repairFrameRanges` `:723` / `repairMissingAssets` `:773` / `repairBrokenReferences` `:565`
- **全チェックとも `project->projectItems()` を走査して `ProjectItem` ツリーを降りる**（Folder → Composition の階層構造が存在する）
- 結果の表示先:
  - `Artifact/include/Widgets/ArtifactProblemViewWidget.ixx:16-40`（`loadDiagnostics` / `loadProjectHealth` / `onNavigateToProblem`）
  - `Artifact/include/Widgets/ArtifactProjectHealthDashboard.ixx` / `ArtifactProjectHealthSummary.ixx`
- 別の系統として検証ルール（`IValidationRule`）もあり、現状 3 種:
  - `Artifact/include/Diagnostics/AppValidationRules.ixx` の MissingFile / Performance / MatteReference
  - 登録は `Artifact/src/Service/ArtifactProjectService.cpp:490-492` と `Artifact/src/Project/ArtifactProjectManagerValidationRules.cpp:31-35` の 2 箇所
  - 診断は `ArtifactCore/include/Diagnostics/DiagnosticEngine.ixx`（`IValidationRule` `:19-32` / `ValidationRuleRegistry` `:37-50` / `DiagnosticEngine::validateAll` `:67`）

**比較対象になる値は既存の公開 API から取得可能。**

- コンポジション側: `Artifact/include/Composition/ArtifactAbstractComposition.ixx`
  - `setCompositionSize(const QSize&)` `:395` / `effectiveCompositionSize()` `:488`
  - `frameRate()` `:478` / `setFrameRate()` `:479`
  - `backgroundColor()` `:412` / `setBackGroundColor()` `:411`
  - `workAreaRange()` `:476`、`compositionName()` `:392`、`compositionNote()` `:393`
- レイヤー側: `Artifact/include/Layer/ArtifactAbstractLayer.ixx:823` `getProperty(const QString& name)` / `:821` `setLayerPropertyValue(path, value)`
- テキストスタイルの property path（`Artifact/src/Layer/ArtifactTextLayer.cpp`）:
  - アニメーション可能パス一覧 `:1607-1623`（`text.fontFamily` / `text.fontSize` / `text.fontWeight` / `text.bold` / `text.leading` / `text.alignment` / `text.color` / `text.strokeColor` / `text.strokeWidth` / `text.shadowColor` …）
  - 保存形式 `:2365-2442`（`obj["text.fontFamily"]` 等）、復元 `:2461-2500`
  - Property 定義 `:3687-3760`（`text.fontFamily` priority `-110`、`text.fontSize` `-100` 等）

**プロジェクトツリーに Folder がある。**

- `Artifact/include/Project/ArtifactProjectItems.ixx:49-53` `enum class eProjectItemType { Unknown, Folder, Composition, Footage, … }`
- `CompositionItem : ProjectItem`（`:126-130`）は `compositionId` のみ保持。`ProjectItem` 側が `name` / `children` を保持する。
- したがって「ショットグループ」は **Folder 1 個 = グループ**として表現できる（例: `OP` / `CM1` / `Product_A`）。

### 2.2 欠けているもの（本 mile の実装対象）

1. **作品横断の比較が 0 件。** 上記 7 チェックはいずれも「1 つの要素の妥当性」か「参照の整合」で、**2 つのコンポジションを比較する**処理は存在しない。`compareComposition` / `styleProfile` / `consistency` に相当する識別子は 0 件。
2. **比較対象の「スタイル情報」が定義されていない。** フォント・背景・タイトル位置などを 1 つの比較単位にまとめる概念が無い。
3. **参照（anchor）の指定が無い。** どのコンポを正とするかが決まっていない。
4. **不整合の適用（fix）が無い。** 既存の auto-repair は frame range / missing asset / broken reference の 3 種のみで、スタイル系の適用は無い。
5. **HealthIssue の `category` 体系に continuum 系が無い。** 既存 category は `"CircularReference"` / `"InvalidID"` / `"FrameRange"` 等。

## 3. 設計の分岐

| 軸 | 概要 | 利点 | 欠点 |
|---|---|---|---|
| **(A) `ArtifactProjectHealthChecker` に検査を追加**（推奨） | 既存の `check()` に `checkStyleConsistency` を追加し、`HealthIssue` の `category` に `"StyleContinuity"` を追加 | 検査 1 つ追加で済む。Folder 走査・Issue 構造・Problem View / Health Dashboard の表示経路が全部既存。既に 7 チェックが同じ方式で走査している以上、ここが自然 | HealthChecker は「壊れ」を検査する面であり、演出意図としての「意図的な差異」も Issues として見える。警告の粒度設計が要る |
| **(B) 専用の Continuity パネルを新設** | 独立した「Shot Board」を作り、比較表を常時表示 | 「改善提案」の面として成立し、HealthChecker の Errors/Warnings と混ざらない。複数バージョン（縦版/横版/市場別）を横に並べる用途に向く | 新規 UI 責務（`docs/WIDGET_MAP.md` 更新要）、比較ロジックの二重化リスク。HealthChecker と 2 系統の品質情報を管理することになる |

**推奨: (A) を Phase 1、(B) は需要が出た場合の Phase 5 相当。**

理由: (A) は「既に走査している場所へ 1 検査を足す」だけで、ProjectItem ツリー走査・Issue 集約・Problem View への反映を新規に作らずに済む。また (A) の内部データ（スタイル profile）が作れれば、将来 (B) を入れる場合も表示層が再利用できる。

### 3.1 比較単位のデータモデル（案）

```cpp
// 案: Artifact 側（親リポジトリ）。ArtifactCore / ArtifactWidgets は変更しない。
namespace Artifact {

// 1 コンポジションから抽出した比較用スナップショット。
struct ArtifactCompositionStyleProfile {
    CompositionID compositionId;
    QString compositionName;
    QString groupPath;              // Folder 階層（例: "CM1/OP"）
    QSize compositionSize;
    double frameRate = 0.0;
    FloatColor backgroundColor;
    QStringList fontFamilies;       // 使用されたフォントの集合（順序なし）
    QStringList textColors;         // 主要な文字色
    int textLayerCount = 0;
    // Phase 2 で追加: タイトル位置、末尾フェード時間、safe area…
};

// 比較結果。
struct ArtifactStyleContinuityIssue {
    enum class Kind : int {
        ResolutionMismatch = 0,
        FrameRateMismatch,
        BackgroundColorMismatch,
        FontFamilyMismatch,
        TextColorMismatch,
    };
    Kind kind = Kind::ResolutionMismatch;
    QString referenceCompositionName;
    QString targetCompositionName;
    QString referenceValue;
    QString targetValue;
};

}
```

- 値は**文字列化して比較する**（`HealthIssue` が文字列構造のため）。内部比較は型付きで行い、報告時だけ文字列化する。
- 色は表記ゆれを避けるため `FloatColor` のまま比較し、報告時に hex 化する。
- コンテナは AGENTS.md「独自コンテナ優先」に従い `ArtifactCore::ArtifactArray` / `NamedVector` を使用（`Artifact/include/Composition/ArtifactAbstractComposition.ixx:490` で既に `ArtifactCore::ArtifactArray<CompositionJoint>` を使っている前例あり）。

## 4. スコープ（Phase 計画）

| Phase | 内容 | 状態 | 主な対象 |
| --- | --- | --- | --- |
| P0 | 比較対象と参照規則の確定 | **要ユーザー判断** | §5 |
| P1 | スタイル profile の抽出（読み取り専用） | Not Started | `ArtifactProjectHealthChecker`（新ファイル or 同ファイル内関数）／`Artifact/include/Project/ArtifactProjectHealthChecker.ixx` |
| P2 | 比較と Issue 発行（`checkStyleConsistency`） | Not Started | 同上、`HealthIssue.category = "StyleContinuity"` |
| P3 | 表示（Problem View / Health Dashboard） | Not Started | `ArtifactProblemViewWidget` / `ArtifactProjectHealthDashboard`（既存 categoria表示経路へ追加） |
| P4 | 適用操作（不整合を正へ寄せる） | Not Started | `SetLayerPropertyValueCommand` / コンポ編集 command を **Undo 可能な 1 操作**で束ねる |
| P5 | 比較対象の拡張＋専用 Continuity ビュー | Not Started | タイトル位置・フェード時間・safe area・複数バージョンの並べ替え |

### P1 — スタイル profile の抽出

- 対象 API（既存のみ）:
  - コンポ: `effectiveCompositionSize()` / `frameRate()` / `backgroundColor()`
  - レイヤー: `layer->getProperty(path)` 経由で `text.fontFamily` / `text.fontSize` / `text.color` 等を読む
- **注意**: `getLayerPropertyGroups()` は property group を構築するため副作用とコストがある（`ArtifactAbstractLayer.ixx:824` に「登録済みプロパティのみを見る」API のコメントあり）。抽出は `getProperty` のみで行い、group 構築を避ける。
- フォールバック: 該当プロパティが無いレイヤー（Text 以外）は無視する。空 profile は比較対象外とする。

### P2 — 比較と Issue 発行

- `check()` に `checkStyleConsistency(project, report)` を追加（§2.1 の 7 チェックと同じ並びで追加）。
- 比較は **グループ（Folder）単位**に行う。比較対象は §5 の規則で決める。
- severity 案:
  - `ResolutionMismatch` / `FrameRateMismatch` → **Error**（作品として成立しない）
  - `BackgroundColorMismatch` / `FontFamilyMismatch` / `TextColorMismatch` → **Warning**（演出意図の可能性が高い）
- `HealthIssue.targetName` は差異のあった方のコンポ名、`message` は「参照: X / 対象: Y / 期待値 / 実測値」の 1 行。

### P3 — 表示

- `ArtifactProblemViewWidget::loadProjectHealth` へ `category == "StyleContinuity"` の項目が乗ることを既存経路で確認する。必要なら Dashboard 側にもカテゴリ別のグルーピングを追加。
- 「参照コンポへジャンプ」導線: `onNavigateToProblem` の既存挙動（`ArtifactProblemViewWidget.ixx:33`）に再利用。
- **i18n**: 新規 UI 文字列は `TranslationManager::instance().tr("health.style_continuity.*", fallback)` 形式で追加（`Artifact/translations/*.json`、11 ロケール）。`zh` / `zh-TW` の既存 1536 キー欠落を悪化させないよう、新キーは `en` / `ja` を正とする。

### P4 — 適用操作

- 既存の auto-repair は `AutoRepairOptions` のフラグで個別に無効化できる設計（`ArtifactProjectHealthChecker.ixx:33-36`）。スタイル適用は**既定 OFF** とし、明示指定時のみ。
- 適用は Undo 可能な 1 操作に束ねる:
  - レイヤー側: `SetLayerPropertyValueCommand`（`Artifact/include/Undo/UndoManager.ixx:709-738`）
  - 複数対象: `MacroUndoCommand`（`:1640-1660`）
- **副作用の大きい操作（解像度・fps 変更）は自動適用に含めない**。警告 → ユーザー明示操作のみ。

### P5 — 拡張

- 比較対象に追加: タイトルレイヤーのアンカー位置、末尾フェード時間、safe area の利用状態、フォントサイズ帯。
- 複数バージョン（縦版 / 横版 / 市場別）が混在するプロジェクトでは**バージョン単位にグループを分ける**運用を推奨（Folder の階層で表現）。
- 専用 Continuity ビュー（(B)）は、この段階の需要を見てから検討。

## 5. 参照（anchor）解決規則（要ユーザー判断）

「どのコンポを正とするか」で結果が変わるため、Phase 0 の判断点とする。

| 案 | 規則 | 利点 | 欠点 |
|---|---|---|---|
| **(a) グループ内の先頭** | Folder 内の先頭（プロジェクト順）コンポを比較基準にする | 追加の UI・保存が不要。自動検査として成立 | 先頭が正解とは限らない。意図的に先頭を変えると全チェックが反転する |
| **(b) ユーザー指定 anchor**（推奨） | `CompositionItem` に anchor フラグを持たせ、同一グループ内で 1 個だけ指定する | 意図が明示され、誤検出が少ない | anchor 指定 UI が必要。`CompositionItem`（`ArtifactProjectItems.ixx:126-130`）とプロジェクト保存への追記が要る |
| **(c) プロジェクト全体の既定スタイル** | Project 設定にスタイル基準を持たせ、全コンポ对它を照合 | 作品全体の企画レベルの基準 | 基準の編集 UI が必要で.heavy。段階導入としては重い |

**推奨: (b)**。ただし Phase 1 では (b) の実装前に (a) をフォールバックとして先用し、警告の粒度を観察してから anchor 指定を足す順序でもよい。**この判断は設計レビューで確定する**。

## 6. 受入条件

- 同一 Folder 内の 2 つのコンポで、解像度または fps を意図的に変えると、`StyleContinuity` カテゴリの Issue が生成される。
- 生成された Issue が Problem View の一覧に出る（`ArtifactProblemViewWidget`）。
- Issue からは参照コンポと対象コンポへジャンプできる。
- Issue 発行はプロジェクト読み込み時の自動検査と、明示的な再検査の両方で同じ結果になる（決定的）。
- Phase 4 の適用操作は 1 Undo で往復し、適用前の値へ完全に復元される。
- 差異のないプロジェクト（同一設定の合成複製）では誤検出（false positive）が出ない。
- 新規 signal／slot、QtCSS、`QImage` の本流化、`QPainter` 合成、`std::vector` 等の標準コンテナの新規採用を追加しない。
- `ArtifactCore` / `ArtifactWidgets` のソース変更を行わない。

## 7. リスクと未解決事項

| # | 項目 | 影響 | 対処 |
| --- | --- | --- | --- |
| R1 | anchor 未確定 | 検出結果が参照に強く依存 | §5 の推奨 (b)。Phase 0 で確定 |
| R2 | 誤検出（意図的な演出差を違反扱い） | 運用上の混乱 | severity を Error/Warning で分ける。Warning は「要確認」の提示に留める |
| R3 | バージョン混在プロジェクト | 大量誤検出 | Folder によるグループ分けを運用で分離する。Phase 5 の拡張 |
| R4 | HealthChecker と ValidationRules の二重系統 | 検査の散在 | 本 mile は HealthChecker 側に統一。ValidationRule 化は別 mile |
| R5 | `getProperty` の一致コスト | 巨大プロジェクトでの検査時間 | コールドパス（読み込み時・明示再検査）限定。ホットパスでは呼ばない |
| R6 | `CompositionItem` への anchor 追加 | プロジェクト保存形式の変更 | ProjectItem 側の JSON 追記で対応。保存往復の受入cession必须要 |
| R7 | 多言語 / 市場別 | フォント差を誤検出 | 比較はグループ内のみ。市場が分かれる場合は Folder を分ける運用 |
| R8 | `zh` / `zh-TW` 翻訳キー欠落 | 翻訳後退 | 新キーは `en` / `ja` のみ確定。既存ロケール整備は別 mile |

## 8. 検証状況

- 2026-11-28: 設計のみ。実コード照合（`ArtifactProjectHealthChecker` の 7 チェック＋自動修復 3 種、`HealthIssue` / `AutoRepairOptions` の構造、Problem View / Health Dashboard の表示経路、`eProjectItemType` の Folder / Composition、`ArtifactAbstractComposition` の寸法・fps・背景色 API、`ArtifactTextLayer` の `text.*` property path、`ValidationRule` 登録 2 箇所）を根拠に記述。
- **当初の想定を修正した点**: 「作品横断 QC は新規子系统」として立候補したが、**`ArtifactProjectHealthChecker` が既にプロジェクト全体の 7 チェックを実装済み**だったため、本 mile は新系統ではなく HealthChecker 拡張として設計し直した。
- **未実施**: ビルド、テスト、CMake 実行、module hygiene チェック、実機での検出動作確認。いずれも AGENTS.md によりユーザーの明示指示が必要。
- **未検証の前提**: `HealthIssue.category` 別の表示が Problem View / Dashboard で既にあるか（存在しなければ追加 UI が必要）、`getProperty` だけで sufficient なスタイル値が揃うか、`CompositionItem` への anchor 追加がプロジェクト保存へ安全に反映されるか。

## 9. 関連文書

- `docs/analysis/DCC_THIN_AREA_SURVEY_2026-11-18.md`（既存の「空白」候補整理。HealthChecker 系の位置づけ）
- `docs/planned/MILESTONE_CAPTION_KARAOKE_LAYER_2026-11-28.md`（同日に追加した字幕 mile。HealthChecker 拡張の別例として参照）
- `docs/WIDGET_MAP.md`（Problem View / Health Dashboard の責務境界）
- `docs/technical/LAYER_PROPERTY_PRIORITY_RULES.md`
- `Artifact/include/Project/ArtifactProjectHealthChecker.ixx` / `Artifact/src/Project/ArtifactProjectHealthChecker.cpp`
- `Artifact/include/Widgets/ArtifactProblemViewWidget.ixx` / `Artifact/include/Widgets/ArtifactProjectHealthDashboard.ixx`
- `Artifact/include/Project/ArtifactProjectItems.ixx` / `Artifact/include/Composition/ArtifactAbstractComposition.ixx`
