# MILESTONE: Motion Doctor（動きの静的診断） (2026-11-29)

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・2026-11-29 実コード照合済み）
**関連:** `docs/planned/MILESTONE_SHOT_CONTINUITY_CHECKER_2026-11-28.md`, `docs/planned/MILESTONE_CAPTION_KARAOKE_LAYER_2026-11-28.md`, `docs/technical/HOT_PATH_RULES.md`, `docs/technical/LAYER_PROPERTY_ENVELOPE_ARCHITECTURE_2026-07-24.md`

## 1. 目的

タイムライン上で**「動きの破綻」**を検出する。現状の品質チェックは「ファイルが欠けている」「参照が壊れている」「フレーム範囲が不正」という**構造の破綻**を扱うが、**構造は正しくても動きとして破綻している**ケース（キーの速度不連続、ease の矛盾、ワークエリア外へ跳ね出すキー、端数キー）を見る仕組みが無い。

本 mile は既存の検証ルール機構に「モーション系ルール」を追加し、Problem View へ流す。**描画・合成・GPU 経路には一切触れない。**

## 2. 現状（2026-11-29 実コード照合で確定した事実）

### 2.1 既に存在するもの

**検証ルール機構（Problem View まで既有経路）**

- `ArtifactCore/include/Diagnostics/DiagnosticEngine.ixx`
  - `class IValidationRule` `:19-32`（`name()` / `enabled()` / `virtual auto validate(const void* project) -> std::vector<ProjectDiagnostic>`）
  - `class ValidationRuleRegistry` `:37-50`（`registerRule` `:39` / `unregisterRule` `:40` / `getRules` `:43` / `setRuleEnabled` `:46`）
  - `class DiagnosticEngine` `:57-81`（`validateAll` `:67` / `validateDelta` `:68` / `getCachedResult` `:71` / `clearCache` `:75`）
- 実ルール 3 種: `Artifact/include/Diagnostics/AppValidationRules.ixx` の `ArtifactMissingFileRule`（`:12-16`）/ `ArtifactPerformanceRule`（`:18-22`）/ `ArtifactMatteReferenceRule`（`:24-28`）
- 実装 `Artifact/src/Diagnostics/AppValidationRules.cpp`
  - `ArtifactMissingFileRule::validate` `:31-67` — **`const void* project` を `static_cast<const ArtifactComposition*>(project)` へキャスト**し、`comp->allLayer()` を走査。すなわち**既存のルールは「1 コンポジション」単位**で呼ばれる。
  - `ArtifactPerformanceRule::validate` `:78-97`（4K 警告 `:88`）
  - `ArtifactMatteReferenceRule::validate` `:108-`（マット参照の cycle 検出）
- 登録は 2 箇所: `Artifact/src/Service/ArtifactProjectService.cpp:490-492` と `Artifact/src/Project/ArtifactProjectManagerValidationRules.cpp:31-35`
- 表示: `Artifact/include/Widgets/ArtifactProblemViewWidget.ixx:16-40`（`loadDiagnostics` / `refreshFromCurrentProject` / `onNavigateToProblem`）

**キーフレームの読み取り API（診断に必要なデータは全部既存）**

- `ArtifactCore/include/Property/AbstractProperty.ixx`
  - `struct KeyFrame` `:195-223`: `RationalTime time` / `QVariant value` / `InterpolationType interpolation` / `cp1_x,cp1_y,cp2_x,cp2_y` / `roving` / `Anchor anchor` / `ColorLabel colorLabel` / `bool soft`
  - `getKeyFrames()` `:375` → `std::vector<KeyFrame>` / `interpolateValue(const RationalTime&)` `:379` / `hasKeyFrames()` `:373`
