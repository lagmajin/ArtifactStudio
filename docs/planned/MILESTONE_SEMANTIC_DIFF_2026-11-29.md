# MILESTONE: Semantic Diff（2 つのコンポジションの構造・値の差分） (2026-11-29)

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・2026-11-29 実コード照合済み）
**関連:** `docs/planned/MILESTONE_SHOT_CONTINUITY_CHECKER_2026-11-28.md`, `docs/planned/MILESTONE_CAPTION_KARAOKE_LAYER_2026-11-28.md`, `docs/WIDGET_MAP.md`, `docs/technical/LAYER_PROPERTY_PRIORITY_RULES.md`

## 1. 目的

2 つのコンポジション（あるいは「今の状態 vs 保存済みのスナップショット」）を、**ピクセルではなく意味（構造・値・キー）**で突き合わせる。

用途:

- **クライアントレビュー**: 「先週の版から何が変わったか」を画像ではなく項目で提示する
- **バージョン管理**: 同一作品の前版と新版の差分を把握する
- **テンプレート派生**: マスターから派生したコンボで、片方だけ変更された項目を見つける

## 2. 現状（2026-11-29 実コード照合で確定した事実）

### 2.1 既に存在するもの

**画像（ピクセル）単位の比較は既に実装済み**

- `Artifact/include/Widgets/ArtifactSnapshotCompareWidget.ixx`
  - `loadSnapshots(const std::vector<QString>& snapshotNames)` / `setSnapshotA(const QString&)` / `setSnapshotB(const QString&)` / `onCompare()` / `onRestoreA()` / `onRestoreB()` / `onBranch()`
- つまり「スナップショットを 2 つ選んで比較・復元・分岐」する UI はある。**比較対象は画像**であり、レイヤー構成やプロパティ値の差分は出せない。

**依存グラフ可視化の先例**

- `Artifact/src/Widgets/ArtifactCompositionGraphWidget.cpp:722-760` — コンポ内の `ArtifactCompositionLayer` を走査して `sourceCompositionId()` を辿り、依存エッジを描画（ツールチップ付き）
- `Artifact/src/Service/ArtifactProjectService.cpp:3119-3168` — `addCompositionLayerToCurrentComposition()` が BFS で自己参照を検出

**比較に必要なデータの読み取り API**

- コンポ一覧: `Artifact/include/Composition/ArtifactCompositionManager.ixx` — `compositionCount()` `:27` / `compositionAt(index)` `:28` / `compositionById(id)` `:29` / `allCompositions()` `:30` / `allCompositionIds()` `:31`
- プロジェクト側: `ArtifactProject::projectItems()` / `findComposition(id)`（`Artifact/src/Project/ArtifactProjectHealthChecker.cpp:93-108` で使用例）
- コンポ内レイヤー: `Artifact/include/Composition/ArtifactAbstractComposition.ixx` — `allLayer()` `:617-618` / `allLayerRef()` `:647` / `layerById(id)` `:399`
- レイヤプロパティ: `Artifact/include/Layer/ArtifactAbstractLayer.ixx:823` `getProperty(name)` / `:821` `setLayerPropertyValue(path, value)`
- プロパティ定義と表示名: `getLayerPropertyGroups()`（各レイヤが実装）、`ArtifactTimelineKeyframeModel::displayLabelForPropertyPath()`（`Artifact/src/Widgets/Timeline/ArtifactTimelineKeyframeModel.cpp:201-205` 付近で `transform.rotation` → `"Transform / Rotation"` のように解決）
- キーフレーム: `AbstractProperty::getKeyFrames()` → `std::vector<KeyFrame>`（`ArtifactCore/include/Property/AbstractProperty.ixx:375`、構造は `:195-223`）、`interpolateValue(RationalTime)` `:379`
- 保存／復元: `Artifact/src/Layer/ArtifactAbstractLayerPersistence.cpp:159` `ArtifactAbstractLayer::toJson()`、`Artifact/src/Layer/ArtifactLayerFactory.cpp:339` `createArtifactLayerFromJson()`、Composition 単位は `ArtifactAbstractComposition::toJson()` / `fromJson()`（`ArtifactAbstractComposition.ixx:614-615`）

