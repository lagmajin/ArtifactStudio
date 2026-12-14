# M-AI-APP-1: ArtifactStudio 内 AI エージェントアプリ

**最終更新:** 2026-12-14

**状態:** Phase 0（現状調査）完了。Phase 1 は未着手。

## 目的

ChatGPT のエージェント型体験を参考に、ArtifactStudio のプロジェクトを理解し、作業を提案し、ユーザーの確認を経て実行し、結果を追跡できるアプリ内アシスタントを段階的に作る。

会話だけの別製品を増やすのではなく、既存の AI 会話 UI、ローカル／クラウド provider、WorkspaceAutomation、CommandIR、安全な承認、Detached Task の上にまとめる。

## 範囲と基本方針

- AI は現在の ArtifactStudio プロジェクトについて質問に答え、明示された作業を手伝う。
- ローカル／クラウドの provider を同じ会話体験から利用できるようにする。
- 既存の `ArtifactAICloudWidget` を主な会話 UI 候補とし、`AIChatWidget` と別々のアシスタントを増やす前に共通化可能な責務を調べる。
- プロジェクト操作は `WorkspaceAutomation`、`CommandIR`、既存 `*Service`、Undo、dry-run、confirmation の経路を再利用する。モデルから低レベル API を直接呼ばせない。
- 既定の動作は提案までとし、変更を伴う操作は影響を見せて確認する。削除などの高リスク操作は既存の承認ポリシーに従う。
- 長時間作業は `ArtifactDetachedTaskService` と Detached Task トレイの状態・承認・キャンセル経路を再利用する。
- API key、認証情報、別プロジェクトの会話・記憶を会話履歴や診断ログへ混ぜない。
- 新しい signal/slot やイベント配線を既定で追加しない。既存公開 API／サービス／イベント経路の不足が判明したら、実装前に変更範囲を設計レビューする。

## 現状調査（2026-12-14、コードと文書の静的確認）

- `ArtifactAICloudWidget` は provider／model、会話表示、送信・キャンセル、Tool Bridge、MCP、tool approval の入口を持つ。通信・tool・MCP の一部も widget 内に残っており、分離計画は未完了。
- `AIChatWidget` と `AIClient` はローカル AI と複数 session の実装基盤を持つ。ローカル推論・配布・実運用の受け入れは別途確認が必要。
- `AICloudSessionController` と `AICloudWorkerProtocol` に session/request の共通化に使える契約がある。
- `WorkspaceAutomation` と `CommandIR` は workspace の read/write tool、dry-run、confirmation、Undo／監査の基盤を持つ。全操作・UI payload の統一や runtime 受け入れは未完了。
- `ArtifactDetachedTaskService` は CommandIR を直列実行し、interaction gate、承認、キャンセル、結果 snapshot を扱う。
- したがって主な不足は AI tool の有無ではなく、会話・計画・承認・実行・結果をユーザーに一貫して見せる統合と、その runtime 受け入れである。

この調査ではビルド、テスト、アプリ起動、Windows GUI 操作を行っていない。

## 実装フェーズ

### Phase 1: 会話ワークスペース

まず現在のローカル／クラウド会話基盤を一つの使いやすい導線へ整理する。

- 会話一覧、新規会話、切替、削除と、再起動後の復元
- provider／model と会話 session の対応を崩さない
- 逐次応答、停止、再試行、エラー状態を会話内で分かるようにする
- Tool Bridge の呼び出し・承認・結果を会話の流れから追えるようにする
- 既存 UI 構造を確認してから最小の変更に分ける。新規配線が必要なら先に設計レビューする

**完了条件:** ローカル／クラウドの会話を切り替えて使え、会話一覧から戻っても transcript と provider/model の組が保たれ、応答停止と失敗状態を認識できる。

### Phase 2: プロジェクトを読むアシスタント

- 現在の project／composition／selection／render queue を既存 read-only tool で調べる
- 参照した状態や対象を回答内で識別できるようにする
- 不足・古い・不確かな context を明示し、読み取りだけでは分からない内容を断定しない

**完了条件:** 代表的な制作状況について、既存 snapshot／inspection API の結果に基づいて回答し、何を参照したかが分かる。

### Phase 3: 計画と確認付き編集

- 変更前に操作列、対象、影響、リスク、Undo 可否を提示する
- 既存 dry-run／confirmation／CommandIR／`*Service` 経路を使って承認後に実行する
- 失敗した項目、成功した項目、rollback の結果を会話に返す
- 高リスクまたは取り消せない操作は明示確認なしに実行しない

**完了条件:** 少なくとも一つの低リスク編集と一つの確認必須編集で、preview → 承認 → 実行 → Undo／結果確認まで追える。

### Phase 4: バックグラウンド作業

- 既存 Detached Task の pending／deferred／approval／running／terminal 状態をアシスタントから追えるようにする
- キャンセル、再表示、完了結果への戻り道を整理する
- 作業中に viewport や選択状態を奪わない既存方針を維持する

**完了条件:** 長時間タスクの状態・承認・結果を会話と Detached Task トレイの両方から追え、画面を奪わずにキャンセルできる。

### Phase 5: 接続とプロジェクト知識

- MCP 接続の状態、利用可能な tool、失敗理由を分かりやすくする
- project-local の instructions／memory を追加する場合は、適用範囲・保存先・削除方法を明示する
- ファイル／ドキュメント検索は project root と allowlist の範囲に限定する

**完了条件:** 接続・検索範囲・保存された指示を利用者が確認／変更でき、別 project へ情報が漏れない。

## 小分けの進め方

各作業は一つのレビュー可能な範囲に絞り、変更ファイル、承認境界、未実施の runtime 確認を記録する。Artifact の UI／サービス変更は Artifact 子リポジトリで独立にコミット・push し、その後親の gitlink を更新して親をコミット・push する。ビルド・テスト・CMake・GUI 操作は、ユーザーが明示的に依頼するまで実行しない。

## 関連する既存文書

- [AI Cloud UI / Provider](../../Artifact/docs/MILESTONE_AI_CLOUD_UI_2026-04-09.md)
- [AI Cloud Process Split](MILESTONE_AI_CLOUD_PROCESS_SPLIT_2026-07-05.md)
- [AI Workflow Automation](MILESTONE_AI_WORKFLOW_AUTOMATION_2026-04-21.md)
- [AI Safe Write Tools](MILESTONE_AI_SAFE_WRITE_TOOLS_2026-04-21.md)
- [Detached Task](MILESTONE_DETACHED_TASK_2026-09-20.md)
- [AI Cloud Widget UI concept](../design/ai-cloud-widget/README.md)