- 時間換算: `ArtifactCore/include/Time/RationalTime.ixx` — `toFrameCount(int64_t fps)` `:25` / `rescaledTo` `:23` / `fromFrameCount(frames, fps)` / `toSeconds()` `:21`
- レイヤー側の時間スケール: `layer->keyframeTimeScale()`（`ArtifactTimelineKeyframeModel.cpp:312` で使用）
- Timeline 側の既存解決ヘルパー: `ArtifactTimelineKeyframeModel::resolveLayerProperty(compId, layerId, propertyPath)` → property 参照（`Artifact/src/Widgets/Timeline/ArtifactTimelineKeyframeModel.cpp:654` 付近、`:655` で `lookup.prop->getKeyFrames()`）
- 補間種別: `enum class InterpolationType`（`ArtifactCore/include/Geometry/Interpolate.ixx:39` 以降。Linear / Constant / Smooth / EaseIn / EaseOut / EaseInOut ほか）
- Transform の property path: `transform.position.x` / `transform.position.y` / `transform.rotation` / `transform.scale.x` / `transform.scale.y`（`Artifact/src/Widgets/Timeline/ArtifactTimelineKeyframeModel.cpp:145-149`）

**近接する既存機能（重複回避の要）**

- `Artifact/include/Widgets/Timeline/EasingLabWidget.ixx` — イージング曲線の編集 UI が既に存在
- `Artifact/include/Effects/Rasterizer/MotionTrailEffect.ixx` — 軌跡の**レンダリング効果**（本 mile の表示overlayとは別物）
- `Artifact/include/Project/ArtifactProjectHealthChecker.ixx` — プロジェクト全体の 7 チェック＋自動修復 3 種（**構造** QC）
- `docs/technical/LAYER_PROPERTY_ENVELOPE_ARCHITECTURE_2026-07-24.md` — レイヤプロパティの envelope 設計（Status: Proposed）

### 2.2 欠けているもの（本 mile の実装対象）

1. **モーション系ルールが 0 件。** 既存 3 ルールはいずれも構造 QC。キーの連続性・ease・タイミングの破綻を検出するルールは無い。
2. **Suppress（無視）機構が無い。** 意図的に速い動きを作ったレイヤーを毎回指摘してしまう運用を避けるため、レイヤ／プロパティ単位で「これは指摘しない」を指定できる必要が要る。
3. **検出結果の 1 件あたりの粒度が未定義。** Problem View の 1 行で何を伝えるか。
4. **矩形（safe area）判定の共通ヘルパーが無い。** レイヤーの world 矩形を某一フレームで評価する既存 API が要る。

## 3. スコープ（Phase 計画）

| Phase | 内容 | 状態 | 主な対象 |
| --- | --- | --- | --- |
| P0 | 検出ルールの確定（何を「破綻」とするか） | **要ユーザー判断** | §4 |
| P1 | `ArtifactMotionRule` の実装（最初の 2〜3 ルール） | Not Started | `Artifact/include/Diagnostics/AppValidationRules.ixx` / `Artifact/src/Diagnostics/AppValidationRules.cpp` |
| P2 | Problem View への表示（既存経路に乗る） | Not Started | `ArtifactProblemViewWidget::loadDiagnostics` |
| P3 | Suppress（無効化）機構 | Not Started | レイヤ／プロパティ単位の ignore |
| P4 | 検出結果の auto-fix（安全なものだけ） | Not Started | `SetLayerPropertyKeyframesCommand`（`Artifact/include/Undo/UndoManager.ixx:674-707`） |
| P5 | 拡張（safe area・階層・3D 対応） | Not Started |  |

### P1 — 最初のルール候補（低コスト・誤検出が出にくい順）

