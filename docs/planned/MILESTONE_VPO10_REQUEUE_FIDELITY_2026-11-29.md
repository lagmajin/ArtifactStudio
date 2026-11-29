# MILESTONE: 完了履歴からの再キュー設定忠実性（VPO10）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/VP_OFFLINE_RENDER_NEW_IDEAS_2026-11-29.md` §2.3
**優先度:** 効果 高 / コスト S

## 1. 目的

完了履歴からジョブを再キューしたとき、元のエンコーダ／ビットレート／解像度／音声設定が失われずに再現されるようにする。

## 2. 現状（静的事実）

- `Artifact/src/Render/ArtifactRenderQueueService.cpp:11392-11408`: `completedJobHistory()` は 10 フィールド（composition id/name、output path/format/codec、start/end、progress、error）だけを保存。
- 同 `:11452-11463`: `requeueCompletedHistoryAt()` がその部分記録から新しいジョブを構築するため、encoder backend / profile / bitrate / 解像度 / fps / alpha / bit depth / audio / padding / pass / AOV が既定へ戻る。
- 同 `:5582-5601`: `restoreCompletedHistory()` も同じ問題。
- 同 `:11305-11388`: 生ジョブの `toJson()` は約 70 項目を書き出す（忠実性は実現可能）。

## 3. スコープ

### 対象

- 完了履歴に生ジョブ JSON を保持（既存フィールドは互換のため残す）
- 再キュー／復元時に JSON からジョブを再構成
- 旧履歴（JSON 無し）は既存の部分フィールドでフォールバック

### 非対象

- 履歴 UI の再設計（`MILESTONES_BACKLOG.md:265-269` の WALK-RQ-1）
- 新しいジョブ ID 体系

## 4. 実装フェーズ

### Phase 1: 保存

1. `completedJobHistory()` に `jobJson` を追加
2. 既存 10 フィールドはそのまま維持（後方互換）
3. 保存サイズの上限を設定

### Phase 2: 復元

1. `requeueCompletedHistoryAt()` / `restoreCompletedHistory()` が JSON を優先
2. 欠損・不正 JSON は部分フィールドへフォールバック
3. 再キュー前に設定差分を確認できるようにする

### Phase 3: 検証

1. ProRes + 特定 bitrate のジョブが同じ設定で再キューされる
2. 旧履歴が開ける
3. Undo／履歴一覧が回帰しない

## 5. 受入条件

- [ ] 再キューで全設定が残る
- [ ] 旧履歴が読み込める
- [ ] 保存サイズが無制限に増えない
- [ ] ホットパスで JSON を生成しない

## 6. リスク

- 履歴 JSON に一時パス／環境依存値が含まれる
- 古いバージョンの JSON スキーマを読む必要が出る

## 7. 見積

Phase 1: 3h / Phase 2: 4–5h / Phase 3: 3h → 合計 10–11h

## 8. 未検証・要確認

- `toJson()` に含むべきでないフィールド（進捗／一時ディレクトリ等）
- 履歴保持件数と JSON サイズの上限
