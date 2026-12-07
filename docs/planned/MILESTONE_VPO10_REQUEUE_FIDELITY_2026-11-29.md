# MILESTONE: 完了履歴からの再キュー設定忠実性（VPO10）

**最終更新:** 2026-12-07
**ステータス:** In Progress（実装済み・ビルド／runtime 検証 pending）
**元分析:** `docs/analysis/VP_OFFLINE_RENDER_NEW_IDEAS_2026-11-29.md` §2.3
**優先度:** 効果 高 / コスト S

## 1. 目的

完了履歴からジョブを再キューしたとき、元のエンコーダ／ビットレート／解像度／音声設定が失われずに再現されるようにする。

## 2. 現状（静的事実）

- 実装前の `completedJobHistory()` は部分フィールドしか保存せず、復元と再キューで多数の設定が失われていた。
- `ArtifactRenderQueueService` のジョブ JSON は全設定を保存できるため、履歴用スナップショットにも同じ形式を利用する。
- 完了履歴は以前、キュー JSON の読み込み時にしか追加されていなかった。完了状態への遷移でもアーカイブする。

## 3. スコープ

### 対象

- 完了履歴に生ジョブ JSON を保持（既存フィールドは互換のため残す）
- 再キュー／復元時に JSON からジョブを再構成
- 旧履歴（JSON 無し）は既存の部分フィールドでフォールバック
- 完了履歴の通常保存は別 sidecar に分け、進捗保存で大きなスナップショットを書き直さない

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
3. 再キュー時に状態フィールドを Pending／0／空エラーへ戻し、設定値は維持する（履歴 UI の確認導線は対象外）

### Phase 3: 検証

1. ProRes + 特定 bitrate のジョブが同じ設定で再キューされる
2. 旧履歴が開ける
3. Undo／履歴一覧が回帰しない
4. 既存 MSVC/Ninja ツリーでターゲットをコンパイルし、履歴復元と再キューの runtime を確認する

## 5. 受入条件

- [x] 再キューでジョブ JSON を優先し、旧履歴は互換フィールドへフォールバックする
- [x] 64 件、ジョブ JSON 256 KiB、履歴レコード 576 KiB の上限を設ける。上限を超える履歴は従来フィールドのみ保存する
- [x] フルスナップショットは完了時／履歴変更時だけ sidecar へ保存し、通常の進捗保存では履歴メタデータのみ扱う
- [ ] ProRes / bitrate 再キュー、旧形式履歴、履歴一覧の runtime 検証

## 6. リスク

- 履歴 JSON に一時パス／環境依存値が含まれる
- 古いバージョンの JSON スキーマを読む必要が出る

## 7. 見積

Phase 1: 3h / Phase 2: 4–5h / Phase 3: 3h → 合計 10–11h

## 8. 未検証・要確認

- ビルドは既存 `x64-Debug-ViewportGizmo` ツリーで試行したが、Artifact のコンパイル前に `ArtifactCoreAI` の `.ifc` が「missing and no known rule to make it」で停止。ツリーの `ARTIFACT_BUILD_TESTS` は OFF のためテスト未実行。
- sidecar の読み込み、旧インライン履歴からの移行、sidecar の書き込み失敗時の復旧を runtime で確認する。
- 256 KiB を超えるジョブ JSON は互換フィールドのみになるため、その上限が複雑なジョブに十分か確認する。