### 2.2 欠けているもの（本 mile の実装対象）

1. **意味単位の差分計算が 0 件。** `diffLayers` / `propertyDiff` / `compareCompositions` 相当の識別子は存在しない。
2. **差分モデルが無い。** 「追加／削除／値変更／キー変更／順序変更」を表す型が無い。
3. **差分 UI が無い。** `ArtifactSnapshotCompareWidget` はピクセル比較専用。**意味差分の表示面**は新規。
4. **差分適用（片側へ寄せる）操作が無い。** Snapshot には restore があるが、意味差分には無い。
5. **大量差分の見せ方が未定義。** 100 レイヤー × 20 プロパティの差分をどう見せるかが未設計。

## 3. 設計

### 3.1 差分モデル（案）

```cpp
// 案: Artifact 側（親リポジトリ）に置く。
namespace Artifact {

enum class ArtifactDiffKind : int {
    LayerAdded = 0,
    LayerRemoved,
    LayerReordered,
    PropertyChanged,
    PropertyRemoved,
    KeyframeChanged,      // キー列（時刻・値・補間）の差
    EffectStackChanged,   // Effect の追加・削除・順序
};

struct ArtifactDiffEntry {
    ArtifactDiffKind kind = ArtifactDiffKind::PropertyChanged;
    QString layerName;        // 空ならレイヤー自体
    QString layerId;
    QString propertyPath;     // "transform.position.x" 等
    QString displayLabel;     // "Transform / Position X"
    QString leftValue;        // A 側の値（文字列化）
    QString rightValue;       // B 側の値
    QString detail;           // キー差分の内訳など
};

struct ArtifactCompositionDiff {
    QString compositionIdA;
    QString compositionIdB;
    QString compositionNameA;
    QString compositionNameB;
    ArtifactCore::ArtifactArray<ArtifactDiffEntry> entries;
    int addedLayers = 0;
    int removedLayers = 0;
    int changedLayers = 0;
};

}
```

- 値の比較は**型付き**で行い（`QVariant` の型で比較）、`leftValue` / `rightValue` は表示用に文字列化する。
- 色・数値は浮動小数点の epsilon 比較（`std::abs(a-b) <= 1e-4`）を既定とし、厳密一致は設定で切り替え可能にする。
- `KeyframeChanged` の `detail` には「A: 3 キー / B: 5 キー」「補間が変わったフレーム: 12, 30」のように**差の要点だけ**を入れる（全キー列を出さない）。

### 3.2 比較対象

| 対象 | 比較方法 | 優先度 |
| --- | --- | --- |
| レイヤー集合 | 名前 or ID で突き合わせ（ID が変わっている場合は名前で） | 高 |
| レイヤー順序 | 順序的不同の有無 | 中 |
| 变换・スタイル系プロパティ | `getProperty(path)` の値を比較 | 高 |
| キーフレーム列 | `getKeyFrames()` の時刻・値・補間を比較 | 高 |
| Effect スタック | 効果 id・順序・enabled・mix を比較 | 中 |
| コンポ設定 | 解像度・fps・背景色 | 中 |
| マスク・マット | パス・モード | 低（Phase 3） |

### 3.3 差分 UI

- 新規ウィジェットを 1 つ作る（`Artifact/include/Widgets/ArtifactSemanticDiffWidget.ixx` 想定）。
- 責務境界: `docs/WIDGET_MAP.md` に追記（Snapshot Compare はピクセル比較、Semantic Diff は意味比較、と明記）。
- 表示は 3 ペイン:
  1. 左: 比較対象の選択（A: コンポ／スナップショット、B: コンポ／スナップショット）
  2. 中央: 差分ツリー（レイヤー → プロパティ → キー差分）
  3. 右: 選択項目の詳細（A 値 / B 値）
- 大量差分の見せ方:
  - フィルタ（種別・レイヤータイプ・差分が有るものだけ）
  - 「A に寄せる」「B に寄せる」の**個別適用**
  - 一括適用は**しない**（意図的な違いを壊すため）