| # | ルール | 判定 | severity |
| --- | --- | --- | --- |
| R1 | **端数キー** | キーのフレーム位置が fps で割り切れない（`RationalTime::toFrameCount(fps)` の丸め誤差） | Warning |
| R2 | **同一フレーム重複キー** | 同一プロパティ・同一時刻に 2 つ以上のキー | Error |
| R3 | **速度不連続** | 隣接キー間の速度（Δ値/Δフレーム）が、前後の区間の速度比で規定倍以上ブレる | Warning |
| R4 | **ease 矛盾** | 隣接キーの補間種別が非線形（Ease/Bounce 等）なのに速度変化が単調でない | Warning |
| R5 | **ワークエリア外キー** | キーの時刻がコンポのワークエリア外 | Info |
| R6 | **ワークエリア外へのはみ出し** | キーでレイヤー矩形がコンポ外へ出る | Warning |

- R1・R2 は**値の判定だけで済み、レンダリングも合成も不要**。最初にこれを入れる。
- R3・R4 は「速度」の定義（1 フレームあたりの値変化か、時間あたりか）が必要。**P0 の判断事項**。
- R5 は `comp->workAreaRange()`（`Artifact/include/Composition/ArtifactAbstractComposition.ixx:476`）との比較のみで可能。
- R6 は矩形評価 API が要るため、**Phase 5**（safe area 拡張と同時）へ送る。

### P2 — 表示

- `ArtifactProblemViewWidget::loadDiagnostics` に `ProjectDiagnostic` を渡す既存経路を使う。
- `ArtifactCore/include/Diagnostics/ProjectDiagnostic.ixx` に既存の factory（`createMissingFile` / `createMissingMatte` / `createPerformanceWarning`）があるため、**モーション系は新しい factory を 1 つ追加**する形が自然。
- **文言は `TranslationManager` 経由**（`Artifact/include/Translation/TranslationManager.ixx:14-47`）。ただし `ProjectDiagnostic` の message は現状の英語固定なので、i18n 対象にする場合は factory 側で key を持たせる設計が要る（**P0 の判断事項**）。

### P3 — Suppress

- 粒度案: (a) レイヤ単位、(b) レイヤ＋プロパティ単位、(c) ルール単位（プロジェクト設定で無効化）。
- 既存 `ValidationRuleRegistry::setRuleEnabled(name, bool)` `:46` は**ルール単位の ON/OFF**  déjà 存在する。
- 補間キーの `soft` フラグ（`KeyFrame::soft`、`docs/technical/SOFT_KEYFRAMES_2026-10-05.md`）は「確定していないキー」の概念であり、**suppress の別解**になりうる。 Soft キー扱いを@pótするかを P0 で検討する。

### P4 — auto-fix

- 安全なものは「重複キーの統合」「端数キーの整列」程度に限る。
- 適用は `SetLayerPropertyKeyframesCommand`（before/after のキーフレーム列を渡す既存 command）を使い、**1 操作 1 Undo** にする。
- 速度や ease の書き換えは意図を壊す危険が高いため、**検出のみで fixer は出さない**（Phase 4 のスコープ外）。

## 4. 判断が必要な事項

| # | 事項 | 推奨 |
| --- | --- | --- |
| D1 | 「速度不連続」の閾値は何倍か | 2.0 倍を既定とし、閾値は設定で可変にする。固定値は噪声源 |
| D2 | 単位時間あたりの速度か 1 フレームあたりか | **1 フレームあたり**（fps 非依存）。理由: 24fps と 30fps で同じ挙動を同じ判定にする |
| D3 | ルールは 1 コンポ単位か、プロジェクト横断か | **1 コンポ単位**で開始。既存 `validate(const void*)` が `ArtifactComposition*` を前提としている（`AppValidationRules.cpp:34`）ため、既存機構をそのまま使える |
| D4 | 検出文言の i18n 対象か | `ProjectDiagnostic` 構造を key 化するか、或いは factory に locale 対応を追加するか。既存は英語固定 |
| D5 | EasingLab（曲線編集 UI）との役割分担 | Motion Doctor は**検出のみ**。曲線の編集は EasingLab が既に担う。二重実装しない |

## 5. 受入条件

