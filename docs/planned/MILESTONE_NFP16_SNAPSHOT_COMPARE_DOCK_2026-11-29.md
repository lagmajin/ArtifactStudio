# MILESTONE: Snapshot Compare のドック公開（#16）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §3-16
**優先度:** 効果 高 / コスト S

## 1. 目的

リビジョン比較・A/B 復元・ブランチ・マージが実装済みのウィジェットを、アプリから開けるようにする。コンパイルはされているが到達不能な状態を解消する。

## 2. 現状（静的事実）

- `Artifact/src/Widgets/ArtifactSnapshotCompareWidget.cpp:207`: UI 構築。
- 同 `:421` 比較、`:449` / `:470` A/B 復元、`:491` ブランチ、`:523` マージ、`:626` / `:641` keep ours/theirs、`:658` diff が実装済み。
- `Artifact/` 全体で `new ArtifactSnapshotCompareWidget` が存在しない。
- `Artifact/src/AppMain.cpp:7755-7821` のドック登録に無い。
- `MILESTONE_LIGHTWEIGHT_VCS_AND_LAYER_VARIANTS_2026-04-17.md`, `MILESTONE_OPERATION_IR_AND_REVISION_DAG_2026-10-01.md:25` は別 UI を想定しており、本ウィジェットの登録は未計画。

## 3. スコープ

### 対象

- 既存 `ArtifactSnapshotCompareWidget` のドック登録
- 現在プロジェクト／リビジョンサービスの初期渡し
- 比較結果から既存の復元／ブランチ操作が呼べること

### 非対象

- 新しいリビジョンストレージ（`MILESTONE_OPERATION_IR_AND_REVISION_DAG_2026-10-01.md` の範囲）
- 意味差分 UI（`MILESTONE_SEMANTIC_DIFF_2026-11-29.md` の範囲）
- 新規シグナル／スロット

## 4. 実装フェーズ

### Phase 1: 登録

1. `AppMain` のドック登録リストへ追加
2. 既存メニュー／ショートカットから開く
3. 既定で非表示とし、既存レイアウトを壊さない

### Phase 2: 初期化

1. `ArtifactRevisionService::instance()` をウィジェットへ渡す既存経路を確認
2. スナップショット一覧が空のときの案内表示を確認
3. プロジェクト切替時に一覧が更新されること

### Phase 3: 検証

1. 2 スナップショットを作って比較できる
2. 復元／ブランチ／マージが既存どおり動く
3. 比較パネルを閉じて再オープンしても状態が保たれる

## 5. 受入条件

- [ ] パネルがメニューから開ける
- [ ] 既存の比較／復元／ブランチ／マージが全部使える
- [ ] スナップショットが無いときにクラッシュしない
- [ ] 新規シグナル／スロット追加なし

## 6. リスク

- `ArtifactRevisionService` の初期化順序によっては空一覧のままになる
- ドック登録で既存パネルのタブ順が変わる

## 7. 見積

Phase 1: 2h / Phase 2: 2–3h / Phase 3: 2h → 合計 6–7h

## 8. 未検証・要確認

- `ArtifactSnapshotCompareWidget` のコンストラクタが要求する依存
- 既存ドックの既定レイアウト定義ファイル