### 3.4 適用操作

- プロパティ値の変更: `SetLayerPropertyValueCommand`（`Artifact/include/Undo/UndoManager.ixx:709-738`）
- キーフレーム列の変更: `SetLayerPropertyKeyframesCommand`（`:674-707`、before/after の列を渡す）
- 複数変更は `MacroUndoCommand`（`:1640-1660`）で 1 操作 1 Undo に束ねる
- レイヤ追加／削除を伴う適用は本 mile のスコープ外（`AddLayerCommand` の併用は将来）

## 4. スコープ（Phase 計画）

| Phase | 内容 | 状態 | 主な対象 |
| --- | --- | --- | --- |
| P0 | 比較単位の確定（粒度・epsilon・キー差分の粒度） | **要ユーザー判断** | §5 |
| P1 | 差分計算エンジン（読み取り専用） | Not Started | 新規 module（`Artifact/include/Widgets/` 側 or `Artifact/src/Service/` 側） |
| P2 | 差分 UI（3 ペイン）＋ `docs/WIDGET_MAP.md` 更新 | Not Started | 新規ウィジェット |
| P3 | 個別適用（Undo 付き） | Not Started | `SetLayerPropertyValueCommand` / `SetLayerPropertyKeyframesCommand` / `MacroUndoCommand` |
| P4 | Effect スタック・マスク差分への拡張 | Not Started |  |
| P5 | スナップショット（画像）との併記表示 | Not Started | `ArtifactSnapshotCompareWidget` との並列 |

### P1 — 差分計算

- 入力: 2 つの `ArtifactCompositionPtr`（または 1 つのコンポと保存済み JSON）。
- 手順:
  1. `allLayer()` 同士を突き合わせ（**名前 + 型的順序**で初期対応付け、同一名複数時は index 補助）
  2. 対応pairs ごとに、`getLayerPropertyGroups()` を辿ってプロパティパスと値を取得
  3. `getProperty(path)->getKeyFrames()` を比較
  4. 差分を `ArtifactCompositionDiff` に詰める
- **注意**: `getLayerPropertyGroups()` は property group を構築するため**コールドパス専用**。差分計算は「比較を実行した瞬間」だけ走る想定で、毎フレームでは呼ばない（`docs/technical/HOT_PATH_RULES.md`）。
- `getProperty` は「登録済みプロパティのみを見る」API（`ArtifactAbstractLayer.ixx:824-825` のコメント）であり、group 構築の副作用を避ける点では `getLayerPropertyGroups()` より副作用が小さい。**P0 でどちらを使うか決める**（group が無いと値が取れないプロパティは、layer ごとに差が出る）。
- キーフレームの差分判定: 時刻集合の差＋各時刻の値・補間の差。`KeyFrame` は `RationalTime` を持つため、`layer->keyframeTimeScale()` を基準にフレームへ丸めて比較する。

### P2 — UI

- `ArtifactSnapshotCompareWidget` は**変更しない**（責務を混ぜない）。新しいウィジェットとして追加し、`docs/WIDGET_MAP.md` に役割を追記する。
- 差分選択から対象レイヤー／プロパティへのジャンプ（Problem View の `onNavigateToProblem` と同じ考え方）。
- 新規 UI 文字列は `TranslationManager::instance().tr("semantic_diff.*", fallback)` 形式で 11 ロケールへ追加。`zh` / `zh-TW` の既存 1536 キー欠落を悪化させないため、新キーは `en` / `ja` を正とする。

### P3 — 適用

- 1 差分 = 1 Undo。複数選択の一括適用は `MacroUndoCommand` で 1 Undo にまとめる。
- **「B に寄せる」は「差分を検出順に適用」であり、意味の合併ではない**ことを UI に明記する。

## 5. 判断が必要な事項

