> **SUPERSEDED** — 2026-08-04: 統合先 [MILESTONE_STARTUP_THREAD_CHURN_TRACE_2026-04-21.md](../planned/MILESTONE_STARTUP_THREAD_CHURN_TRACE_2026-04-21.md)

# M-DIAG-5 Phase 2

**最終更新:** 2026-11-10

## Burst Correlation

- startup burst を `Trace Timeline` / `ProfilerPanelWidget` / `AppDebuggerWidget` に反映する
- `short-lived worker`, `pool burst`, `decode burst`, `scheduler burst` を分類表示する

## Target

- `Artifact/src/Widgets/Diagnostics/TraceTimelineWidget.cpp`
- `Artifact/src/Widgets/Diagnostics/ProfilerPanelWidget.cpp`
- `Artifact/src/Widgets/Diagnostics/AppDebuggerWidget.cpp`

## Done When

- 「どの subsystem が何本 thread を立てて落としているか」が UI から読める