- 同一フレームに重複キーを置くと Problem View に Error が出る。
- 端数キー（fps で割り切れない位置）で Warning が出る。
- 意図的に急な速度変化を作ったレイヤに誤検出が出ないこと（閾値調整と Suppress で抑えられる）。
- 検出は再生中／停止中どちらでも同じ結果になる（決定的）。
- **描画・合成・GPU 経路に変更が無い**（新規 signal/slot、QtCSS、`QImage` 本流化、`QPainter` 合成を追加しない）。
- `ArtifactCore` / `ArtifactWidgets` のソース変更を行わない（Core の `KeyFrame` / `RationalTime` / `InterpolationType` は import して読むだけ）。
- ルール追加は `registerRule` 1 行と `AppValidationRules` への追記で完了する（新規 CMake 登録が不要）。

## 6. リスクと未解決事項

| # | 項目 | 影響 | 対処 |
| --- | --- | --- | --- |
| R1 | 誤検出で信頼を失う | 運用上の混乱 | 最初は Info/Warning 中心。閾値は設定可変。Suppress を P3 で提供 |
| R2 | 速度の定義が曖昧 | 判定が実装依存になる | D1/D2 を設計レビューで固定し、文書化为残す |
| R3 | `ProjectDiagnostic` のメッセージが英語固定 | 多言語運用で不整合 | D4 を先に決める。key 化を推奨 |
| R4 | 既存ルールが `ArtifactComposition*` 前提 | プロジェクト横断検査は別機構 | D3 のとおり 1 コンポ単位から始める |
| R5 | `getKeyFrames()` が `std::vector` を返す | ホットパスでは大量確保 | 診断はコールドパス（検査実行時）限定。毎フレームは呼ばない（`docs/technical/HOT_PATH_RULES.md`） |
| R6 | soft キーと混同 | 「確定前キー」を誤検出 | soft キーは検査対象外にする（P0 で確定） |
| R7 | 既存 `ArtifactProjectHealthChecker` と役割重複 | 2 系統の QC | HealthChecker=プロジェクト構造、ValidationRule=コンポ内容、で分離する旨を §2 に明記し、docs で共有する |

## 7. 検証状況

- 2026-11-29: 設計のみ。実コード照合（`IValidationRule` / `ValidationRuleRegistry` / `DiagnosticEngine`、実 3 ルールの実装と登録 2 箇所、`KeyFrame` / `getKeyFrames` / `interpolateValue`、`RationalTime::toFrameCount` / `fromFrameCount`、`InterpolationType`、`transform.*` プロパティパス、`EasingLabWidget`、`MotionTrailEffect`、HealthChecker の責務）を根拠に記述。
- **未実施**: ビルド、テスト、CMake 実行、module hygiene チェック、実機での検出確認。AGENTS.md によりユーザーの明示指示が必要。
- **未検証の前提**: `validate(const void*)` に渡されるポインタが常に `ArtifactComposition*` であること（`AppValidationRules.cpp:34` のキャストから推定。プロジェクト全体を渡す経路があれば D3 の判断が変わり得る）、`ProjectDiagnostic` に key を追加できるか。

## 8. 関連文書

- `docs/planned/MILESTONE_SHOT_CONTINUITY_CHECKER_2026-11-28.md`（HealthChecker 拡張＝プロジェクト横断 QC。互补関係）
- `docs/technical/HOT_PATH_RULES.md` / `docs/technical/SOFT_KEYFRAMES_2026-10-05.md` / `docs/technical/LAYER_PROPERTY_ENVELOPE_ARCHITECTURE_2026-07-24.md`
- `Artifact/include/Diagnostics/AppValidationRules.ixx` / `Artifact/src/Diagnostics/AppValidationRules.cpp`
- `ArtifactCore/include/Diagnostics/DiagnosticEngine.ixx` / `ArtifactCore/include/Property/AbstractProperty.ixx` / `ArtifactCore/include/Time/RationalTime.ixx`
