# MILESTONE: 構造化されたコンポジション検索 UI（#13）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §3-13
**優先度:** 効果 中 / コスト S

## 1. 目的

大規模プロジェクトで「4K / 60fps / 10 秒以上のコンポ」を名前ではなく条件で探せるようにする。クエリ型と検索実装は既に存在する。

## 2. 現状（静的事実）

- `Artifact/include/Composition/ArtifactFindCompositionQuery.ixx:101-254`: 名前、フィルタ、解像度範囲、FPS 範囲、再生時間範囲、ソート項目／順序を持つ完全なクエリ型。
- `Artifact/src/Composition/ArtifactCompositionManager.cpp:108-136`: `search()` を実装するが、`sortField` / `sortOrder` を無視。
- `Artifact/` に `search()` の呼び出し箇所が無く、UI は `ArtifactProjectManagerWidget.cpp:4625` の `findComposition(id)` のみ。
- `MILESTONE_TIMELINE_LAYER_SEARCH_2026-03-28.md` はレイヤー検索、`MILESTONES_BACKLOG.md:1653-1656` はアセット検索で、コンポジション検索は未計画。

## 3. スコープ

### 対象

- 既存 `ArtifactFindCompositionQuery` を呼ぶ検索パネル／ダイアログ
- `search()` のソート無視を解消
- 検索結果からコンポを開く導線（既存 API のみ）

### 非対象

- 全文検索／AI 検索
- アセットブラウザの検索拡張
- 新しいクエリ言語の導入

## 4. 実装フェーズ

### Phase 1: 検索の完全化

1. `ArtifactCompositionManager::search()` が `sortField` / `sortOrder` を反映する
2. 各条件の境界値（0、上限、未設定）をテスト
3. 既存 `search()` を呼ぶ箇所がないため、回帰リスクは低い

### Phase 2: UI

1. 既存の検索ダイアログ基盤に条件欄を追加（QtCSS / `QColorDialog` 禁止）
2. 結果一覧は既存ウィジェットを再利用
3. ダブルクリック／Enter で既存のコンポオープン経路を呼ぶ

### Phase 3: 検証

1. 条件を組み合わせて期待するコンポが 1 件に絞られる
2. 条件を外すと結果が増える
3. 検索→オープン→戻るが滑らか

## 5. 受入条件

- [ ] 5 条件がすべて効く
- [ ] ソート順が指定どおり
- [ ] 結果から対象コンポを開ける
- [ ] 新規シグナル／スロットを追加していない
- [ ] 1000 コンポで検索が許容時間内

## 6. リスク

- 既存クエリ型のフィールドが UI の表現と一致しない（例: 解像度範囲を 2 つの入力に分ける必要）
- ソート追加で既存の順序を期待するコードがあれば回帰する（呼び出しゼロなので実害は小さい）

## 7. 見積

Phase 1: 3h / Phase 2: 5–7h / Phase 3: 3h → 合計 11–13h

## 8. 未検証・要確認

- 既存の検索ダイアログ／パネルで再利用できるもの
- `sortField` の取りうる値一覧