| # | 事項 | 推奨 |
| --- | --- | --- |
| D1 | レイヤーの突き合わせは名前か ID か | **名前優先**（ID は派生時に変わるため）。同一名が複数ある場合のみ index で補助 |
| D2 | 値の epsilon | 浮動小数 1e-4。色も RGBA 成分ごと。設定可変 |
| D3 | キー差分は「時刻集合の差」か「値・補間を含む差」か | 両方。時刻集合の差を要約、内訳は detail に |
| D4 | スナップショット（画像）との併記は要るか | Phase 5 で後回し。意味差分が主目的 |
| D5 | `getLayerPropertyGroups()` を使うか `getProperty` に限定するか | `getProperty` 限定。ただしグループ未構築のプロパティは取得できないので、P1 で実測して決める |

## 6. 受入条件

- 2 つのコンポで 1 レイヤーの `transform.position.x` を変えると、差分一覧に「Transform / Position X」の項目が出る。
- レイヤを追加／削除すると、差分一覧に Added / Removed が出る。
- キーフレームを増やしたり補間を変えると、キー差分の要約が出る。
- 「B に寄せる」で 1 項目を適用すると、**1 Undo** で完全に元へ戻る。
- 差分計算は**描画・合成経路に副作用を持たない**（新規 signal/slot、QtCSS、`QImage` 本流化、`QPainter` 合成を追加しない）。
- `ArtifactCore` / `ArtifactWidgets` のソース変更を行わない。
- 新規ウィジェットは `docs/WIDGET_MAP.md` に責務境界を追記する。

## 7. リスクと未解決事項

| # | 項目 | 影響 | 対処 |
| --- | --- | --- | --- |
| R1 | 差分が膨大 | 使えなくなる | フィルタ必須。P2 の中心課題 |
| R2 | レイヤ名重複・改名 | 対応付けの誤り | D1 の規則＋「改名推定」の Phase 4 検討 |
| R3 | `getLayerPropertyGroups()` のコスト | 大規模プロジェクトで重い | コールドパス限定。P1 で実測 |
| R4 | スナップショット比較と二重に見える | ユーザ混乱 | 責務を WIDGET_MAP に明記。P5 で併記に昇格 |
| R5 | 「B に寄せる」の誤解 | 意図しない上書き | UI に「差分の適用であり統合ではない」旨を明示。個別適用のまま |
| R6 | Effect 差分の実装量 | スコープ拡大 | Phase 4 に隔離 |
| R7 | 新規ウィジェット追加 | 責務境界の renegotiation | `docs/WIDGET_MAP.md` 更新を P2 の受入条件に含める |

## 8. 検証状況

- 2026-11-29: 設計のみ。実コード照合（`ArtifactSnapshotCompareWidget` の API、`ArtifactCompositionGraphWidget` の依存可視化、`ArtifactCompositionManager` の列挙 API、`ArtifactAbstractComposition::allLayer()`、`ArtifactAbstractLayer::getProperty()`、`AbstractProperty::getKeyFrames()`、`RationalTime` と `layer->keyframeTimeScale()`、`displayLabelForPropertyPath()`、保存復元経路）を根拠に記述。
- **未実施**: ビルド、テスト、CMake 実行、module hygiene チェック、実機での差分表示確認。AGENTS.md によりユーザーの明示指示が必要。
- **未検証の前提**: 既存スナップショットの実体がレイヤー JSON なのか画像なのか（`ArtifactSnapshotCompareWidget::loadSnapshots` の入力が `QString` 名で、内部表現は未確認）、`getProperty` だけで主要なスタイル値が揃うか。

## 9. 関連文書

- `docs/planned/MILESTONE_SHOT_CONTINUITY_CHECKER_2026-11-28.md`（HealthChecker ＝「不正」の QC、Semantic Diff ＝「差」の可視化。互补）
- `docs/WIDGET_MAP.md` / `docs/technical/HOT_PATH_RULES.md` / `docs/technical/LAYER_PROPERTY_PRIORITY_RULES.md`
- `Artifact/include/Widgets/ArtifactSnapshotCompareWidget.ixx` / `Artifact/src/Widgets/ArtifactCompositionGraphWidget.cpp`
- `Artifact/include/Composition/ArtifactCompositionManager.ixx` / `Artifact/include/Layer/ArtifactAbstractLayer.ixx` / `ArtifactCore/include/Property/AbstractProperty.ixx`
