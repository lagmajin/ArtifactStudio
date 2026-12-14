> **SUPERSEDED** — 2026-08-04: 統合先 [MILESTONE_AI_WORKFLOW_AUTOMATION_2026-04-21.md](MILESTONE_AI_WORKFLOW_AUTOMATION_2026-04-21.md)

# MILESTONE: AI Workflow Automation - Phase 3 Execution

**ステータス:** In Progress

**最終更新:** 2026-11-10

作成日: 2026-04-21

**進捗状態:** Queue snapshot／control／explanation の API と schema 検査は実装済み。実 UI／render service 接続の runtime 検証待ち。

### 実装状況（2026-07-25 確認）

`WorkspaceAutomation` の queue snapshot／job list、status・progress・error message、enqueue／start／pause／cancel／rerun 操作と AI tool bridge を確認した。既存 `ArtifactRenderQueueService` を wrapper として再利用しており、残課題は実際の長時間ジョブでの状態遷移、失敗理由の表示、snapshot と操作結果の runtime 整合性検証。

## 目的

レンダーキューを AI から追跡しやすくし、状態説明と基本操作を同じ導線で扱えるようにする。

---

## 重点対象

- `Artifact/include/AI/WorkspaceAutomation.ixx`
- `Artifact/include/Render/ArtifactRenderQueueService.ixx`
- `Artifact/src/Render/ArtifactRenderQueueService.cpp`
- `Artifact/src/Test/ArtifactTestAIToolBridge.cpp`
- `docs/planned/MILESTONE_AI_WORKFLOW_AUTOMATION_2026-04-21.md`

---

## やること

### 1. Queue snapshot

- job list を安定して返す
- status / progress / error を見やすくまとめる
- pending / running / completed / failed を区別する

### 2. Queue control

- enqueue
- start
- pause
- cancel
- rerun / reset

### 3. Queue explanation

- 今どの job が進んでいるかを要約する
- failed job の原因を短く返す
- render 可能かどうかを AI が説明できるようにする

### 4. Service reuse

- 既存の render queue service を薄い wrapper として扱う
- 新しい queue model を増やしすぎない
- snapshot と操作結果の語彙を合わせる

---

## 完了条件

- queue 状態を AI が読める
- queue 操作を AI から実行できる
- failed job の理由が要約される
- workspace snapshot と queue snapshot の意味が揃う

---

## File Tickets

- [`docs/planned/MILESTONE_AI_WORKFLOW_AUTOMATION_PHASE3_2026-04-21.md`](MILESTONE_AI_WORKFLOW_AUTOMATION_PHASE3_2026-04-21.md)
- `renderQueueSnapshot`
- `listRenderQueueJobs`
- `startRenderQueueAt`
- `pauseRenderQueueAt`
- `cancelRenderQueueAt`
