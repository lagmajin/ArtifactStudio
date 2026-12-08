# MILESTONE: Health Dashboard / Problem View のドック公開（#15）

**最終更新:** 2026-12-08
**ステータス:** Phase 1–2 実装済み（2026-12-08）。対象 TU のコンパイル確認までで、画面での開閉・ナビゲーションは未確認。
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §3-15
**優先度:** 効果 高 / コスト S

## 1. 目的

既に完成しているプロジェクト健全性ダッシュボードと Problem View を、アプリから実際に開けるようにする。診断ロジックは動いているのに、ユーザーが入口を持っていない。

## 2. 現状（静的事実）

- `Artifact/src/Widgets/ArtifactProjectHealthDashboard.cpp:117-121`: 完全な QWidget、`refresh()` は `:419`。
- `Artifact/src/Widgets/ArtifactProblemViewWidget.cpp:336,474-505`: `setProject()` / `refreshFromCurrentProject()` / `loadDiagnostics()` / `onNavigateToProblem()` を実装。
- `Artifact/` 全体で `new ArtifactProjectHealthDashboard` / `new ArtifactProblemViewWidget` が存在しない。
- `Artifact/src/AppMain.cpp:7755-7821,8199-8250` のドック登録に両ウィジェットが無い。
- `MILESTONE_PROJECT_HEALTH_PROBLEM_VIEW_PHASE1_EXECUTION_2026-05-12.md` は接続済み前提で記述されている。

## 2.1 実装メモ（2026-12-08）

- `Artifact/src/AppMain.cpp` のドック登録列（`Cache / Memory Map` の直後）に 2 件を追加。`addLazyDockedWidgetTabbedWithId` で遅延生成し、`setDockVisible(..., false)` で既定非表示にしたため既存レイアウトは変わらない。
- データ接続は追加不要だった。両ウィジェットとも既存 `EventBus`（`ProjectChangedEvent` / `CurrentCompositionChangedEvent` / `LayerChangedEvent`）を購読して自分で更新し、`ArtifactProblemViewWidget` は `showEvent` で再読込する。
- 生成時に `ArtifactProjectService::instance()->getCurrentProjectSharedPtr()` から現在プロジェクトを渡す（`ArtifactProblemViewWidget::setProject` / `ArtifactProjectHealthDashboard` の ctor）。新規シグナル／スロットは追加していない。
- 診断結果は既存の `currentProjectDiagnostics()` 経由で読む。

## 3. スコープ

### 対象

- 2 ウィジェットを既存ドック登録経路へ追加
- 現在のプロジェクト／診断結果の初期反映
- 問題クリックから該当レイヤー／プロパティへのナビゲーションが動くこと

### 非対象

- 新しい診断ルールの追加（`MILESTONE_MOTION_DOCTOR_2026-11-29.md` の範囲）
- ドックマネージャの再設計
- `QPainter` による新規描画（既存ウィジェットの描画を維持）

## 4. 実装フェーズ

### Phase 1: 登録

1. `AppMain` の既存ドック登録リストに 2 件を追加
2. 既存のショートカット／メニュー導線に載せる（新規グローバル signals は禁止）
3. 既定の表示／非表示を決定

### Phase 2: データ接続

1. 現在プロジェクトを `setProject()` へ渡す
2. `DiagnosticEngine` の既存結果を `loadDiagnostics()` へ渡す
3. プロジェクト切替時に refresh されること

### Phase 3: 検証

1. パネルを開いて既知の診断が表示される
2. 問題をクリックして対象へ移動する
3. プロジェクト切替で内容が入れ替わる

## 5. 受入条件

- [ ] 2 パネルがメニュー／ドックから開ける
- [ ] 既存診断結果が一覧される
- [ ] ナビゲーションが機能する
- [ ] 新規シグナル／スロット追加なし
- [ ] QtCSS / `QColorDialog` 追加なし

## 6. リスク

- 登録するだけで既存ドックレイアウトが崩れる（既定位置の選択が必要）
- 診断エンジンのキャッシュが更新されず、古い一覧が出る

## 7. 見積

Phase 1: 2h / Phase 2: 3–4h / Phase 3: 2h → 合計 7–8h

## 8. 未検証・要確認

- ドック登録の既存ヘルパと、ウィジェット生成の所有権
- `loadDiagnostics()` が受け取る型と `DiagnosticEngine` の出力の対応
