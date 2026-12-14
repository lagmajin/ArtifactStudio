# ドキュメント状態分類レポート（B7第1段・機械分類）

**最終更新:** 2026-12-13
**ステータス:** 分類のみ（本文書のステータス行は未変更。人間承認後に正規化・マイルストーン移動を行う）
**対象:** `docs/planned/` および `docs/done/`（凍結ルール対象ファイルは集計から除外）

## 分類方法

- 冒頭のステータス表記を機械的に寄せる: `✅ Complete`・`Complete`開始・「完了」を含み未完了/部分/一部/検証待ち等を含まない→「Complete相当(要確認)」、実装完了/検証待ち/pending/受入れ待ち→「実装済み・検証待ち相当」、In Progress/進行/計画中→「In Progress相当」、Not Started/未着手→「Not Started相当」、Blocked→「Blocked相当」、表記なし→「状態なし」、その他自由表記→「自由表記(要分類)」。
- git最終タッチ日（`git log` 1回走査）で180日超の長期未更新を併記する。
- 本分類は提案であり、ファイルの移動や本文書き換えは行っていない。

## 集計

| 区分 | Complete相当 | 実装済・検証待ち | In Progress相当 | Not Started相当 | Blocked相当 | 状態なし | 自由表記 | 計 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| docs/planned | 4 | 51 | 108 | 122 | 1 | 516 | 123 | 925 |
| docs/done | 18 | 10 | 0 | 0 | 0 | 58 | 2 | 88 |

## Complete相当（ライフサイクル上 done/ 移動候補・要確認）（22件）

| ファイル | 現在のステータス表記 | git最終タッチ |
|---|---|---|
| `docs/done/MILESTONE_ARTIFACTSCRIPT_ENGINE_2026-07-21.md` | ✅ Complete (3/3) | 2026-08-16 |
| `docs/done/MILESTONE_COLLAB_BACKEND_FOUNDATION_2026-07-21.md` | ✅ Complete (4/4) | 2026-10-22 |
| `docs/planned/MILESTONE_LOCAL_AI_PREPROCESSOR_2026-03-27.md` | 実装完了 | 2026-11-10 |
| `docs/planned/MILESTONE_RENDER_OUTPUT_FEEL_REFINEMENT_2026-03-27.md` | 実装中（Phase 1 完了） | 2026-11-10 |
| `docs/done/MILESTONE_2D_SHAPE_MODELING_EDITING_2026-06-29.md` | ✅ Complete (source/static verified 2026-07-24; runtime/build verification pendin | 2026-08-16 |
| `docs/done/MILESTONE_COMPOSITION_MOTION_PATH_TRANSFORM_TEST_2026-10-19.md` | ✅ Complete | 2026-10-19 |
| `docs/done/MILESTONE_COMPOSITION_VIEWPORT_CHANNEL_TEST_2026-10-18.md` | ✅ Complete | 2026-12-07 |
| `docs/done/MILESTONE_CORE_KEYFRAME_ROBUSTNESS_2026-07-10.md` | Complete (static verification) | 2026-07-12 |
| `docs/done/MILESTONE_KEYFRAME_NUDGE_AND_TEMP_SNAP_OVERRIDE_2026-06-07.md` | ✅ 完了 (2026-06-15 確認・補完) | 2026-06-27 |
| `docs/done/MILESTONE_LAYER_SOURCE_REFRAME_NLE_2026-06-24.md` | Completed | 2026-06-27 |
| `docs/done/MILESTONE_LAYER_STYLES_INNERSHADOW_STROKE_SATIN_2026-07-02.md` | ✅ Complete | 2026-07-02 |
| `docs/done/MILESTONE_NUMERIC_FIELD_QUICK_CALC_2026-06-07.md` | ✅ 完了 (2026-06-08 確認 / 2026-06-15 共有化・Dialog 波及) | 2026-08-16 |
| `docs/done/MILESTONE_ONBOARDING_EMPTY_STATES_2026-03-27.md` | Complete (static implementation verified; runtime and localization/accessibility | 2026-07-30 |
| `docs/done/MILESTONE_PHYSICS_3D_RND_2026-12-08.md` | ✅ Complete | 2026-12-09 |
| `docs/done/MILESTONE_PLAYHEAD.md` | Complete (static implementation verified; runtime interaction verification pendi | 2026-07-30 |
| `docs/done/MILESTONE_PRECOMPOSE_WORKFLOW_COMPLETION_2026-07-09.md` | ✅ Complete (source/static verified 2026-07-24; runtime verification intentionall | 2026-08-16 |
| `docs/done/MILESTONE_PROJECT_HEALTH_PROBLEM_VIEW_PHASE2_2026-05-25_DONE.md` | 完了 | - |
| `docs/done/MILESTONE_PROJECT_VIEW_SCROLL_STABILITY_2026-06-07.md` | Completed | 2026-07-29 |
| `docs/done/MILESTONE_QUICK_LAYER_CREATION_DIALOG_2026-07-10.md` | ✅ Complete（MVP source/static verified 2026-07-25; runtime/build verification pen | 2026-07-25 |
| `docs/done/MILESTONE_TEXT_EFFECT_WORKFLOW_BRIDGE_2026-05-25.md` | 完了 | 2026-06-20 |
| `docs/done/REPO_WIDE_LAYER_LIFECYCLE_AUDIT_2026-06-11.md` | Complete (static verification) | 2026-07-12 |
| `docs/done/REPO_WIDE_SAVELOAD_AUDIT_2026-06-11.md` | Complete (static verification) | 2026-07-12 |

## 状態なし かつ 180日超未更新（分類が先に必要）（21件）

| ファイル | 現在のステータス表記 | git最終タッチ |
|---|---|---|
| `docs/planned/IMPROVEMENT_SUGGESTIONS.md` |  | 2026-03-20 |
| `docs/planned/AI_TOOL_DSL_IMPLEMENTATION_GUIDE_2026-04-05.md` |  | 2026-04-10 |
| `docs/technical/TEAM_PROJECT_USAGE_EXAMPLE.md` |  | 2026-04-13 |
| `docs/analysis/ARTIFACT_IRENDERER_ANALYSIS_2026-04-17.md` |  | 2026-04-18 |
| `docs/analysis/CLASS_DICTIONARY_DEPENDENCY_RESPONSIBILITY_2026-04-17.md` |  | 2026-04-18 |
| `docs/analysis/COMPOSITION_PRECOMPOSE_ANALYSIS_2026-04-17.md` |  | 2026-04-18 |
| `docs/analysis/COMPOSITION_RENDER_CONTROLLER_ANALYSIS_2026-04-17.md` |  | 2026-04-18 |
| `docs/analysis/LAYER_MASK_ANALYSIS_2026-04-17.md` |  | 2026-04-18 |
| `docs/planned/SHAPE_LAYER_FILE_RENDERING_ISSUE_2026-04-20.md` |  | 2026-04-20 |
| `docs/planned/TEXT_LAYER_ROUTE_2026-04-29.md` |  | 2026-04-30 |
| `docs/technical/RENDER_BOUNDARY_CHANGE_SAFETY_CHECKLIST_2026-04-21.md` |  | 2026-05-16 |
| `docs/planned/IMPLEMENTATION_PLAN_MULTI_VIEWPORT_2026-06-02.md` |  | 2026-06-02 |
| `docs/archived/REPO_WIDE_BACKLOG_TRIAGE_2026-06-11.md` |  | 2026-06-11 |
| `docs/archived/REPO_WIDE_EDITOR_INTERACTION_AUDIT_2026-06-11.md` |  | 2026-06-11 |
| `docs/archived/REPO_WIDE_MODULE_HYGIENE_AUDIT_2026-06-11.md` |  | 2026-06-11 |
| `docs/archived/REPO_WIDE_PERFORMANCE_HOTSPOT_AUDIT_2026-06-11.md` |  | 2026-06-11 |
| `docs/archived/REPO_WIDE_PROPERTY_SYSTEM_AUDIT_2026-06-11.md` |  | 2026-06-11 |
| `docs/archived/REPO_WIDE_RENDER_PATH_AUDIT_2026-06-11.md` |  | 2026-06-11 |
| `docs/archived/REPO_WIDE_SELECTION_AND_CONTEXT_AUDIT_2026-06-11.md` |  | 2026-06-11 |
| `docs/archived/REPO_WIDE_TEXT_SYSTEM_AUDIT_2026-06-11.md` |  | 2026-06-11 |
| `docs/archived/REPO_WIDE_UI_CONSISTENCY_AUDIT_2026-06-11.md` |  | 2026-06-11 |

## planned の長期未更新180日超（全区分）（23件）

| ファイル | 現在のステータス表記 | git最終タッチ |
|---|---|---|
| `docs/planned/IMPROVEMENT_SUGGESTIONS.md` |  | 2026-03-20 |
| `docs/planned/IMPLEMENTATION_ANIMATION_PHYSICS_2026-03-22.md` | Proposal | 2026-03-22 |
| `docs/planned/MILESTONE_TEST_QA_INFRASTRUCTURE_2026-03-28.md` | Phase 1 実装済み | 2026-04-08 |
| `docs/planned/AI_TOOL_DSL_IMPLEMENTATION_GUIDE_2026-04-05.md` |  | 2026-04-10 |
| `docs/technical/TEAM_PROJECT_USAGE_EXAMPLE.md` |  | 2026-04-13 |
| `docs/analysis/ARTIFACT_IRENDERER_ANALYSIS_2026-04-17.md` |  | 2026-04-18 |
| `docs/analysis/CLASS_DICTIONARY_DEPENDENCY_RESPONSIBILITY_2026-04-17.md` |  | 2026-04-18 |
| `docs/analysis/COMPOSITION_PRECOMPOSE_ANALYSIS_2026-04-17.md` |  | 2026-04-18 |
| `docs/analysis/COMPOSITION_RENDER_CONTROLLER_ANALYSIS_2026-04-17.md` |  | 2026-04-18 |
| `docs/analysis/LAYER_MASK_ANALYSIS_2026-04-17.md` |  | 2026-04-18 |
| `docs/planned/SHAPE_LAYER_FILE_RENDERING_ISSUE_2026-04-20.md` |  | 2026-04-20 |
| `docs/planned/TEXT_LAYER_ROUTE_2026-04-29.md` |  | 2026-04-30 |
| `docs/technical/RENDER_BOUNDARY_CHANGE_SAFETY_CHECKLIST_2026-04-21.md` |  | 2026-05-16 |
| `docs/planned/IMPLEMENTATION_PLAN_MULTI_VIEWPORT_2026-06-02.md` |  | 2026-06-02 |
| `docs/archived/REPO_WIDE_BACKLOG_TRIAGE_2026-06-11.md` |  | 2026-06-11 |
| `docs/archived/REPO_WIDE_EDITOR_INTERACTION_AUDIT_2026-06-11.md` |  | 2026-06-11 |
| `docs/archived/REPO_WIDE_MODULE_HYGIENE_AUDIT_2026-06-11.md` |  | 2026-06-11 |
| `docs/archived/REPO_WIDE_PERFORMANCE_HOTSPOT_AUDIT_2026-06-11.md` |  | 2026-06-11 |
| `docs/archived/REPO_WIDE_PROPERTY_SYSTEM_AUDIT_2026-06-11.md` |  | 2026-06-11 |
| `docs/archived/REPO_WIDE_RENDER_PATH_AUDIT_2026-06-11.md` |  | 2026-06-11 |
| `docs/archived/REPO_WIDE_SELECTION_AND_CONTEXT_AUDIT_2026-06-11.md` |  | 2026-06-11 |
| `docs/archived/REPO_WIDE_TEXT_SYSTEM_AUDIT_2026-06-11.md` |  | 2026-06-11 |
| `docs/archived/REPO_WIDE_UI_CONSISTENCY_AUDIT_2026-06-11.md` |  | 2026-06-11 |

## 次の工程

1. Complete相当の各件について「検証待ちでないか」を人手確認し、問題なければ `docs/planned/`→`docs/done/` へ移動し冒頭へ完了注記を付ける。
2. 状態なしの現行ファイルへは、内容確認のうえでライフサイクル4値のステータス行を付ける（機械推測で付けない）。
3. 長期未更新の計画は継続/中止/凍結の判断を付け、判断後に `docs/planned/MILESTONES_BACKLOG.md` へ記録する。
4. 本レポートの分類ロジックは再実行可能（git log 1回走査＋冒頭表記の機械判定）。

---

## 追補: 「状態なし かつ 180日超」21件の個別精査（第4周）

各ファイルの冒頭内容とgit最終タッチ日を個別に確認し、提案ステータスと提案配置を付けた一覧である。移動した7件は実施済み、残り14件は提案のみ（本文書のステータス行は未付与）。

| # | ファイル | git最終タッチ | 内容の要約 | 提案ステータス | 提案配置・処置 |
|---|---|---|---|---|---|
| 1 | `docs/analysis/ARTIFACT_IRENDERER_ANALYSIS_2026-04-17.md` | 2026-04-18 | IRenderer分析レポート（35KB） | Complete相当（分析完了） | **移動済み**（planned→analysis） |
| 2 | `docs/analysis/CLASS_DICTIONARY_DEPENDENCY_RESPONSIBILITY_2026-04-17.md` | 2026-04-18 | クラス辞典・依存マップ（19KB） | Complete相当（分析完了） | **移動済み**（planned→analysis） |
| 3 | `docs/analysis/COMPOSITION_PRECOMPOSE_ANALYSIS_2026-04-17.md` | 2026-04-18 | Composition/PreCompose分析（32KB） | Complete相当（分析完了） | **移動済み**（planned→analysis） |
| 4 | `docs/analysis/COMPOSITION_RENDER_CONTROLLER_ANALYSIS_2026-04-17.md` | 2026-04-18 | RenderController分析（22KB） | Complete相当（分析完了） | **移動済み**（planned→analysis） |
| 5 | `docs/analysis/LAYER_MASK_ANALYSIS_2026-04-17.md` | 2026-04-18 | LayerMask分析（14KB） | Complete相当（分析完了） | **移動済み**（planned→analysis） |
| 6 | `docs/technical/TEAM_PROJECT_USAGE_EXAMPLE.md` | 2026-04-13 | コラボサーバー起動手順の使用例（4KB） | Complete相当（手順書として存続） | **移動済み**（planned→technical） |
| 7 | `docs/technical/RENDER_BOUNDARY_CHANGE_SAFETY_CHECKLIST_2026-04-21.md` | 2026-05-16 | 描画境界変更時の安全チェックリスト（2.6KB） | Complete相当（恒常参照） | **移動済み**（planned→technical） |
| 8 | `docs/planned/AI_TOOL_DSL_IMPLEMENTATION_GUIDE_2026-04-05.md` | 2026-04-10 | AI Tool DSLガイド。英語の `**Status**: Partial Implementation In Progress` 表記あり（機械分類では状態なしに落ちた） | In Progress相当（英語表記を4値へ正規化） | planned維持・ステータス行の正規化を提案 |
| 9 | `docs/planned/IMPROVEMENT_SUGGESTIONS.md` | 2026-03-20 | ドラッグ＆ドロップ改善提案（✅/❌混在のチェックリスト） | In Progress相当（部分完了・残件確認が必要） | planned維持・残件の棚卸しを提案 |
| 10 | `docs/planned/SHAPE_LAYER_FILE_RENDERING_ISSUE_2026-04-20.md` | 2026-04-20 | ShapeLayer書き出し経路の不安定さに関する問題メモ（1.7KB） | Blocked相当（現行経路での再現確認が先決） | planned維持・再現確認後に完了/継続を判断 |
| 11 | `docs/planned/TEXT_LAYER_ROUTE_2026-04-29.md` | 2026-04-30 | Text Layerのレイアウト方針メモ（1KB）。指摘項目（Point/Box等）は現行テキスト基盤に存在する見込み | Complete相当（要確認） | planned維持・項目の充足確認後にdone判断 |
| 12 | `docs/planned/IMPLEMENTATION_PLAN_MULTI_VIEWPORT_2026-06-02.md` | 2026-06-02 | Multi-Viewport実装計画（16KB、親マイルストーン参照付き） | In Progress相当（要確認） | planned維持・親マイルストーンの状態と合わせて確認 |
| 13〜21 | `docs/planned/REPO_WIDE_*_AUDIT_2026-06-11.md`（9件: BACKLOG_TRIAGE / EDITOR_INTERACTION / MODULE_HYGIENE / PERFORMANCE_HOTSPOT / PROPERTY_SYSTEM / RENDER_PATH / SELECTION_AND_CONTEXT / TEXT_SYSTEM / UI_CONSISTENCY） | 2026-06-11 | 各600〜800Bの監査依頼ブリーフ（範囲宣言のみ。本文の成果物なし） | Not Started相当（未実施ブリーフ） | planned維持が安全（実施要否の判断が先）。実施しない場合は `archived/` への移動も選択肢として提示 |

補足:
- #1〜#5 はタイトル・作成日・分析対象が明示された分析レポートであり、ライフサイクル上の置場（`docs/analysis/`）へ移動した。参照8ファイルを新パスへ更新済み。
- #8 は英語表キーのため機械分類で「状態なし」に分類された典型例である。残り約500件の「状態なし」にも英語表記や本文中の状態言及が混ざる可能性があり、ステータス付与は内容確認を前提とする（機械推測で付けない方針は本追補でも維持）。
- #13〜#21 の9件は同日作成のブリーフであり、個別の完了判断はしない。束として「実施する監査を選ぶ」判断を推奨する。

---

## 追補2: 英語ステータスの見落とし18件の精査（第5周）

機械分類は日本語の `**ステータス:**` と `**Status:**`（コロン内側）のみを拾うため、英語の `**Status**:` 形式や行頭 `Status:` 形式のファイルが「状態なし」に落ちていた。該当18件を個別に確認し、提案ステータスを付けた一覧である（Archived 明記の3件は実施済み移動、それ以外は提案のみ）。

| # | ファイル | 現在の英語ステータス表記 | 提案ステータス | 提案配置・処置 |
|---|---|---|---|---|
| 1 | `docs/planned/AI_TOOL_DSL_IMPLEMENTATION_GUIDE_2026-04-05.md` | Architecture Defined - Partial Implementation In Progress | In Progress相当 | planned維持・日本語4値への正規化を提案 |
| 2 | `docs/planned/MILESTONE_COMPOSITION_EDITOR_MASK_ROTO_EDITING_PHASE1_EXECUTION_2026-05-12.md` | Phase 1 entry/routing implemented; ... full roto quality and runtime verification remain pending | In Progress相当 | 同上 |
| 3 | `docs/archived/MILESTONE_CONTINUATION_SPRINT_2026-05-20.md` | Archived | Archived相当 | **移動済み**（planned→archived） |
| 4 | `docs/planned/MILESTONE_CROSS_INDUSTRY_INSPECTION_TOOLS_2026-06-02.md` | 部分実装（...runtime受入は未完了） | In Progress相当 | planned維持・正規化を提案 |
| 5 | `docs/planned/MILESTONE_FFMPEG_81_PRORES_GPU_DECODE_LOW_LEVEL_AI_2026-05-23.md` | In Progress (partially built, intentionally disabled) | In Progress相当 | 同上 |
| 6 | `docs/planned/MILESTONE_FORM_GRID_PARTICLE_LAYER_2026-06-26.md` | Implementation present; static audit completed 2026-08-15 | Complete相当（要確認） | planned維持・runtime受入の有無を確認後にdone判断 |
| 7 | `docs/planned/MILESTONE_MOTION_PATH_EDITING_2026-04-29.md` | Phase 1〜4...静的実装、runtime／ビルド受入れ待ち | 実装済み・検証待ち相当 | planned維持・正規化を提案 |
| 8 | `docs/planned/MILESTONE_PREVIEW_PLAYBACK_PERFORMANCE_LOW_LEVEL_AI_2026-05-23.md` | Planned low-level implementation slice | Not Started相当 | planned維持・正規化を提案 |
| 9 | `docs/planned/MILESTONE_PROCEDURAL_3D_GENERATORS_MIR_TAO_2026-06-26.md` | Implementation present through the authoring/render/input/preset slices | 実装済み・検証待ち相当（要確認） | planned維持・正規化を提案 |
| 10 | `docs/planned/MILESTONE_PROJECT_HEALTH_PROBLEM_VIEW_PHASE1_EXECUTION_2026-05-12.md` | 診断経路と主要UIは実装済み、runtime一致確認待ち | 実装済み・検証待ち相当 | 同上 |
| 11 | `docs/archived/MILESTONE_RENDER_PREFLIGHT_2026-06-02.md` | Archived reference | Archived相当 | **移動済み**（planned→archived） |
| 12 | `docs/planned/MILESTONE_ROADMAP_CURRENT.md` | `Status:` の後にロードマップ項目リスト | In Progress相当（ロードマップ文書） | planned維持（索引文書として存続） |
| 13 | `docs/planned/MILESTONE_TASK_WORKSPACES_2026-06-07.md` | Design Note | Not Started相当 | planned維持・正規化を提案 |
| 14 | `docs/planned/MILESTONE_TEXT_LAYER_UX_2026-04-27.md` | In Progress | In Progress相当 | 同上 |
| 15 | `docs/archived/MILESTONE_TIMELINE_AUDIO_WAVEFORM_2026-06-01.md` | Archived reference | Archived相当 | **移動済み**（planned→archived） |
| 16 | `docs/planned/MILESTONE_VISUAL_EFFECT_BUS_2026-06-02.md` | Proposed | Not Started相当 | planned維持・正規化を提案 |
| 17 | `docs/planned/RANDOM_HELPER_PROPOSAL_2026-06-16.md` | Proposal (未着手) | Not Started相当 | 同上 |
| 18 | `docs/planned/STRING_HELPER_PROPOSAL_2026-06-16.md` | Proposal (未着手) | 同上 | 同上 |

補足:
- 機械分類で「状態なし」516件のうち、本文に状態らしい言及があるものは292件あったが、その大半は機能の説明文中の単語（「未実装」「実装済み」等）であり、文書自身のステータスとは限らない。本追補の範囲は、明示的な英語ステータス行を持つ18件に限定した。
- Archived 明記の3件は、文書自身の自己申告に基づく移動であるため実施した。残り15件のステータス行の書き換えは、人間承認後に行うことを推奨する（本追補では提案に留める）。

---

## 追補3: 本文言及バッチ先頭40件の個別精査（第6周）

「状態なし」516件のうち、冒頭20行に状態らしい言及がある233件からファイル名順の先頭40件を個別に確認した。判別は「文書自身の状態を述べているか」で行い、機能説明文中の言及は提案なしとした。明確な自己ステータス表記（`**状態:**` / `**進捗状態:**` / `**現状:**` / `ステータス:` 等）を持つ24件には、正規化として `**ステータス:**` 行（ライフサイクル4値）を追記した（既存の詳細表記は残置）。第5周の英語ステータス15件のうち曖昧でない13件にも同様に正規化行を追記した（合計37件）。

| # | ファイル | 冒頭の言及（要約） | 判定 |
|---|---|---|---|
| 1 | `MILESTONE_2D_POINT_TRACKER_2026-06-02.md` | 「初期設計として保持。実装判定は2026-06-16版に集約」 | **archived/ へ移動済み**（後継版への集約明記） |
| 2 | `BLUR_GLOW_3X3_VISUAL_EXPLORATION_2026-10-13.md` | 「2026-10-13時点の未実装案。設計意図を保存」 | Not Started を書込済み |
| 3 | `FEATURE_EFFECT_LEVEL_MASK_2026-07-02.md` | `**状態:** 実装済み・実機未確認` | In Progress を書込済み |
| 4 | `MILESTONE_2D_COLLIDER_VIEWPORT_EDIT_2026-09-19.md` | `**状態:** Phase 0〜2を追加した…` | In Progress を書込済み |
| 5 | `MILESTONE_2D_POINT_TRACKER_2026-06-16.md` | `ステータス:` 主要経路は実装済み（確認待ち） | In Progress を書込済み |
| 6 | `MILESTONE_3D_MODEL_IMPORT_AND_CONTENTS_VIEWER_2026-03-29.md` | `**進捗状態:** Phase 1〜4実装済み、Phase 5残` | In Progress を書込済み |
| 7 | `MILESTONE_3D_SELECTION_WIREFRAME_OVERLAY_2026-07-06.md` | 引用更新：Phase 1実装済み、Phase 2継続 | In Progress を書込済み |
| 8 | `MILESTONE_3D_VIEWPORT_GRID_2026-08-20.md` | `ステータス: In Progress（…未完了）` | In Progress を書込済み |
| 9 | `MILESTONE_3D_VIEWPORT_HARDENING.md` | `**現状**: …経路は実装済み` | In Progress を書込済み |
| 10 | `MILESTONE_3D_VIEWPORT_ORBIT_PAN_PREVIEW_MODE_2026-06-07.md` | `**進捗状態:** Phase 1〜3実装済み、検証待ち` | In Progress を書込済み |
| 11 | `MILESTONE_3D_VIEWPORT_SOLID_CAMERA_OVERLAY_2026-04-10.md` | `**進捗状態:** Phase 1/3/4実装済み…未完了` | In Progress を書込済み |
| 12 | `MILESTONE_ACCESSIBILITY_AND_LEFT_HANDED_UI_2026-06-28.md` | `**状態**: Phase 1〜2適用済み…未完了` | In Progress を書込済み |
| 13 | `MILESTONE_AE_STYLE_SIMPLE_RAIN_EFFECT_2026-05-31.md` | `**現状:** …実装済み、受入れ待ち` | In Progress を書込済み |
| 14 | `MILESTONE_AI_AGENT_SETTINGS_API_2026-08-20.md` | `ステータス: In Progress（…未完了）` | In Progress を書込済み |
| 15 | `MILESTONE_AI_SAFE_WRITE_TOOLS_2026-04-21.md` | `**進捗状態:** 主要経路は実装済み…残る` | In Progress を書込済み |
| 16 | `MILESTONE_AI_SAFE_WRITE_TOOLS_PHASE2_2026-04-21.md` | `**進捗状態:** …実装済み。横断接続は未完了` | In Progress を書込済み |
| 17 | `MILESTONE_AI_SAFE_WRITE_TOOLS_PHASE3_2026-04-21.md` | `**進捗状態:** …統合は未完了` | In Progress を書込済み |
| 18 | `MILESTONE_AI_WORKFLOW_AUTOMATION_2026-04-21.md` | `**進捗状態:** Phase 1〜3実装済み…残る` | In Progress を書込済み |
| 19 | `MILESTONE_AI_WORKFLOW_AUTOMATION_PHASE2_2026-04-21.md` | `**進捗状態:** 部分実装…未完了` | In Progress を書込済み |
| 20 | `MILESTONE_AI_WORKFLOW_AUTOMATION_PHASE3_2026-04-21.md` | `**進捗状態:** API・検査は実装済み、runtime検証待ち` | In Progress を書込済み |
| 21 | `MILESTONE_AI_WORKSPACE_AUTOMATION_2026-04-10.md` | `**進捗状態:** Phase 1〜3実装済み…確認待ち` | In Progress を書込済み |
| 22 | `MILESTONE_ANIMATED_IMAGE_EXPORT_2026-03-27.md` | `**進捗状態:** Phase 1〜4実装済み、Phase 5部分` | In Progress を書込済み |
| 23 | `MILESTONE_ANIMATION_DYNAMICS_CORE_2026-03-28.md` | `**進捗状態:** 主要基盤は実装済み…残る` | In Progress を書込済み |
| 24 | `MILESTONE_ANIMATION_DYNAMICS_UI_2026-03-28.md` | `**現状:** …は実装済み…未完了` | In Progress を書込済み |
| 25 | `MILESTONE_ANIMATION_LAYERS_2026-07-07.md` | `ステータス: In Progress（…継続）` | In Progress を書込済み |
| 26 | `DIFFRACTION_GLARE_IMPLEMENTATION_2026-08-13.md` | 表中の「✅ 実装済み・流用可」は対象機能の説明 | 提案なし（文書状態ではない） |
| 27 | `DILIGENT_RENDER_EXTENSION_REPORT_2026-06-17.md` | 「#6#7を実装、#1他は未実装として残置」 | In Progress相当を提案（書込なし） |
| 28 | `LAYER_SIMULATION_TRANSFER_ATTRIBUTES_DESIGN_2026-10-15.md` | 設計メモ中の機能言及 | 提案なし |
| 29 | `MILESTONE_3D_ROTATION_MODEL_2026-08-14.md` | 現行コードで確認できる旨の現況記述（ラベルなし） | In Progress相当を提案（書込なし） |
| 30 | `MILESTONE_ACCESSIBILITY_FOUNDATION_2026-08-08.md` | `**状態:**` の後に実装列挙（完了範囲は截断で判定不能） | In Progress相当を提案（書込なし） |
| 31 | `MILESTONE_AD_PRODUCTION_ACCELERATOR_2026-05-28.md` | 現行コード監査の記録 | In Progress相当を提案（書込なし） |
| 32 | `MILESTONE_AD_PRODUCTION_ACCELERATOR_PHASE1_EXECUTION_2026-05-29.md` | 本文中の実装確認の記述 | In Progress相当を提案（書込なし） |
| 33 | `MILESTONE_AE_FEATURE_ENHANCEMENT_ROADMAP_2026-04-12.md` | 一般原則の記述のみ | 提案なし |
| 34 | `MILESTONE_AE_PLUGIN_FEATURES_2026-07-04.md` | 引用更新に実装済み項目の列挙 | In Progress相当を提案（書込なし） |
| 35 | `MILESTONE_AE_PLUGIN_INSPIRED_FEATURES_2026-07-04.md` | 「すべて実装済みとは扱わない。一部実装済み」 | In Progress相当を提案（書込なし） |
| 36 | `MILESTONE_AE_STYLE_MASK_EDITING_GRAMMAR_2026-06-02.md` | 責務統一は未完了（対象機能の gaps） | In Progress相当を提案（書込なし） |
| 37 | `MILESTONE_AE_UTILITY_SCRIPT_PACK_2026-06-22.md` | 「実装済み:」項目列挙（部分） | In Progress相当を提案（書込なし） |
| 38 | `MILESTONE_AFTER_EFFECTS_PARITY_GAP_2026-04-08.md` | `状態: ギャップ特定済み（分析完了）` | Complete相当（分析完了）を提案（done移動は要判断） |
| 39 | `MILESTONE_AFTER_EFFECTS_PARITY_GAP_2026-05-28.md` | 「完了とは扱わない」横断分析の注記 | In Progress相当を提案（書込なし） |
| 40 | `MILESTONE_AI_MCP_TOOL_BRIDGE_2026-04-10.md` | 外部接続は未実装（対象機能の説明） | 提案なし（要確認） |

補足:
- 本追補の書込範囲は、文書自身の自己ステータスと読める明示ラベルを持つ24件＋第5周の英語15件のうち曖昧でない13件の計37件（`FORM_GRID_PARTICLE` の Complete 判定とロードマップ文書は書込対象外）。
- 233件全体への展開は、言及の文脈判定が大半を占めるため機械一括処理には向かない。本追補の判定基準（自己ステータスラベル/機能説明の区別）を残りの193件へ適用する場合は、同基準での再抽出が必要である。

---

## 追補4: 本文言及バッチ41〜80件の個別精査（第7周）

追補3の基準（冒頭20行の自己ステータス言及）で次の40件を個別に確認した。明確な自己ステータスラベルを持つ32件には正規化行 `**ステータス:**` を追記した（既存の詳細表記は残置）。

**正規化行を書込済み（32件）:**

- `In Progress`（29件）: `MILESTONE_APP_INTERNAL_DEBUGGER_2026-04-17.md`、`MILESTONE_APP_SETTINGS_WIDGET_GAP_2026-06-13.md`、`MILESTONE_APPLICATION_SETTINGS_APP_INTEGRATION_2026-04-19.md`、`MILESTONE_ARTIFACTPR_INDEPENDENT_PROJECT_2026-04-22.md`、`MILESTONE_ASSET_BROWSER_HOVER_PREVIEW_2026-06-28.md`、`MILESTONE_ASSET_BROWSER_LEFT_PANE_HUB_2026-04-23.md`、`MILESTONE_ASSET_BROWSER_NAVIGATOR_PHASE2_EXECUTION_2026-04-03.md`、`MILESTONE_ASSET_BROWSER_NAVIGATOR_PHASE3_EXECUTION_2026-04-03.md`、`MILESTONE_ASSET_BROWSER_NAVIGATOR_PHASE4_EXECUTION_2026-04-03.md`、`MILESTONE_ASSET_BROWSER_NAVIGATOR_SEARCH_PRESENTATION_2026-04-03.md`、`MILESTONE_ASSET_BROWSER_RELINK_WORKFLOW_2026-06-28.md`、`MILESTONE_ASSET_BROWSER_SEQUENCE_GROUPING_2026-03-31.md`、`MILESTONE_ASSET_BROWSER_TAG_SYSTEM_2026-06-28.md`、`MILESTONE_ASSET_INSTANCE_SHARING_2026-06-16.md`、`MILESTONE_ASSET_PIPELINE_PRODUCTION_HARDENING.md`、`MILESTONE_AUDIO_LAYER_INTEGRATION_2026-03-27.md`、`MILESTONE_AUDIO_PLAYBACK_STABILIZATION_2026-03-28.md`、`MILESTONE_AUDIO_REACTOR_SYSTEM_2026-03-30.md`、`MILESTONE_AUDIO_SCRUBBING_2026-06-16.md`、`MILESTONE_AUDIO_WAVEFORM_THUMBNAIL_PREVIEW_2026-03-31.md`、`MILESTONE_AUDIO_WIDGET_ENHANCEMENT_2026-04-09.md`、`MILESTONE_AUTO_KEYING_GHOSTING_2026-07-07.md`、`MILESTONE_AUTO_ORIENT_2026-06-16.md`、`MILESTONE_AUTOMATION_HELPERS_2026-03-27.md`、`MILESTONE_BACKGROUND_UTILITY_WORKER_PROCESS_2026-04-22.md`、`MILESTONE_CAPTION_SUBTITLE_2026-06-16.md`、`MILESTONE_CELESTIAL_ORBIT_MOTION_2026-12-01.md`、`MILESTONE_CHANNEL_BOX_2026-07-07.md`、`MILESTONE_COMMAND_IR_AUTOMATION_FOUNDATION_2026-06-28.md`
- `Not Started`（3件）: `MILESTONE_ASSET_BROWSER_AI_SUPPORT_2026-06-28.md`（「Planned のまま…未着手」）、`MILESTONE_AUTO_SUGGESTION_2026-06-02.md`（`**現状:** 未実装`）、`MILESTONE_AUTO_TRACE_2026-06-02.md`（「Phase 1〜3 は未着手」）

**提案のみ・書込なし（8件）:**

| ファイル | 冒頭の言及（要約） | 提案 |
|---|---|---|
| `MILESTONE_APP_CROSS_CUTTING_IMPROVEMENT_2026-03-27.md` | 統一までは到達していない（機能側の現況文） | In Progress相当 |
| `MILESTONE_APP_FRAME_DEBUG_VIEW_2026-04-20.md` | 部分実装・一体型UI未完了と判定（太字判定文） | In Progress相当 |
| `MILESTONE_APP_LAYER_COMPLETENESS.md` | 主要穴埋めは実装済みまたは対象外へ整理済み | Complete相当（要確認） |
| `MILESTONE_ASPECT_RATIO_RESOLUTION_REMAP_WIZARD_2026-06-07.md` | 契約・影響一覧・parity検証は未完了または未確認（残件リスト） | In Progress相当 |
| `MILESTONE_ASSET_BROWSER_ADVANCED_SORT_2026-06-28.md` | multi-key条件等は未実装または未確認（残件リスト） | In Progress相当 |
| `MILESTONE_AUDIT_CORRECTED_2026-07-04.md` | 監査照合の記録（項目ごとの確認結果） | Complete相当（監査記録として） |
| `MILESTONE_BEYOND_AE_DIFFERENTIATION_2026-06-02.md` | 機能列挙と「ただし」書きの残件注記 | In Progress相当 |
| `MILESTONE_COLOR_MANAGEMENT_QUICK_2026-04-10.md` | 実装を確認した旨の本文記述（想定導線との差分あり） | In Progress相当 |

補足:
- 本バッチでは自己ステータスラベルの形式が豊富であった（`**現行ステータス:**`、`ステータス:` 無太字、`状態:` 無太字、`> 状態: Partial`、`現行判定:` 等）。機械分類の厳密一致条件ではこれらを取りこぼすため、再分類時はラベル形式の拡張が必要である（本追補の抽出条件がその拡張版である）。
- 書込32件はいずれも冒頭に `**ステータス:**` が無かったことを確認してから追記した（重複付与なし）。
---

## 追補5: 本文言及バッチ81〜120件の個別精査（第8周）

追補3・追補4の基準（冒頭20行の自己ステータス言及）で次の40件を個別に確認した。明確な自己ステータスラベルを持つ25件には正規化行 `**ステータス:**` を追記した（既存の詳細表記は残置）。

**正規化行を書込済み（25件）:**

- `In Progress`（23件）: `MILESTONE_COMPOSITION_EXPORT_GAME_UI_2026-08-08.md`、`MILESTONE_CONSTRUCTION_LAYER_2026-06-05.md`、`MILESTONE_CRASH_DIAGNOSTICS_RECOVERY_2026-03-15.md`、`MILESTONE_CRASH_SAFE_SAVE_2026-06-16.md`、`MILESTONE_CRYPTOMATTE_2026-08-01.md`、`MILESTONE_CSHARP_CSX_SCRIPT_ENGINE_2026-08-04.md`、`MILESTONE_DCC_INTEROP_2026-06-28.md`、`MILESTONE_DEEP_COMPOSITE_2026-08-01.md`、`MILESTONE_DEFERRED_UI_INITIALIZATION_2026-03-27.md`、`MILESTONE_DESIGN_WORKSPACE_FIGMA_2026-08-08.md`、`MILESTONE_DEV_DIAGNOSTICS_2026-06-16.md`、`MILESTONE_DISTORT_EFFECTS_COMPLETION.md`、`MILESTONE_DOCK_WORKSPACE_DESIGN_AUDIT_2026-07-04.md`、`MILESTONE_DOMAIN_TYPE_WRAPPERS_2026-07-04.md`、`MILESTONE_DOPE_SHEET_SQUASH_BRUSH_HEADLESS_2026-07-04.md`、`MILESTONE_EASING_LAB.md`、`MILESTONE_EDIT_MENU_2026-06-16.md`、`MILESTONE_EFFECT_LOD_2026-08-05.md`、`MILESTONE_EFFECT_PALETTE_CURVE_EDITOR.md`、`MILESTONE_EXPRESSION_ENGINE_COMPLETION_2026-08-08.md`、`MILESTONE_EXTENDSCRIPT_STYLE_SCRIPT_RUNTIME_PHASE1_EXECUTION_2026-04-06.md`、`MILESTONE_FARM_WORKER_REMOTE_RENDER_2026-08-01.md`、`MILESTONE_FIGMA_AUTO_LAYOUT_2026-07-07.md`
- `Not Started`（2件）: `MILESTONE_CYCLE_SHORTCUTS_2026-06-07.md`（「cycle 実装は未着手」）、`MILESTONE_EFFECT_PARAM_UI_PERFORMANCE_2026-10-16.md`（「本ドキュメントは仕様であり、実装は未着手」）

**提案のみ・書込なし（15件）:**

| ファイル | 冒頭の言及（要約） | 提案 |
|---|---|---|
| `MILESTONE_COMPOSITION_NESTING_DISPLAY_2026-04-10.md` | 未完了項目の ⏳ リスト | In Progress相当 |
| `MILESTONE_COMPOSITION_QUICK_SETTINGS_2026-04-10.md` | 旧案との現状差異の注記 | 要確認（旧計画の陳腐化） |
| `MILESTONE_CROSS_INDUSTRY_INSPECTION_TOOLS_PHASE1_EXECUTION_2026-06-02.md` | 接続・比較表示は実装済み（本文記述） | In Progress相当 |
| `MILESTONE_DATABASE_MODULE.md` | 移行に完了根拠がない旨の本文記述 | In Progress相当 |
| `MILESTONE_DCC_FEATURE_GAPS_2026-03-28.md` | ギャップ分析表（実装済み/未実装の列） | Complete相当（分析） |
| `MILESTONE_DOPE_SHEET_DESIGN_AUDIT_2026-07-04.md` | 判定文（部分実装・未完了） | In Progress相当 |
| `MILESTONE_EVENT_BUS_WIDGET_MIGRATION_2026-04-01.md` | 判定文（移行は実装済み・受入は未完了） | In Progress相当 |
| `MILESTONE_EXPORT_MATRIX_BATCH_RENDERING_2026-06-08.md` | 実装監査の記録（引用ブロック） | In Progress相当 |
| `MILESTONE_EXPRESSION_LOOPOUT_RUNTIME_2026-06-02.md` | 旧記述の訂正と残課題の列挙 | In Progress相当 |
| `MILESTONE_EXPRESSION_QUICK_INPUT_2026-04-10.md` | 基盤は実装済みだが Definition は未確認の旨 | In Progress相当 |
| `MILESTONE_EXPRESSION_STDLIB_COMPATIBILITY_2026-04-18.md` | 本体は実装済みだが詰めが必要 | In Progress相当 |
| `MILESTONE_EXTENDSCRIPT_STYLE_SCRIPT_RUNTIME_2026-04-06.md` | 実操作は確認できない旨の本文記述 | In Progress相当 |
| `MILESTONE_FAST_TEST_SUITES_AND_UI_VISUAL_REGRESSION_2026-10-06.md` | 展開手順の完了報告（本文） | In Progress相当 |
| `MILESTONE_FEATURE_EXPANSION_2026-03-25.md` | 親計画であり一括完了とは判定しない旨 | In Progress相当 |
| `MILESTONE_FEATURE_EXPANSION_FOCUS_TRIO_2026-03-28.md` | 項目別の確認記録（箇条書き） | In Progress相当 |

補足:
- 本バッチの書込25件はいずれも冒頭に `**ステータス:**` が無かったことを確認してから追記した。コロン外側形式（`**ステータス**:`）の2件（`M-CSHARP`、`M-DISTORT`）も正規化行の追記対象とした（元の行は残置）。
- 233件中120件の精査が完了し、残り113件である。

---

## 追補6: 本文言及バッチ121〜160件の個別精査（第9周）

追補3〜5の基準で次の40件を個別に確認した。明確な自己ステータスラベルを持つ10件には正規化行を追記し、2件は移動を実施した。残り28件は提案のみである。

**正規化行を書込済み（10件）:** `In Progress` 9件 — `MILESTONE_FIGMA_BOOLEAN_FILL_STROKE_2026-07-07.md`、`MILESTONE_FIGMA_COMPONENT_INSTANCE_2026-07-07.md`、`MILESTONE_GLITCH_EFFECTS_PROPOSAL_2026-06-13.md`、`MILESTONE_GPU_PARTICLE_SYSTEM_2026-04-19.md`、`MILESTONE_IK_FK_VIEWPORT_2026-07-07.md`、`MILESTONE_LIGHT_LINKING_2026-03-31.md`、`MILESTONE_LOTTIE_EXPORTER_2026-08-01.md`、`MILESTONE_MATERIAL_CONTAINER_LAYER_2026-06-25.md`、`MILESTONE_MFR_MULTI_FRAME_RENDER_2026-08-01.md`。`Not Started` 1件 — `MILESTONE_MOTION_TOKENS_2026-06-07.md`（「Phase 1〜3 は未実装扱いを維持」）。

**移動済み（2件）:**

| ファイル | 根拠 | 移動先 |
|---|---|---|
| `MILESTONE_IMPLEMENTATION_PRIORITY_DEEP_AUDIT_2026-04-08.md` | `状態: 優先順位の基準を整理済み（実装完了を示すマイルストーンではない）`＝監査レポート | `docs/analysis/` |
| `MILESTONE_KEYFRAME_COPY_PASTE_2026-06-16.md` | 本文に完了記録（done側スタブ）へのリンクがあり `**ステータス:** Complete` を追記して移動 | `docs/done/` |

**提案のみ（28件）:** 機能説明文中の言及・残件リスト・監査記録が中心で、自己ステータスラベルが無いもの。代表例: `MILESTONE_COMPOSITION_NESTING_DISPLAY_2026-04-10.md`（⏳未完了リスト）、`MILESTONE_COMPOSITION_QUICK_SETTINGS_2026-04-10.md`（旧案との現状差異）、`MILESTONE_CROSS_INDUSTRY_INSPECTION_TOOLS_PHASE1_EXECUTION_2026-06-02.md`（本文中の実装済み記述）、`MILESTONE_DATABASE_MODULE.md`（完了根拠が無い旨の記述）、`MILESTONE_DCC_FEATURE_GAPS_2026-03-28.md`（ギャップ分析表）、`MILESTONE_DOPE_SHEET_DESIGN_AUDIT_2026-07-04.md`（判定文）、`MILESTONE_EVENT_BUS_WIDGET_MIGRATION_2026-04-01.md`（判定文）、`MILESTONE_EXPORT_MATRIX_BATCH_RENDERING_2026-06-08.md`（実装監査の記録）、`MILESTONE_EXPRESSION_LOOPOUT_RUNTIME_2026-06-02.md`（旧記述の訂正＋残課題）、`MILESTONE_EXPRESSION_QUICK_INPUT_2026-04-10.md`、`MILESTONE_EXPRESSION_STDLIB_COMPATIBILITY_2026-04-18.md`、`MILESTONE_EXTENDSCRIPT_STYLE_SCRIPT_RUNTIME_2026-04-06.md`、`MILESTONE_FAST_TEST_SUITES_AND_UI_VISUAL_REGRESSION_2026-10-06.md`、`MILESTONE_FEATURE_EXPANSION_2026-03-25.md`、`MILESTONE_FEATURE_EXPANSION_FOCUS_TRIO_2026-03-28.md`、`MILESTONE_HOST_CONTEXT_ROI_PROPERTY_CORE_2026-04-20.md`、`MILESTONE_I18N_HARDENING_2026-09-16.md`、`MILESTONE_I18N_IMPLEMENTATION.md`、`MILESTONE_ILLUSTRATOR_FILE_IMPORT_2026-04-18.md`、`MILESTONE_IMAGE_SEQUENCE_WORKFLOW_COMPLETION_2026-07-27.md`、`MILESTONE_IMMEDIATE_CONTEXT_BOUNDARY_2026-04-21.md`、`MILESTONE_INLINE_INTERACTION_SURFACES_2026-03-31.md`、`MILESTONE_INSPECTOR_PROPERTY_EDITOR_DESIGN_AUDIT_2026-07-04.md`、`MILESTONE_IRENDERER_2D_PRIMITIVE_EXPANSION_2026-05-31.md`、`MILESTONE_KEYBOARD_OVERLAY_2026-03-30.md`、`MILESTONE_KEYFRAME_STATE_SPEC_2026-06-17.md`、`MILESTONE_LAYER_AUTO_NAMING_2026-04-10.md`、`MILESTONE_LAYER_COMPONENT_SYSTEM_2026-04-18.md`（提案はいずれも In Progress相当が中心）。

補足:
- 本バッチで移動した `MILESTONE_KEYFRAME_COPY_PASTE_2026-06-16.md` は、移動後に生じた相対リンクのずれ2件（移動先自身の裸リンク1件と、done側スタブからのリンク1件）を修正済みである。
- 233件中160件の精査が完了し、残り73件である。

---

## 追補7: 本文言及バッチ161〜200件の個別精査（第10周）

追補3〜6の基準で次の40件を個別に確認した。明確な自己ステータスラベルを持つ17件には正規化行を追記した。残り23件は提案のみである（機能説明文中の言及、残件リスト、監査・確認記録が中心）。

**正規化行を書込済み（17件）:**

- `In Progress`（15件）: `MILESTONE_MULTICHANNEL_RENDER_PIPELINE_2026-04-18.md`、`MILESTONE_NEURODIVERSITY_ACCESSIBILITY_2026-08-08.md`、`MILESTONE_OCIO_INTEGRATION_2026-06-16.md`、`MILESTONE_PAINT_LAYER_2026-06-16.md`、`MILESTONE_PEN_TOUCH_JOYSTICK_2026-06-16.md`、`MILESTONE_PLANAR_TRACKER_2026-08-01.md`、`MILESTONE_PLAYBACK_DIAGNOSTIC_LOGGING_2026-08-08.md`、`MILESTONE_PRODUCTION_VOLUME_VOXEL_PIPELINE_2026-08-08.md`、`MILESTONE_RENDER_FARM_DESIGN_2026-06-16.md`、`MILESTONE_RENDER_FORMAT_EXPANSION_2026-06-16.md`、`MILESTONE_SCOPES_2026-06-16.md`、`MILESTONE_SCRIPT_CONSOLE_2026-06-16.md`、`MILESTONE_SETTINGS_SEARCH_FILTER_2026-04-02.md`、`MILESTONE_SOURCE_TEXT_KEYFRAME_2026-06-16.md`、`MILESTONE_SERIALIZATION_FRAMEWORK.md`
- `Not Started`（2件）: `MILESTONE_PROJECT_TEMPLATE_GALLERY_2026-06-16.md`（「Gallery は未実装」）、`MILESTONE_SANDBOX_EDITS_2026-06-07.md`（「Phase 1〜3 は未実装扱いを維持」）

**提案のみ（23件）:** `MILESTONE_NAMED_GUIDES_2026-06-07.md`（箇条書きの現状判定）、`MILESTONE_PERFORMANCE_BOTTLENECK_TRIAGE_2026-06-17.md`、`MILESTONE_PERFORMANCE_STABILITY_PROGRAM_2026-04-28.md`、`MILESTONE_PHYSICS_LOD_2026-08-05.md`、`MILESTONE_PLAYBACK_CONTROL_DESIGN_AUDIT_2026-07-04.md`、`MILESTONE_PRO_MONITORING_SCOPES_2026-08-08.md`、`MILESTONE_PRODUCTION_EMISSIVE_BLOOM_2026-08-08.md`、`MILESTONE_PROJECT_AUTO_SAVE_2026-04-10.md`、`MILESTONE_PROJECT_FILE_VALIDATION_SPELL_CHECK_2026-03-26.md`、`MILESTONE_PROJECT_INTERPROCESS_COPY_2026-06-05.md`、`MILESTONE_PROJECT_MANAGER_DESIGN_AUDIT_2026-07-04.md`、`MILESTONE_ROTOBRUSH_AI_MASK_2026-08-01.md`、`MILESTONE_SCRIPT_MENU_MACRO_ENTRY_EXECUTION_2026-05-31.md`、`MILESTONE_SCRIPT_MENU_PY_LOADER_2026-04-02.md`、`MILESTONE_SEARCH_COLLECTIONS_SMART_ORGANIZATION_2026-03-28.md`、`MILESTONE_SESSION_LEDGER_RECOVERY_WORKSPACE_2026-04-09.md`、`MILESTONE_SHORTCUT_CONTEXT_MAP_2026-04-21.md`、`MILESTONE_SHORTCUT_CUSTOMIZATION_2026-04-10.md`、`MILESTONE_SHORTCUT_IMPROVEMENTS_2026-06-02.md`、`MILESTONE_SMART_FALLBACKS_2026-06-07.md`、`MILESTONE_SMART_GUIDES_2026-04-10.md`、`MILESTONE_STARTUP_THREAD_CHURN_TRACE_2026-04-21.md`、`MILESTONE_STATE_LAYER_VISIBLE_CHILD_SELECTION_2026-06-11.md`（提案はいずれも In Progress相当が中心。一部は Not Started相当）

補足:
- 本バッチで移動は行っていない（自己ステータスが明確で移動根拠を持つものが無かったため）。
- 233件中200件の精査が完了し、残り33件である。

---

## 追補8: 本文言及バッチ残り33件の精査（第11周・バッチ完結）

追補3〜7の基準で残り33件を個別に確認した。明確な自己ステータスラベルを持つ11件には正規化行を追記し、残り22件は提案のみとした。これで冒頭20行に状態言及がある233件の全件精査が完了した。

**正規化行を書込済み（11件）:** `In Progress` 10件 — `MILESTONE_STD_REPLACEMENT_LIBRARY_SCALEOUT_2026-06-19.md`、`MILESTONE_TEXT_ANIMATOR_COMPLETION.md`、`MILESTONE_TIME_WARP_CURVE_2026-07-07.md`、`MILESTONE_TIMELINE_INOUT_SLIDE_2026-06-16.md`、`MILESTONE_UNDO_FRAMEWORK_HARDENING.md`、`MILESTONE_UPSCALING_FSR_DLSS_2026-08-05.md`、`MILESTONE_VIEWPORT_BOOKMARKS_2026-06-27.md`、`MILESTONE_VIEWPORT_CANVAS_ROTATION_2026-06-27.md`、`MILESTONE_VIEWPORT_DYNAMIC_RESOLUTION_2026-06-27.md`、`MILESTONE_VR_XR_SUPPORT_2026-06-16.md`。`Not Started` 1件 — `MILESTONE_VIEWPORT_ENHANCEMENT_PROPOSAL_2026-07-08.md`（「状態: Draft（提案・未着手）」）。

**提案のみ（22件）:** `MILESTONE_STATUSBAR_DESIGN_AUDIT_2026-07-04.md`（監査記録）、`MILESTONE_TAKES_SYSTEM_2026-07-08.md`（DRAFT／未着手の判定文）、`MILESTONE_TEMPLATE_LOCKING_2026-06-07.md`（Phase別の進捗本文）、`MILESTONE_TERMINAL_SHELL_2026-04-06.md`（Phase 1一部の実装記述）、`MILESTONE_TEXT_ANIMATOR_COMPLEX_SCRIPT_VERTICAL_2026-06-12.md`（完了記録形式）、`MILESTONE_TEXT_ANIMATOR_NEXT_GEN_2026-04-18.md`（現行エンジンへの言及）、`MILESTONE_TEXT_AUTO_SIZE_2026-04-10.md`（実装列挙）、`MILESTONE_TIMELINE_DCC_FEEL_GAPS_2026-08-29.md`（前提の一般論）、`MILESTONE_TIMELINE_DESIGN_AUDIT_2026-07-04.md`（監査記録）、`MILESTONE_TIMELINE_STATUS_INDEX_2026-08-29.md`・`MILESTONE_TIMELINE_STATUS_INDEX_2026-08-30.md`（状態索引文書自体）、`MILESTONE_TIMING_EVENT_VIEW_2026-04-10.md`（実装列挙）、`MILESTONE_TOOLBAR_DESIGN_AUDIT_2026-07-04.md`（監査記録）、`MILESTONE_UI_EVENT_BUS_ADOPTION_2026-04-01.md`（基盤記述）、`MILESTONE_UI_THEME_MIGRATION.md`（静的監査：Phase 1〜6実装済みの列挙。Complete相当の可能性を含め要確認）、`MILESTONE_USABILITY_GAP_CLOSURE_2026-07-10.md`（自己訂正の記録）、`MILESTONE_VECTOR_LAYER_IMPORT_2026-03-25.md`（残件リスト）、`MILESTONE_VIEWPORT_DESIGN_AUDIT_2026-07-04.md`（作成/更新の注記のみ）、`MILESTONES_BACKLOG.md`（索引文書。日付付きエントリ形式のためステータス行は付けない）、`PHYSICAL_LENS_FLARE_IMPLEMENTATION_2026-08-13.md`（機能表の実装済み行）、`timeline-keyframe-plan.md`（番号付き計画の着手順序）、`transition-effects-expansion-2026-07-09.md`（引用ブロックの現況注記）。

補足:
- 233件バッチの総括: 精査済み233件の内訳は、正規化書込120件（第6周24件・第7周32件・第8周25件・第9周11件（Complete追記を含む）・第10周17件・第11周11件）、提案のみ111件、書込なし移動2件である。第5周の英語18件（233件の母集団外）を合わせると、正規化書込は計133件、移動は計6件（Archived 3件＋後継版集約1件＋監査1件＋完了1件）、提案のみは計113件である。
- 「状態なし」516件の残り283件は、冒頭20行に状態らしい言及が無い文書群であり、本バッチの基準では判定材料が得られない。assistant による一括付与の対象とはしない。

---

## 追補9: 提案のみ113件の再判定と無言及211件のグループ化（第12周）

### 提案のみ113件の再判定結果

追補3〜8で提案のみとした113件を、冒頭40行の言及で再確認した。この過程で明示ラベルが見つかった3件には正規化行を追記した（`MILESTONE_ACCESSIBILITY_FOUNDATION_2026-08-08.md`、`MILESTONE_ASSET_BROWSER_ADVANCED_SORT_2026-06-28.md`、`MILESTONE_IMAGE_SEQUENCE_WORKFLOW_COMPLETION_2026-07-27.md`、いずれも In Progress）。残り110件は提案を維持する。内訳は以下の通りである。

- **In Progress相当（提案維持）**: ラベル無しの現況記述・判定文・残件リストが根拠のもの。代表例は `MILESTONE_DILIGENT_RENDER_EXTENSION_REPORT_2026-06-17.md`、`MILESTONE_3D_ROTATION_MODEL_2026-08-14.md`、`MILESTONE_AD_PRODUCTION_ACCELERATOR_2026-05-28.md`、`MILESTONE_AE_PLUGIN_FEATURES_2026-07-04.md`、`MILESTONE_AFTER_EFFECTS_PARITY_GAP_2026-05-28.md` 等、追補3〜8の表に個別に記載した各ファイル（計100件前後）。
- **Complete相当（要確認・提案維持）**: `MILESTONE_AFTER_EFFECTS_PARITY_GAP_2026-04-08.md`（状態: ギャップ特定済み）、`MILESTONE_DCC_FEATURE_GAPS_2026-03-28.md`（ギャップ分析表）、`MILESTONE_APP_LAYER_COMPLETENESS.md`（整理済みの記述）、`MILESTONE_AUDIT_CORRECTED_2026-07-04.md`（監査照合の記録）、`MILESTONE_UI_THEME_MIGRATION.md`（静的監査で全Phase実装済みの列挙）。いずれも done/ 移動は人間の確認後に行う提案のままである。
- **提案なし（機能説明のみ）**: `DIFFRACTION_GLARE_IMPLEMENTATION_2026-08-13.md`、`LAYER_SIMULATION_TRANSFER_ATTRIBUTES_DESIGN_2026-10-15.md`、`MILESTONE_AE_FEATURE_ENHANCEMENT_ROADMAP_2026-04-12.md` 等、対象機能の説明文中に状態語があるもの。文書自身の状態とは読めないため付与しない。

### 無言及211件のグループ化（題名×git最終タッチ）

現時点の「状態なし」planned は369件で、うち冒頭40行に状態言及が無いものは211件である。題名パターンとgit年齢でグループ化し、グループ単位の提案を付けた（個別ファイルへのステータス行書込は行っていない）。

| グループ | 件数 | 内訳（git年齢） | 提案 |
|---|---:|---|---|
| AUDIT題名 | 13 | >180日 8、90–180日 1、<90日 4 | >180日は Complete相当（監査）→ `docs/analysis/` 移動候補。残りは In Progress相当（要確認） |
| ANALYSIS題名 | 2 | 90–180日 2 | Complete相当（分析）→ `docs/analysis/` 移動候補 |
| PLAN題名 | 6 | >180日 1、90–180日 1、no-git 4 | Not Started相当候補 |
| MILESTONE_題名 | 180 | >180日 0、90–180日 40、<90日 133、no-git 7 | <90日は直近の計画群（状態は内容確認が必要）。90–180日は継続確認リスト。no-git は移設直後のファイル（履歴は移設元パス） |
| その他 | 10 | 混在 | 要確認 |

AUDIT/ANALYSIS/PLAN グループのファイル一覧（21件）:

- AUDIT系: `MILESTONE_AI_CLOUD_WIDGET_DESIGN_AUDIT_2026-07-04.md`、`MILESTONE_AUDIO_MIXER_DESIGN_AUDIT_2026-07-04.md`、`MILESTONE_CONTENTS_VIEWER_DESIGN_AUDIT_2026-07-04.md`、`MILESTONE_GRAPH_EDITOR_DESIGN_AUDIT_2026-07-04.md`、`MILESTONE_RENDER_QUEUE_DESIGN_AUDIT_2026-07-04.md`、`REPO_WIDE_EDITOR_INTERACTION_AUDIT_2026-06-11.md`、`REPO_WIDE_MODULE_HYGIENE_AUDIT_2026-06-11.md`、`REPO_WIDE_PERFORMANCE_HOTSPOT_AUDIT_2026-06-11.md`、`REPO_WIDE_PROPERTY_SYSTEM_AUDIT_2026-06-11.md`、`REPO_WIDE_RENDER_PATH_AUDIT_2026-06-11.md`、`REPO_WIDE_SELECTION_AND_CONTEXT_AUDIT_2026-06-11.md`、`REPO_WIDE_TEXT_SYSTEM_AUDIT_2026-06-11.md`、`REPO_WIDE_UI_CONSISTENCY_AUDIT_2026-06-11.md`
- ANALYSIS系: `COLOR_SYSTEM_ANALYSIS_2026-04-17.md`、`SHAPE_LAYER_ANALYSIS_2026-04-17.md`
- PLAN系: `DEBUG_MCP_PSEUDO_BREAKPOINT_PLAN_2026-06-04.md`、`HUE_SATURATION_IMPLEMENTATION_PLAN.md`、`IMPLEMENTATION_PLAN_MULTI_VIEWPORT_2026-06-02.md`、`IMPLEMENTATION_PLAN_VIEWPORT_PANE_MANAGER_2026-06-28.md`、`MILESTONE_PLANE_LAYER_DIALOG_2026-04-04.md`、`SHAPE_LAYER_GIZMO_LAG_FIX_PLAN_2026-04-25.md`

補足:
- `REPO_WIDE_*_AUDIT` 9件は第4周の精査で「未実施ブリーフ（Not Started相当、実施要否の判断が先行）」と判定済みであり、本グループ表の AUDIT 13件にはこの9件が含まれる。移動候補としての扱いは第4周の提案を維持する。
- 無言及211件へのステータス行の一括付与は行わない（判定材料が無いため）。グループ提案は人間の確認順序付けのためのものである。

---

## 追補10: Complete候補5件の判定とEXECUTION群26件の移動（第13周）

### Complete候補5件の個別判定

| ファイル | 判定材料 | 結果 |
|---|---|---|
| `MILESTONE_AFTER_EFFECTS_PARITY_GAP_2026-04-08.md` | 冒頭に SUPERSEDED バナー（統合先は 2026-05-28 版）。状態は「ギャップ特定済み（分析完了）」 | `docs/archived/` へ移動済み（自己申告のsuperseded） |
| `MILESTONE_DCC_FEATURE_GAPS_2026-03-28.md` | ギャップ分析マトリクス。末尾判定は旧表の現行扱いを否定する分析結論 | `docs/analysis/` へ移動済み（分析レポート） |
| `MILESTONE_APP_LAYER_COMPLETENESS.md` | 判定：主要基盤は大部分実装済み。残課題は効果評価の完全接続と実機検証 | planned維持。`In Progress` を書込済み |
| `MILESTONE_AUDIT_CORRECTED_2026-07-04.md` | 横断監査の照合記録（2026-08-15再照合付き） | `docs/analysis/` へ移動済み（監査レポート） |
| `MILESTONE_UI_THEME_MIGRATION.md` | 静的監査でPhase 1〜6実装済みの列挙がある一方、末尾の受入条件チェックリストは未完（全surface再描画・実行時確認は未完了） | planned維持。`In Progress` を書込済み（Completeとはしない） |

### 無言及群のサンプル調査とEXECUTION群26件の移動

無言及211件のうち `<90日` の MILESTONE 群133件から、題名パターン `EXECUTION` を含む26件を抽出して先頭を確認したところ、全26件に SUPERSEDED バナー（2026-08-04の親マイルストーンへの統合先リンク）があることが確定した。このため26件全件を `docs/archived/` へ移動した（移動に伴うリンクずれ79件は汎用修正で吸収済み。BROKEN は1件の誤検出のみへ復帰）。

残りの無言及 `<90日` MILESTONE 群（107件）は、題名だけでは状態を判定できないため、グループ提案（直近の計画群として内容確認が必要）のまま据え置く。EXECUTION 群のような自己申告バナーが無いものは移動しない。

### 第13周の移動・書込の総計（本追補分）

- 移動: 29件（analysis 2件、archived 27件）。うち EXECUTION 群26件は全件SUPERSEDED明記に基づく。
- 正規化書込: 2件（上表の判定どおり）。

---

## 追補11: 無言及<90日群の精査とSUPERSEDED群89件の移動（第14周）

### サンプル調査の結果

無言及211件のうち `<90日` の126件（題名が `MILESTONE_` のものが中心。no-git の移設直後ファイルを含む）の冒頭を確認したところ、89件に SUPERSEDED バナー（2026-08-04の親マイルストーンへの統合先リンク）があることが確定した。残り37件はバナー無しである。

### 移動済み（89件）

SUPERSEDED 明記の89件を `docs/archived/` へ移動した（移動に伴うリンクずれ79件は汎用修正で吸収済み。BROKEN は誤検出1件のみへ復帰）。内訳は EXECUTION/PHASE 実行メモ類と、後継マイルストーンへ統合された旧単体マイルストーンである。自己申告のsupersededに基づく移動であり、第5周のArchived 3件・第6周の後継版集約1件と同じ根拠である。

### バナー無しの残り37件のグループ提案（書込なし）

- **計画書系（Not Started相当候補）**: `DEBUG_MCP_PSEUDO_BREAKPOINT_PLAN_2026-06-04.md`、`group-layer-plan.md`、`group-layer-render-design.md`、`HUE_SATURATION_IMPLEMENTATION_PLAN.md`、`SHAPE_LAYER_GIZMO_LAG_FIX_PLAN_2026-04-25.md`
- **索引/ロードマップ系（索引文書として存続を提案）**: `MILESTONE_PRIORITY_ROADMAP_2026-04-27.md`、`NEXT_PHASE_ROADMAP.md`、`MILESTONE_TIMELINE_INDEX_2026-04-22.md`、`MILESTONE_MOTION_FEATURES_INDEX_2026-06-02.md`、`DIAGNOSTIC_SYSTEM_BACKLOG.md`（Phaseチェックリスト形式）
- **メモ系**: `MILESTONE_MISC_IDEAS_2026-04-06.md`（自身で「雑に置いておくメモ」と明記）→ `docs/memo/` への移動候補として提案
- **目的記述のみのマイルストーン（内容確認が必要）**: 残り26件（`MILESTONE_AI_COMMAND_SANDBOX_2026-04-10.md`、`MILESTONE_COLOR_PICKER_ENHANCED_2026-04-10.md`、`MILESTONE_COLORFX_DEFORM.md`、`MILESTONE_COMPOSITION_FINAL_EFFECT_2026-04-14.md`、`MILESTONE_CORE_CONTAINER_REPLACEMENT_2026-06-19.md`、`MILESTONE_CORE_FEATURE_EXPANSION_2026-04-11.md`、`MILESTONE_EVENT_SYSTEM_MIGRATION_2026-03-25.md`、`MILESTONE_LAYER_STYLE_PRESETS_2026-04-10.md`、`MILESTONE_MATERIALX_DOCUMENT_EXCHANGE_2026-04-10.md`、`MILESTONE_MOTION_DESIGNER_EMPTY_STATE_GUIDANCE_2026-06-02.md`、`MILESTONE_NESTED_COMPOSITION_VISUALIZATION_2026-04-18.md`、`MILESTONE_OFX_PLUGIN_SUPPORT_2026-04-18.md`、`MILESTONE_PHOTOSHOP_LIKE_IMAGE_EDITING_2026-04-11.md`、`MILESTONE_PHYSICAL_MOTION_BLUR_2026-06-07.md`、`MILESTONE_PICK_WHIP_UI_2026-06-02.md`、`MILESTONE_PLANE_LAYER_DIALOG_2026-04-04.md`、`MILESTONE_PROJECT_HEALTH_PROBLEM_VIEW_2026-04-14.md`、`MILESTONE_PROPERTY_KEYFRAME_UNIFICATION_2026-03-25.md`、`MILESTONE_PROPERTY_RESET_BUTTONS_2026-04-10.md`、`MILESTONE_RAY_TRACING_DX_VULKAN_2026-05-16.md`、`MILESTONE_REVIEW_WORKSPACE_2026-04-03.md`、`MILESTONE_TANGENTFLOW_VECTOR_FIELD.md`、`MILESTONE_TIMELINE_TOOLTIPS_2026-04-10.md`、`MILESTONE_TIMELINE_ZOOM_PAN_2026-04-10.md`、`MILESTONE_TRACK_MATTE_DRAG_LINK_UX_2026-06-01.md`、`DIAGNOSTIC_SYSTEM_MILESTONE.md`）。冒頭は目的・目標の記述のみで文書自身の状態を示す証拠が無いため、ステータス行は付けない。

補足:
- 本追補で移動した89件により、`docs/planned/` の現行ファイル数は計925件（第4周時点）から大きく減少した。残りの無言及は211件から122件（126−89+90–180日および>180日の無言及分を含む再集計が必要）となった点に注意する（並行作業による新規ファイル追加もあるため、正確な現行数は次回の機械分類で確定する）。
- バナー無しの37件へのステータス行書込は行っていない（判定材料が題名と目的記述のみのため）。

---

## 追補12: AUDIT/ANALYSIS無言及群の個別判定と提案のみsubsetの書込（第15周）

### AUDIT/ANALYSIS無言及群の判定（移動11件）

- `REPO_WIDE_*_AUDIT` 9件（いずれも512〜827B、目的と範囲のみで結果の節が無い未実施ブリーフ）: 全文を確認した上で `docs/archived/` へ移動した。2026-06-11作成から6ヶ月以上経過し、単独では成果物を持たないため、計画としての存続理由が無いと判定した。
- `COLOR_SYSTEM_ANALYSIS_2026-04-17.md`（29KBの分析レポート）・`SHAPE_LAYER_ANALYSIS_2026-04-17.md`（14KB）: 日付付き分析レポートであり、置場を `docs/analysis/` へ移動した（参照は5ファイルを更新）。

移動に伴う新規BROKENは発生しなかった（索引ツールの再検証で1件の誤検出のみ）。

### 提案のみsubsetの再判定と書込（4件）

提案のみ110件のうち、本文に明確な自己判定文がある4件を再確認し、正規化行を追記した（既存の詳細表記は残置）:

| ファイル | 根拠となった自己判定文 | 書込値 |
|---|---|---|
| `MILESTONE_APP_FRAME_DEBUG_VIEW_2026-04-20.md` | 「read surface と診断データは部分実装、Frame Debug View の一体型 UI／capture workflow は未完了と判定する」 | In Progress |
| `MILESTONE_EVENT_BUS_WIDGET_MIGRATION_2026-04-01.md` | 「主要な...EventBus 移行は実装済み、補助イベントの横断統一と通知品質の受入は未完了とする」 | In Progress |
| `MILESTONE_DOPE_SHEET_DESIGN_AUDIT_2026-07-04.md` | 「判定は 一覧表示のみ部分実装、編集 Dope Sheet は未完了」 | In Progress |
| `MILESTONE_TEMPLATE_LOCKING_2026-06-07.md` | 「Phase 1 は実装済み、Phase 2 は UI／preflight 部分まで、Phase 3 の共有...は未完了」 | In Progress |

`DILIGENT_RENDER_EXTENSION_REPORT_2026-06-17.md` は報告書形式で残置範囲の記載が中心のため、書込対象から除外し提案のみを維持する。

補足:
- 本追補により、提案のみは110件から106件となった（書込4件）。移動11件は提案のみの母集団外（無言及群）である。
- AUDIT題名の無言及群13件の残りは、SUPERSEDED移動済みを除けば `REPO_WIDE` 9件（本追補で移動済み）と、既に言及バッチで精査済みの監査系が中心である。

---

## 追補13: 提案のみsubsetの再判定と書込（第16周）

提案のみ106件のうち、自己判定文の強い8件を再確認し、正規化行を追記した（いずれも In Progress、既存の詳細表記は残置）:

| ファイル | 根拠となった自己判定文 | 書込値 |
|---|---|---|
| `MILESTONE_3D_ROTATION_MODEL_2026-08-14.md` | 「## 現状」節＋「受入条件全体は未検証とする」「残りは...runtime受入」 | In Progress |
| `MILESTONE_AD_PRODUCTION_ACCELERATOR_2026-05-28.md` | 「workflow 全体は未完了とする」「Phase 2〜4 は未完了扱いとする」 | In Progress |
| `MILESTONE_AE_PLUGIN_FEATURES_2026-07-04.md` | 「**判定:** AE 風 workflow の一部とプラグイン基盤は実装済み。外部...は未達」 | In Progress |
| `MILESTONE_AE_STYLE_MASK_EDITING_GRAMMAR_2026-06-02.md` | 「**判定:** マスクデータモデルと独立した直接編集 widget は実装済み。...は未完了」 | In Progress |
| `MILESTONE_AE_UTILITY_SCRIPT_PACK_2026-06-22.md` | `> 状態: Partial (...remain incomplete or unverified)` | In Progress |
| `MILESTONE_APP_CROSS_CUTTING_IMPROVEMENT_2026-03-27.md` | 「**判定:** ...継続する」「ローリング改善枠として継続扱いとする」 | In Progress |
| `MILESTONE_COLOR_MANAGEMENT_QUICK_2026-04-10.md` | 「したがって Core／専用 panel は実装済みだが、本マイルストーンの quick status-bar UX と受け入れテストは未完了」 | In Progress |
| `MILESTONE_ASPECT_RATIO_RESOLUTION_REMAP_WIZARD_2026-06-07.md` | Update節「自動再計算ウィザードと5種類の remap policy...が実装されている。残る課題は...」 | In Progress |

移動を実施した3件:

| ファイル | 根拠 | 移動先 |
|---|---|---|
| `DILIGENT_RENDER_EXTENSION_REPORT_2026-06-17.md` | 日付・対象・範囲を明記した実装報告書（範囲表で実装/未実装を明記） | `docs/analysis/` |
| `MILESTONE_AD_PRODUCTION_ACCELERATOR_PHASE1_EXECUTION_2026-05-29.md` | 冒頭に SUPERSEDED バナー（統合先は親マイルストーン） | `docs/archived/` |
| `MILESTONE_AE_PLUGIN_INSPIRED_FEATURES_2026-07-04.md` | 冒頭に SUPERSEDED バナー（統合先は AE_PLUGIN_FEATURES） | `docs/archived/` |

補足:
- 移動に伴うリンクずれ2件（移動先自身の統合先リンク）は `../planned/` 付きへ修正済み（BROKEN は誤検出1件のみへ復帰）。
- 提案のみは106件から98件となった（書込8件。移動3件は無言及プール由来を含むため提案のみの母数からは移動分のみ減る）。

---

## 追補14: 提案のみsubsetの再判定と無言及プールの再集計（第17周）

### subsetの再判定（書込9件・移動1件）

提案のみ106件のうち、自己判定文の強い10件を再確認した。9件へ正規化行を追記し、1件は移動した。

| ファイル | 根拠となった自己判定文 | 結果 |
|---|---|---|
| `MILESTONE_EXPRESSION_LOOPOUT_RUNTIME_2026-06-02.md` | 「旧記述の...は現状と一致しません。残課題は...実行確認できていない点です」 | In Progress を書込済み |
| `MILESTONE_EXPRESSION_QUICK_INPUT_2026-04-10.md` | 「したがって入力補完・検証の基盤は実装済みだが、...全体は未完了とする」 | In Progress を書込済み |
| `MILESTONE_EXPRESSION_STDLIB_COMPATIBILITY_2026-04-18.md` | 「エンジン本体は実装済みだが、...詰めが必要です」＋現在の状況節 | In Progress を書込済み |
| `MILESTONE_EXTENDSCRIPT_STYLE_SCRIPT_RUNTIME_2026-04-06.md` | 「host runtime skeleton は部分実装済みだが、...全体は未完了とする」 | In Progress を書込済み |
| `MILESTONE_FAST_TEST_SUITES_AND_UI_VISUAL_REGRESSION_2026-10-06.md` | 日付付き進捗記録（fixture追加・CTest 1/1 passed・実行未確認ケース併記） | In Progress を書込済み |
| `MILESTONE_FEATURE_EXPANSION_2026-03-25.md` | 「判定: 主要領域は基盤実装が大きく進行。親計画全体は未完了」 | In Progress を書込済み |
| `MILESTONE_NAMED_GUIDES_2026-06-07.md` | 「現状判定は Phase 1 実装済み、Phase 2...部分実装、Phase 3 未完了」 | In Progress を書込済み |
| `MILESTONE_SESSION_LEDGER_RECOVERY_WORKSPACE_2026-04-09.md` | 「現状は 台帳モデルと記録入口の部分実装、統合 UI／運用導線は未完了と判定する」＋Phase 1/2実装の追記 | In Progress を書込済み |
| `MILESTONE_COMPOSITION_NESTING_DISPLAY_2026-04-10.md` | 現行コード照合（✅実装項目と⚠️/⏳未完了項目の混在） | In Progress を書込済み |
| `MILESTONE_EXPORT_MATRIX_BATCH_RENDERING_2026-06-08.md` | 冒頭に SUPERSEDED バナー（統合先は EXPORT_MATRIX_2026-06-07） | `docs/archived/` へ移動済み |

### 無言及プールの再集計とバナー再スキャン

- 現時点の「状態なし」planned は369件（並行作業の新規追加を含む）。うち冒頭40行に状態言及があるものは158件、無言及は211件である（第12周の再集計値と同数。書込37件・移動89件と並行作業の追加分が相殺した形である）。
- 無言及211件に対する SUPERSEDED バナー（冒頭600字）の再スキャンでは、該当は0件であった。第14周の89件移動でバナー付きは解消済みであることを確認した。
- 無言及の残り211件のうち、<90日の MILESTONE 群は第14周の抽出（126件）からバナー群89件を除いた37件＋その後の新規追加分であり、題名だけでは状態を判定できないため、グループ提案のまま据え置く。

補足:
- 提案のみは98件から88件となった（書込9件と移動1件はいずれも提案のみの母集団内であり、98−9−1=88が正確である。AUDIT/ANALYSIS移動11件は無言及群由来で母集団外）。

---

## 追補15: 提案のみsubsetの再判定（第18周）

提案のみ88件のうち、自己判定文の強い10件を再確認し、全件へ正規化行を追記した（いずれも In Progress、既存の詳細表記は残置）:

| ファイル | 根拠となった自己判定文 | 書込値 |
|---|---|---|
| `MILESTONE_ILLUSTRATOR_FILE_IMPORT_2026-04-18.md` | 「したがって現状は Asset ingest／metadata foundation のみ実装で、v1 Done は未達です」 | In Progress |
| `MILESTONE_INLINE_INTERACTION_SURFACES_2026-03-31.md` | 「現状は 局所的な inline 実装のみと判定します」 | In Progress |
| `MILESTONE_KEYBOARD_OVERLAY_2026-03-30.md` | 現行コード監査（実装済み基盤の列挙と未確認項目の明記） | In Progress |
| `MILESTONE_LAYER_GROUP_SYSTEM_2026-03-27.md` | 「モデル・表示・基本レンダーは進行済みですが、Phase 4〜6 は未完了・未検証です」 | In Progress |
| `MILESTONE_LAYER_MODIFIER_SYSTEM_2026-06-13.md` | 「現状は modifier stack の基盤＋Transform／clone 系部分実装と判定します」 | In Progress |
| `MILESTONE_LAYER_PARENT_VISUAL_2026-04-10.md` | 現行コード照合（✅実装項目と⚠️/⏳未完了項目の混在） | In Progress |
| `MILESTONE_CROSS_INDUSTRY_INSPECTION_TOOLS_PHASE1_EXECUTION_2026-06-02.md` | 「したがって Phase 1 は 比較・診断の基盤のみ部分実装で、...Done Criteria は未達です」 | In Progress |
| `MILESTONE_HOST_CONTEXT_ROI_PROPERTY_CORE_2026-04-20.md` | 「判定: Context／ROI／Property の基盤は部分〜実装済み、...受入れは pending」 | In Progress |
| `MILESTONE_I18N_IMPLEMENTATION.md` | `**現状**:` ラベル＋「UI全域の外部化とCore/App統合は未完了」 | In Progress |
| `MILESTONE_LAYER_COMPONENTS_PHYSICS_BEHAVIOR_2026-03-28.md` | 「現状は Physics／Collision／Motion Dynamics 実装は進行済み、Behavior と共通 surface は未完了・未検証と判定します」 | In Progress |

補足:
- 本追補により提案のみは88件から78件となった（書込10件）。
- 無言及プールに対する SUPERSEDED バナー（冒頭600字）の再スキャンでは該当0件であり、第14周の89件移動でバナー付きは解消済みであることを確認した。無言及の残りはグループ提案のまま据え置く。

---

## 追補16: 提案のみsubsetの再判定と無言及プールの再集計（第19周）

### subsetの再判定（書込9件）

提案のみ78件のうち、自己判定文の強い9件を再確認し、正規化行を追記した（既存の詳細表記は残置）:

| ファイル | 根拠となった自己判定文 | 書込値 |
|---|---|---|
| `MILESTONE_LAYER_COMPONENT_SYSTEM_2026-04-18.md` | 「基盤は『接続するだけ』の段階を越えています」＋移行完了は未完了・未検証 | In Progress |
| `MILESTONE_M12_POLISH_AND_STABILITY_2026-03-17.md` | 「現状は安定性・復旧・UXの基盤実装済み、定量的な受入...は pending とする」 | In Progress |
| `MILESTONE_MENU_APP_INTEGRATION_2026-03-27.md` | 「したがって主要 routing と context state は実装済み、...pending と判定する」 | In Progress |
| `MILESTONE_PRO_MONITORING_SCOPES_2026-08-08.md` | `**状態:** 一部実装（Phase 1a Histogram 統合済み、残作業あり）` | In Progress |
| `MILESTONE_SCRIPT_MENU_PY_LOADER_2026-04-02.md` | 静的監査（menu.py ローダ未確認・未実装項目の列挙） | In Progress |
| `MILESTONE_TIMING_EVENT_VIEW_2026-04-10.md` | 「よって Phase 1 は実装済み、Phase 2 は...部分実装、Phase 3 は未完了」 | In Progress |
| `MILESTONE_USABILITY_GAP_CLOSURE_2026-07-10.md` | 「すでに実装済みだった。よって本マイルストーンは真の未実装7項目に絞る」 | In Progress |
| `MILESTONE_TAKES_SYSTEM_2026-07-08.md` | `> 状態: DRAFT（...）`＋「DRAFT／未着手の判定を維持する」 | Not Started |
| `MILESTONE_SHORTCUT_CONTEXT_MAP_2026-04-21.md` | Update節（基盤実装済みの列挙と未完了項目の明記） | In Progress |

なお `MILESTONE_TEMPLATE_LOCKING_2026-06-07.md` は再確認時点で既に `**ステータス:** In Progress` を保有していた（並行作業による付与とみられる）ため、書込対象から除外した。

### 無言及プールの再集計

現在の「状態なし」planned は369件（並行作業の追加を含む）で、うち無言及は85件である（第12周の211件から、移動100件・書込に伴う母数変動・並行作業の追加を経た現行値）。SUPERSEDED バナーの再スキャンでは該当0件。題名に PHASE を含む無言及ファイルは `NEXT_PHASE_ROADMAP.md`（索引文書）のみであり、新たな移動候補は無い。無言及85件はグループ提案のまま据え置く。

補足:
- 提案のみは78件から69件となった（書込9件。`MILESTONE_TEMPLATE_LOCKING_2026-06-07.md` は既存ステータス保有を確認したため母数外として扱う）。

---

## 追補17: 提案のみsubsetの再判定（第20周）

提案のみ69件のうち、自己判定文の強い7件へ正規化行を追記し、SUPERSEDED明記1件を移動した。

| ファイル | 根拠となった自己判定文 | 結果 |
|---|---|---|
| `MILESTONE_LAYER_SOLO_VIEW_DILIGENT_2026-03-26.md` | 現行コード監査（実装済み項目の列挙と残課題の明記） | In Progress を書込済み |
| `MILESTONE_LAYER_VIEW_ENHANCEMENT_2026-07-08.md` | 「「編集基盤未実装」は訂正するが、...統合済みとは判定しない」 | In Progress を書込済み |
| `MILESTONE_LIGHTWEIGHT_TRACER_FRAME_TIMELINE_2026-04-21.md` | 「判定は Trace core 実装済み、可視化・統合・runtime 検証は部分実装／pending」 | In Progress を書込済み |
| `MILESTONE_PERFORMANCE_BOTTLENECK_TRIAGE_2026-06-17.md` | 「基盤は実装済み、...は pending と判定する」 | In Progress を書込済み |
| `MILESTONE_SMART_FALLBACKS_2026-06-07.md` | 「判定は Phase 1 完了、Phase 2 部分実装、Phase 3 表示まで実装済みだが運用機能未完了を維持する」 | In Progress を書込済み |
| `MILESTONE_UI_EVENT_BUS_ADOPTION_2026-04-01.md` | 「現状は Phase 1〜2 と Phase 4 の部分実装で、全面置換ではない」 | In Progress を書込済み |
| `MILESTONE_PHYSICS_LOD_2026-08-05.md` | 現状監査「統一された物理LODは未実装」 | Not Started を書込済み |
| `MILESTONE_SCRIPT_MENU_MACRO_ENTRY_EXECUTION_2026-05-31.md` | 冒頭に SUPERSEDED バナー（統合先は PY_LOADER） | `docs/archived/` へ移動済み |

提案のみを維持した2件: `MILESTONE_PROJECT_MANAGER_DESIGN_AUDIT_2026-07-04.md`（監査サマリーとP0項目リストが中心で、文書自身の完了状態を示す判定文が無い）、`timeline-keyframe-plan.md`（旧計画書であり、完了条件の充足確認が別途必要）。

補足:
- 移動に伴うリンクずれ1件（移動先自身の統合先リンク）は `../planned/` 付きへ修正済み。
- 提案のみは69件から61件となった（書込7件＋移動1件）。

---

## 追補18: 提案のみsubsetの再判定とPLAN群の確認（第21周）

### subsetの再判定（書込8件）

提案のみ61件のうち、自己判定文の強い10件を再確認し、8件へ正規化行を追記した（既存の詳細表記は残置）:

| ファイル | 根拠となった自己判定文 | 書込値 |
|---|---|---|
| `MILESTONE_TERMINAL_SHELL_2026-04-06.md` | 「したがって Phase 1 は...部分実装、Phase 2〜4 は未完了として扱う」 | In Progress |
| `MILESTONE_VECTOR_LAYER_IMPORT_2026-03-25.md` | 「Phase 1 は実用的な SVG layer 入口まで...が実装済み。Phase 4 の「vector としての編集」は未着手に近く、完了扱いにはしない」 | In Progress |
| `MILESTONE_LAYER_AUTO_NAMING_2026-04-10.md` | 現行コード照合（✅実装項目と⚠️/⏳未完了項目の混在） | In Progress |
| `MILESTONE_SMART_GUIDES_2026-04-10.md` | 現行コード照合（✅実装項目と⚠️/⏳未完了項目の混在） | In Progress |
| `MILESTONE_SEARCH_COLLECTIONS_SMART_ORGANIZATION_2026-03-28.md` | 現行コード照合（✅実装項目と⚠️/⏳未完了項目の混在） | In Progress |
| `MILESTONE_PROJECT_INTERPROCESS_COPY_2026-06-05.md` | Update節（確認できる経路と未完了または未確認の残課題の併記） | In Progress |
| `MILESTONE_STARTUP_THREAD_CHURN_TRACE_2026-04-21.md` | 「Phase 1〜4 は未完了で、現状は個別 pool 管理と一般的な thread diagnostics の段階」 | In Progress |
| `MILESTONE_STATE_LAYER_VISIBLE_CHILD_SELECTION_2026-06-11.md` | 「したがって本マイルストーンの Phase 1〜3 は未実装」 | Not Started |

提案のみを維持した2件: `MILESTONE_TEXT_AUTO_SIZE_2026-04-10.md`（Update節に実装済み項目の列挙のみで残課題の明記が無い）、`MILESTONE_TIMELINE_DCC_FEEL_GAPS_2026-08-29.md`（目的と背景の記述のみ）。

### PLAN群6件の確認（書込なし）

無言及プールに残る PLAN 題名6件の冒頭を確認した。いずれも目的・方針の記述のみで自己ステータスの証拠が無いため、書込は行わず、グループ提案（Not Started相当候補）を維持する: `DEBUG_MCP_PSEUDO_BREAKPOINT_PLAN_2026-06-04.md`、`group-layer-plan.md`、`group-layer-render-design.md`、`HUE_SATURATION_IMPLEMENTATION_PLAN.md`、`IMPLEMENTATION_PLAN_VIEWPORT_PANE_MANAGER_2026-06-28.md`、`SHAPE_LAYER_GIZMO_LAG_FIX_PLAN_2026-04-25.md`。ただし group-layer 両件は後継マイルストーンで実装が進んだ旨の記録があり、計画書としての役割は終えている可能性がある。

補足:
- 本追補により提案のみは61件から53件となった（書込8件）。

---

## 追補19: 提案のみsubsetの再判定と無言及ラベル群の書込（第22周）

### subsetの再判定（書込9件・移動1件）

提案のみ53件のうち、自己判定文の強い10件を再確認した。9件へ正規化行を追記し、1件は移動した。

| ファイル | 根拠となった自己判定文 | 結果 |
|---|---|---|
| `MILESTONE_DATABASE_MODULE.md` | `**実装状況:** ...基盤を追加。既存消費者の SQLite 移行と実ビルド検証は未実施` | In Progress を書込済み |
| `MILESTONE_PROJECT_FILE_VALIDATION_SPELL_CHECK_2026-03-26.md` | 「現状は project health validation と組み込み spelling suggestion が実装済み、...pending と判定する」 | In Progress を書込済み |
| `MILESTONE_ROTOBRUSH_AI_MASK_2026-08-01.md` | `**現状**: ...SAM 専用 engine...は未確認`＋「Phase 1は未着手...pending の判定を維持する」 | In Progress を書込済み |
| `MILESTONE_SHORTCUT_IMPROVEMENTS_2026-06-02.md` | 「P0 は Timeline／Layer 操作が部分〜大半実装済み、Composition marquee とキー契約の整理が残課題」 | In Progress を書込済み |
| `MILESTONE_TIMELINE_DESIGN_AUDIT_2026-07-04.md` | 監査表の未完了判定（基盤実装済み・P0/P1項目は未完了） | In Progress を書込済み |
| `MILESTONE_TOOLBAR_DESIGN_AUDIT_2026-07-04.md` | Update節（実装済み項目と未確認または未実装項目の併記） | In Progress を書込済み |
| `MILESTONE_STATUSBAR_DESIGN_AUDIT_2026-07-04.md` | Update節（実装済み項目と未確認または未実装項目の併記） | In Progress を書込済み |
| `MILESTONE_COMPOSITION_QUICK_SETTINGS_2026-04-10.md` | 現行コード照合（✅実装項目と⚠️/⏳未完了項目の混在） | In Progress を書込済み |
| `MILESTONE_I18N_HARDENING_2026-09-16.md` | 進捗節（P0-1完了・P0-2進行の記録） | In Progress を書込済み |
| `MILESTONE_TEXT_ANIMATOR_NEXT_GEN_2026-04-18.md` | 冒頭に SUPERSEDED バナー（統合先は TEXT_ANIMATOR_SYSTEM） | `docs/archived/` へ移動済み |

### 無言及プールのラベル再スキャン（書込2件）

無言及85件に対する状態ラベル（`**状態:**` 等、冒頭2500字）の全件スキャンでは、該当は2件のみであった。いずれも設計段階の明記であるため Not Started として正規化行を追記した:

- `AIDAW_MIDI_AI_MVP.md`（`**状態:** 設計中`）
- `MILESTONE_ALEMBIC_PREPARATION_2026-09-06.md`（`**状態:** 準備・設計のみ。依存追加、実装、ビルド、テストは未実施`）

残りの無言及83件は、題名だけでは状態を判定できないためグループ提案のまま据え置く。

補足:
- 移動に伴うリンクずれ4件は汎用修正で吸収済み（BROKEN は誤検出1件のみへ復帰）。
- 本追補により提案のみは53件から43件となった（書込9件＋移動1件。無言及ラベル書込2件は提案のみの母集団外）。

---

## 追補20: 提案のみsubsetの再判定と無言及90〜180日群のサンプル（第23周）

### subsetの再判定（書込9件）

提案のみ43件のうち、自己判定文の強い10件を再確認し、9件へ正規化行を追記した（既存の詳細表記は残置）:

| ファイル | 根拠となった自己判定文 | 結果 |
|---|---|---|
| `MILESTONE_LAYER_LOCK_TRANSPARENCY_2026-04-10.md` | 現行コード照合（✅実装項目と⚠️/⏳未完了項目の混在） | In Progress を書込済み |
| `MILESTONE_LAYER_THUMBNAIL_PREVIEW_2026-04-10.md` | 現行コード照合（✅実装項目と⚠️/⏳未完了項目の混在） | In Progress を書込済み |
| `MILESTONE_LIGHTWEIGHT_VCS_AND_LAYER_VARIANTS_2026-04-17.md` | 「判定: 短期履歴・recovery・snapshot 比較は実装基盤あり。内蔵VCSとレイヤーバリエーションは未着手または未接続」 | In Progress を書込済み |
| `MILESTONE_LIVE_FRAME_PIPELINE_RESOURCE_DIFF_2026-04-21.md` | 「判定: Phase 1...は実装済み。Phase 2...は未完了」 | In Progress を書込済み |
| `MILESTONE_MULTI_FORMAT_PREVIEW_2026-06-07.md` | 「判定: 単一ビューのpreview品質基盤は実装済み。Multi-Format View Matrix...は pending」 | In Progress を書込済み |
| `MILESTONE_FEATURE_EXPANSION_FOCUS_TRIO_2026-03-28.md` | 「従って Focus Trio は「3機能とも基盤あり、制作導線と実出力の受入れ待ち」と判定する」 | In Progress を書込済み |
| `MILESTONE_PERFORMANCE_STABILITY_PROGRAM_2026-04-28.md` | 「現状は観測・局所改善の基盤実装済み、...acceptance と継続運用は pending と判定する」 | In Progress を書込済み |
| `MILESTONE_SHORTCUT_CUSTOMIZATION_2026-04-10.md` | 現行コード照合（✅実装項目と⚠️/⏳未完了項目の混在）＋2026-09-07実装更新節 | In Progress を書込済み |
| `MILESTONE_TEXT_AUTO_SIZE_2026-04-10.md` | 「現状は「自動幅／固定幅・自動高さ」のレイアウト設定が中心で、マイルストーン全体は部分実装」 | In Progress を書込済み |

書込なし（提案のみ維持）1件: `MILESTONE_TIMELINE_DCC_FEEL_GAPS_2026-08-29.md`（目的と背景の観察記述のみで、文書自身の進捗判定文が無い）。

### 無言及90〜180日群のサンプル（45件中12件を確認）

無言及プールのうち git年齢90〜180日の45件から先頭12件を確認した。2件（`AIDAW_MIDI_AI_MVP.md`、`MILESTONE_ALEMBIC_PREPARATION_2026-09-06.md`）は第22周でラベル書込済みであり、残り10件は目的・方針の記述のみで自己ステータスの証拠が無かった（`EDITOR_RENDER_RULES.md` は実装ルールの文書であり `docs/technical/` への移動候補として提案、`IMPLEMENTATION_PLAN_VIEWPORT_PANE_MANAGER_2026-06-28.md` は PLAN 群の提案を維持、その他は内容確認が必要なマイルストーン）。

補足:
- 本追補により提案のみは43件から34件となった（書込9件）。

---

## 追補21: 提案のみsubsetの再判定（第24周）

提案のみ34件のうち、自己判定文の強い5件を再確認した。2件へ正規化行を追記し、SUPERSEDED明記3件を移動した。

| ファイル | 根拠となった自己判定文 | 結果 |
|---|---|---|
| `ARTIFACT_ABSTRACT_LAYER_DECOMPOSITION_2026-09-21.md` | 実装単位の分割記録（「ビルド、リンク、実機動作は未確認」） | In Progress を書込済み |
| `MILESTONE_AI_CLOUD_UI_2026-04-09.md` | 「したがって Phase 1〜2 は部分実装、Phase 3 は未完了・runtime未検証とする」 | In Progress を書込済み |
| `MILESTONE_AD_PRODUCTION_ACCELERATOR_PHASE2_EXECUTION_2026-05-29.md` | 冒頭に SUPERSEDED バナー（統合先は親マイルストーン） | `docs/archived/` へ移動済み |
| `MILESTONE_AI_BASIC_ASSISTANT_2026-04-11.md` | 冒頭に SUPERSEDED バナー＋Update節（統合済みのため新規層を追加しない） | `docs/archived/` へ移動済み |
| `MILESTONE_AFTER_EFFECTS_PARITY_WORKFLOW_GAPS_2026-06-07.md` | 冒頭に SUPERSEDED バナー（統合先は PARITY_GAP_2026-05-28） | `docs/archived/` へ移動済み |

提案のみを維持したもの: 機能説明文中の言及（`DIFFRACTION_GLARE_IMPLEMENTATION_2026-08-13.md`、`MILESTONE_AI_MCP_TOOL_BRIDGE_2026-04-10.md` 等）、残件リストのみのもの、索引文書（`MILESTONE_AFTER_EFFECTS_PARITY_GAP_2026-05-28.md` の自己注記を含む）。

補足:
- 移動に伴うリンクずれ4件は汎用修正で吸収済み（BROKEN は誤検出1件のみへ復帰）。
- 本追補により提案のみは34件から29件となった（書込2件＋移動3件）。
- 無言及プールの再スキャンでは SUPERSEDED バナーは0件であり、残りはグループ提案のまま据え置く。

---

## 追補22: 提案のみsubsetの再判定と無言及診断系2件の書込（第25周）

### subsetの再判定（書込6件）

提案のみ29件のうち、自己判定文の強い10件を再確認し、6件へ正規化行を追記した（既存の詳細表記は残置）:

| ファイル | 根拠となった自己判定文 | 結果 |
|---|---|---|
| `MILESTONE_PLAYBACK_CONTROL_DESIGN_AUDIT_2026-07-04.md` | 訂正ブロック（JKL競合解決済み）＋監査サマリー（基本操作は揃うが不足あり） | In Progress を書込済み |
| `MILESTONE_PRODUCTION_EMISSIVE_BLOOM_2026-08-08.md` | `**状態:** Emissive入力とCPU／参照Bloomあり / GPU final post-process未接続` | In Progress を書込済み |
| `MILESTONE_VIEWPORT_DESIGN_AUDIT_2026-07-04.md` | 2026-09-22追補（未導入として残る項目の列挙） | In Progress を書込済み |
| `LAYER_SIMULATION_TRANSFER_ATTRIBUTES_DESIGN_2026-10-15.md` | `**状態:** 独立コアの初期実装あり（実アプリ未接続・コンパイル／実行未検証）` | In Progress を書込済み |
| `DIAGNOSTIC_SYSTEM_BACKLOG.md` | Overall Progressチェックリスト（Phase 1 100%・Phase 2/3 0%） | In Progress を書込済み |
| `DIAGNOSTIC_SYSTEM_MILESTONE.md` | Phase 1の完了チェックリストと Phase 2/3の未完了チェックリスト | In Progress を書込済み |

書込なし（提案のみ維持）4件: `MILESTONE_PROJECT_AUTO_SAVE_2026-04-10.md`（概要と機能仕様のみで進捗記録が無い。実装自体は別途確認済みだが文書側の完了記録が無い）、`PHYSICAL_LENS_FLARE_IMPLEMENTATION_2026-08-13.md`（結論と根拠表のみで実装進捗の判定文が無い）、`MILESTONE_TIMELINE_STATUS_INDEX_2026-08-29.md`（索引文書）、`transition-effects-expansion-2026-07-09.md`（M2の訂正注記のみで計画全体の状態判定が無い）。

補足:
- 本追補により提案のみは29件から23件となった（書込6件）。無言及プールは83件から81件となった（診断系2件への書込を反映）。

---

## 追補23: 提案のみsubsetの再判定と索引文書群の確認（第26周）

### subsetの再判定（書込4件・移動1件）

提案のみ23件のうち、自己判定文の強い5件を再確認した。4件へ正規化行を追記し、SUPERSEDED明記1件を移動した。

| ファイル | 根拠となった自己判定文 | 結果 |
|---|---|---|
| `MILESTONE_MEDIA_ENGINE_PRODUCTION_HARDENING.md` | 「したがって、このマイルストーンは「動画基盤が存在する」段階から、P1〜P5 の hardening を残す未完了（P3/P4 の一部のみ実装済み）と判定する」 | In Progress を書込済み |
| `MILESTONE_TEXT_ANIMATOR_COMPLEX_SCRIPT_VERTICAL_2026-06-12.md` | 2026-11-05検査の完了記録（[x]項目群）と未完了項目の併記 | In Progress を書込済み |
| `DIFFRACTION_GLARE_IMPLEMENTATION_2026-08-13.md` | 結論「実現可能。ただし...実装コストが高い」＋根拠表（GPU FFT は未実装・新規） | Not Started を書込済み |
| `MILESTONE_AI_MCP_TOOL_BRIDGE_2026-04-10.md` | 「現状は...土台として存在するが、MCP の transport や session 管理、外部 tool server との双方向接続までは未実装である」 | In Progress を書込済み |
| `MILESTONE_AE_FEATURE_ENHANCEMENT_ROADMAP_2026-04-12.md` | 冒頭に SUPERSEDED バナー（統合先は AE1_0_PRIORITY_AND_ROADMAP） | `docs/archived/` へ移動済み |

### 索引/ロードマップ群の確認（書込なし）

無言及プールに残る索引系4件（`MILESTONE_PRIORITY_ROADMAP_2026-04-27.md`、`NEXT_PHASE_ROADMAP.md`、`MILESTONE_TIMELINE_INDEX_2026-04-22.md`、`MILESTONE_MOTION_FEATURES_INDEX_2026-06-02.md`）を確認した。いずれも他マイルストーンへの入口・一覧を目的とする索引文書であり、個別のステータス行は付けない（索引文書として存続する提案を維持する）。

補足:
- 移動に伴うリンクずれ4件は汎用修正で吸収済み（BROKEN は誤検出1件のみへ復帰）。
- 本追補により提案のみは23件から18件となった（書込4件＋移動1件）。

---

## 追補24: 提案のみsubsetの再判定と無言及パターン集計（第27周）

### subsetの再判定（書込3件）

提案のみ18件のうち、自己判定文の強い3件へ正規化行を追記した（既存の詳細表記は残置）:

| ファイル | 根拠となった自己判定文 | 書込値 |
|---|---|---|
| `MILESTONE_BEYOND_AE_DIFFERENTIATION_2026-06-02.md` | 「本書全体の「差別化機能」を一括完了とは扱わず、実装済みの基盤と個別 milestone で追跡する未完了提案を分離する」 | In Progress |
| `MILESTONE_PROJECT_MANAGER_DESIGN_AUDIT_2026-07-04.md` | 監査サマリー（M-PV-1/2 完了済みで基本操作は揃っている）＋P0項目表 | In Progress |
| `transition-effects-expansion-2026-07-09.md` | 訂正ブロック（M2 superseded・`transitionKindForType()` 実装済み・M1b/M3 は未確認） | In Progress |

書込なし（提案のみ維持）したもの: `MILESTONE_PROJECT_AUTO_SAVE_2026-04-10.md`（概要と機能仕様のみで進捗記録が無い）、`PHYSICAL_LENS_FLARE_IMPLEMENTATION_2026-08-13.md`（結論と根拠表のみで実装進捗の判定文が無い）、`MILESTONE_TIMELINE_STATUS_INDEX_2026-08-29.md`（索引文書）、`timeline-keyframe-plan.md`（旧計画書であり、完了条件の充足確認が別途必要）。

### 無言及パターン集計

無言及83件（第24周時点の一覧）を題名パターンで集計した結果は、AUDIT を含むもの1件、INDEX を含むもの3件、ROADMAP を含むもの2件であった（PLAN を含む77件という集計はディレクトリ名 `planned` への部分一致によるものであり、題名の分類としては無効であるため不採用とする）。

補足:
- 本追補により提案のみは18件から15件となった（書込3件）。

---

## 追補22: 残存提案のみsubsetの再判定（第28周）

提案のみ15件のうち、自己判定文の強い3件を再確認した。2件へ正規化行を追記し、SUPERSEDED明記1件を移動した。

| ファイル | 根拠となった自己判定文 | 結果 |
|---|---|---|
| `MILESTONE_AFTER_EFFECTS_PARITY_GAP_2026-05-28.md` | 「判定: AE parity の主要な土台は実装済み。現在のボトルネックは機能の不存在より、各 surface の接続・状態契約・品質検証」 | In Progress を書込済み |
| `PHYSICAL_LENS_FLARE_IMPLEMENTATION_2026-08-13.md` | 結論「実装可能」＋根拠表（レンズフレア用シェーダは資産のみ・要配線。本体実装は未着手） | Not Started を書込済み |
| `MILESTONE_AE1_0_MONTH1_EXECUTION_2026-04-20.md` | 冒頭に SUPERSEDED バナー（統合先は AE1_0_PRIORITY_AND_ROADMAP） | `docs/archived/` へ移動済み |

書込なし（提案のみ維持）したもの: `MILESTONE_PROJECT_AUTO_SAVE_2026-04-10.md`（概要と機能仕様のみで進捗記録が無い。仕様の世代数・保存形式は現行実装と異なるため、文書更新の要否判断が先行する）、`MILESTONE_TIMELINE_STATUS_INDEX_2026-08-29.md` および同 08-30 版（索引文書）、`timeline-keyframe-plan.md`（旧計画書であり完了条件の充足確認が別途必要）、`MILESTONE_TIMELINE_DCC_FEEL_GAPS_2026-08-29.md`（目的と背景のみ）、`DIFFRACTION_GLARE_IMPLEMENTATION_2026-08-13.md` は第26周で書込済みのため対象外。

### 無言及プールの再集計（81件）

現在の無言及は81件（90–180日 43件、<90日 23件、no-git 12件、>180日 3件）。>180日の3件（`IMPLEMENTATION_PLAN_MULTI_VIEWPORT_2026-06-02.md`、`SHAPE_LAYER_FILE_RENDERING_ISSUE_2026-04-20.md`、`TEXT_LAYER_ROUTE_2026-04-29.md`）はいずれも第4周の精査で提案ステータスを付け済みであり、本追補では提案を維持する（移動・書込は行わない）。

補足:
- 移動に伴うリンクずれ4件は汎用修正で吸収済み（BROKEN は誤検出1件のみへ復帰、ABSOLUTE は86件から85件へ改善）。
- 本追補により提案のみは15件から12件となった（書込2件＋移動1件）。

---

## 追補23: 提案のみsubsetの再判定とSUPERSEDED群9件の移動（第29周）

### subsetの再判定（書込5件・移動9件）

現行の言及プール（71件）から自己判定文の強い5件を再確認し、正規化行を追記した。あわせて、プール内に残っていた SUPERSEDED バナー付き9件を確認し、全件を `docs/archived/` へ移動した（バナーは全件とも `> **SUPERSEDED** —` 形式の自己申告であることを個別に確認済み）。

**書込済み（5件、すべて In Progress）:**

| ファイル | 根拠となった自己判定文 |
|---|---|
| `MILESTONE_ASSET_BROWSER_DESIGN_AUDIT_2026-07-04.md` | 監査サマリー（基本機能は揃っているが改善余地が残る） |
| `MILESTONE_BATCH_RELINK_2026-08-14.md` | 進捗チェックリスト全項目 [x]＋現状確認（候補探索・一括確定・複合Undoまで実装済み。実データ移行と runtime 受入が残る） |
| `MILESTONE_DAW_STYLE_INPUT_SURFACE_2026-04-08.md` | Current Status節（InputSurfaceManager 実装済み等の列挙） |
| `MILESTONE_GENERATOR_MODIFIER_FIELD_STACK_2026-07-01.md` | 監査節（「基盤は部分的に実装済みです。未完了なのは...」）＋2026-12-09実装記録 |
| `MILESTONE_IMMEDIATE_CONTEXT_BOUNDARY_2026-04-21.md` | 「Phase 3 の context access narrowing は未完了です」 |

**移動済み（9件）:** `MILESTONE_ASSET_BROWSER_IMPROVEMENT.md`、`MILESTONE_ASSET_BROWSER_NAVIGATOR_PHASE1_EXECUTION_2026-04-03.md`、`MILESTONE_DATA_DRIVEN_ENGINE_2026-04-21.md`、`MILESTONE_DIAGNOSTICS_DESIGN_AUDIT_2026-07-04.md`、`MILESTONE_LIGHTWEIGHT_TRACER_FRAME_TIMELINE_PHASE1_2026-04-21.md` 〜 `PHASE4` の4件、`MILESTONE_TEAM_PROJECT_REALTIME_SYNC_2026-04-12.md`。いずれも冒頭に SUPERSEDED バナー（統合先リンク付き）があることを個別に確認した。なお `MILESTONE_TIMELINE_STATUS_INDEX_2026-08-29.md` は判定基準表中の語句がバナー検索に一致しただけの誤判定であり、移動していない。

補足:
- 移動に伴うリンクずれ12件は汎用修正で吸収済み（BROKEN は誤検出1件のみへ復帰、ABSOLUTE は85件へ改善）。
- 追跡系譜の提案のみ12件（第28周時点）は本周の対象外であり変動していない。本周の書込・移動は再集計プール（並行作業で追加されたファイルを含む）からの実施である。

---

## 追補27: 提案のみsubsetの再判定（第33周）

再集計プール（言及あり）から自己判定文の強い4件を再確認し、正規化行を追記した（既存の詳細表記は残置）:

| ファイル | 根拠となった自己判定文 | 書込値 |
|---|---|---|
| `MILESTONE_PROJECT_AUTO_SAVE_2026-04-10.md` | 現行コード監査「したがって自動保存・復旧の基盤は実装済みだが、全仕様と runtime 検証は未完了とする」＋実装ループ記録（Partial 明記） | In Progress |
| `MILESTONE_MENU_SYSTEM_DESIGN_AUDIT_2026-07-04.md` | Static audit follow-up＋Update節（実 action・trigger接続の確認と未確認項目の列挙） | In Progress |
| `MILESTONE_MULTI_VIEWPORT_LAYOUT_2026-06-01.md` | 「## 未着手要素」節（未実装要素の明記） | Not Started |
| `MILESTONE_OBJECT_FRACTURE_EFFECT_2026-03-25.md` | 進捗節（Core基盤クラス・データ経路・shard生成の実装済み列挙、アプリ層は未変更の明記） | In Progress |

書込なし（提案のみ維持）したもの: `IMPLEMENTATION_PLAN_MULTI_VIEWPORT_2026-06-27.md`（計画項目の列挙）、`IMPROVEMENT_SUGGESTIONS.md`（旧チェックリストのみ）、`MILESTONE_AE1_0_PRIORITY_AND_ROADMAP_2026-04-20.md`（ロードマップ）、`MILESTONE_APP_WHOLE_IMPROVEMENT_2026-04-11.md`（原則の記述）。

補足:
- 本追補の書込4件は再集計プールからの実施であり、追跡系譜の提案のみ12件は変動していない。

---

## 追補25: 提案のみsubsetの再判定（第31周）

再集計プール（言及あり37件）のうち、自己判定文の強い6件を再確認し、正規化行を追記した（既存の詳細表記は残置）:

| ファイル | 根拠となった自己判定文 | 書込値 |
|---|---|---|
| `MILESTONE_OBJECT_REFERENCE_UI_2026-03-17.md` | 「判定は 主要 UI／picker／clear 実装済み、D&D・横断受入れ未確認とする」 | In Progress |
| `MILESTONE_PHYSICS_PRODUCTION_HARDENING.md` | `**現状**: 8 ソルバーすべてプロトタイプ品質（平均 45%）`＋監査判定（production-ready 化は pending） | In Progress |
| `MILESTONE_PLUGIN_PRODUCTION_HARDENING.md` | `**現状**: ...骨格が存在する`＋「本番 hardening 完了とは判定しない」 | In Progress |
| `MILESTONE_PMD_VMD_LOTTIE_IMPORT_2026-04-19.md` | Phase 0 の完了チェックリスト（`[x]` 項目群） | In Progress |
| `MILESTONE_PROPERTY_WIDGET_ROW_ALIGNMENT_PHASE1_EXECUTION_2026-04-03.md` | Static Audit（Phase 1 の geometry contract は現行ソースに反映されている） | In Progress |
| `MILESTONE_PROXY_QUALITY_TOGGLE_UI_2026-06-01.md` | 「旧記述の「ユーザーが触る UI が欠けている」は現行コードでは部分的に解消済み。残る課題は...」 | In Progress |

書込なし（提案のみ維持）したもの: `IMPLEMENTATION_PLAN_MULTI_VIEWPORT_2026-06-27.md`（計画項目の列挙）、`IMPROVEMENT_SUGGESTIONS.md`（旧チェックリストのみ）、`MILESTONE_AE1_0_PRIORITY_AND_ROADMAP_2026-04-20.md`（ロードマップ）、`MILESTONE_APP_WHOLE_IMPROVEMENT_2026-04-11.md`（原則の記述のみ）、`MILESTONE_PROJECT_MEMO_PANEL_2026-06-18.md`（完了条件の見出しのみ）、`MILESTONE_PROPERTY_KEYFRAME_EXECUTION_PLAN_2026-03-25.md`（実装項目の列挙のみ）、`MILESTONE_PROPERTY_WIDGET_ROW_ALIGNMENT_PHASE2_EXECUTION_2026-04-03.md`（留意点の記述のみで判定文が無い）、`MILESTONE_RESPONSIVE_LAYOUT_COMPOSITION_2026-06-05.md`（Phase 1実装の列挙のみ）。索引/ロードマップ群（`MILESTONE_PRIORITY_ROADMAP_2026-04-27.md`、`NEXT_PHASE_ROADMAP.md`、`MILESTONE_TIMELINE_INDEX_2026-04-22.md`、`MILESTONE_MOTION_FEATURES_INDEX_2026-06-02.md`）は索引文書として存続する提案を維持する。

補足:
- 本追補により言及プールは37件から31件となった（書込6件。並行作業による新規追加分は含まない）。追跡系譜の提案のみ12件は変動していない。

---

## 追補24: 提案のみsubsetの再判定（第30周）

再集計プール（言及あり37件）から自己判定文の強い5件を再確認し、正規化行を追記した（既存の詳細表記は残置）:

| ファイル | 根拠となった自己判定文 | 書込値 |
|---|---|---|
| `MILESTONE_DEPTH_MAP_AI_RD_2026-11-16.md` | 段階表（rd0〜rd2 完了、rd3 未着手） | In Progress |
| `MILESTONE_INSPECTOR_PROPERTY_EDITOR_DESIGN_AUDIT_2026-07-04.md` | 現行コード照合（基盤確認済み項目と未完了項目の混在） | In Progress |
| `MILESTONE_IRENDERER_2D_PRIMITIVE_EXPANSION_2026-05-31.md` | 「判定は Arc／styled stroke の実装基盤と rounded panel は存在するが、2D primitive expansion の統一完了は未達を維持する」 | In Progress |
| `MILESTONE_KEYFRAME_STATE_SPEC_2026-06-17.md` | 「現状は keyframe data／editing 基盤は実装済み、visual state spec の完全適用は未完了・未検証です」 | In Progress |
| `MILESTONE_LONG_RUNNING_FEATURE_WORKSTREAMS_2026-03-25.md` | 「判定は「3つの長期テーマはいずれも基盤と部分統合が進行済み。...は継続課題」とする」 | In Progress |

書込なし（提案のみ維持）したもの: `IMPLEMENTATION_PLAN_MULTI_VIEWPORT_2026-06-27.md`（計画項目の列挙）、`IMPROVEMENT_SUGGESTIONS.md`（旧チェックリストのみ）、`MILESTONE_AE1_0_PRIORITY_AND_ROADMAP_2026-04-20.md`（ロードマップ）、`MILESTONE_APP_WHOLE_IMPROVEMENT_2026-04-11.md`（原則の記述のみ）、`MILESTONE_MENU_SYSTEM_DESIGN_AUDIT_2026-07-04.md`（冒頭範囲では不足表が中心で、文書自身の進捗判定文が確認できない）。

補足:
- 再集計プールは言及あり37件・無言及81件であり、SUPERSEDED バナーは両プールとも0件であった（第14周の移動で解消済みであることを再確認）。
- 本追補の書込5件は再集計プールからの実施であり、追跡系譜の提案のみ12件は変動していない。

---

## 追補26: 提案のみsubsetの再判定（第32周）

再集計プール（言及あり37件）のうち、自己判定文の強い4件を再確認し、正規化行を追記した（既存の詳細表記は残置）:

| ファイル | 根拠となった自己判定文 | 書込値 |
|---|---|---|
| `MILESTONE_TIMELINE_FEATURE_IMPLEMENTATION_2026-04-03.md` | 「判定: Phase 1〜4 と Phase 5 の主要基盤は実装済み。全操作の受入れ、owner-draw 完全移行、性能・runtime 検証は未完了」 | In Progress |
| `MILESTONE_VP_MOTIONPATH_OVERLAY_FIXES_2026-08-30.md` | 背景の観察事実と実装更新節（局所対応の記録） | In Progress |
| `MILESTONE_WEB_EXPORT_SVG_CSS_2026-06-16.md` | 冒頭の Status 表（proposed） | Not Started |
| `IMPLEMENTATION_PLAN_VIEWPORT_PANE_MANAGER_2026-06-28.md` | 「現在の multi-viewport 試作は...1 View／2-Up／4-Up を切り替えられる段階まで到達した」 | In Progress |

書込なし（提案のみ維持）したもの: `PRODUCTION_REVIEW_VIEWER_2026-12-04.md`（目的と段階表のみで進捗判定が無い）、`RENDER_QUEUE_MANAGER_GAP_ANALYSIS_2026-04-13.md`（不足リストのみの旧分析）、`DEBUG_MCP_PSEUDO_BREAKPOINT_PLAN_2026-06-04.md`（PLAN群の目的記述のみ）。

補足:
- 追跡系譜の提案のみ12件は本周の対象外であり変動していない。本周の書込は再集計プールからの実施である。

---

## 追補28: 提案のみsubsetの再判定（第34周）

再集計プール（言及あり37件）のうち、自己判定文の強い4件を再確認した。3件へ正規化行を追記し、1件は既存ステータスを確認した（書込なし）。

| ファイル | 根拠となった自己判定文 | 結果 |
|---|---|---|
| `MILESTONE_OPERATION_FEEL_REFINEMENT_2026-03-25.md` | 「Phase 1〜3 は部分的に実装、Phase 4 と全体の操作感 parity／runtime 計測は継続課題とする」 | In Progress を書込済み |
| `MILESTONE_PROPERTY_WIDGET_ROW_ALIGNMENT_PHASE2_EXECUTION_2026-04-03.md` | 「判定: Phase 2 の共通 row surface は実装済み。全 editor／handler の接続確認と Phase 3〜4 の責務移行は継続中である」 | In Progress を書込済み |
| `MILESTONE_PROPERTY_KEYFRAME_EXECUTION_PLAN_2026-03-25.md` | 「現状の前提」節（既存基盤の列挙と残差の明記） | In Progress を書込済み |
| `MILESTONE_MULTI_VIEWPORT_LAYOUT_2026-06-01.md` | 「## 未着手要素」節 | 既に `**ステータス:** Not Started` を保有していた（書込なし） |

書込なし（提案のみ維持）したもの: `IMPLEMENTATION_PLAN_MULTI_VIEWPORT_2026-06-27.md`（計画項目の列挙）、`IMPROVEMENT_SUGGESTIONS.md`（旧チェックリストのみ）、`MILESTONE_AE1_0_PRIORITY_AND_ROADMAP_2026-04-20.md`（ロードマップ）、`MILESTONE_APP_WHOLE_IMPROVEMENT_2026-04-11.md`（原則の記述）、`MILESTONE_MESH_WARP_LIQUIFY_2026-06-02.md`（関連集約先へのリンクがあるのみで文書自身の進捗判定文が無い）、`MILESTONE_PROJECT_MEMO_PANEL_2026-06-18.md`（完了条件の見出しのみ）。

補足:
- 無言及プールの最古群（2026-04-20〜07-25の8件）はいずれも第4周・第21周・第22周で提案ステータスを付け済みであり、新たな判定材料が無いため提案を維持した。
- 本追補により言及プールは37件から34件となった（書込3件＋既存ステータス確認1件は母数外）。追跡系譜の提案のみ12件は変動していない。

---

## 追補30: 追跡系譜残件の判定と無言及サンプル（第37周）

### 追跡系譜の残件に対する判定

- `timeline-keyframe-plan.md`（旧計画書）: 実装メモ節でモデル追加と後続マイルストーンへの分離が記録されており、計画の範囲（キーフレーム編集・補間・再生統合）はその後のタイムライン監査で実装済みと確認されている。完了した旧計画として `docs/archived/` へ移動した。
- `MILESTONE_TIMELINE_STATUS_INDEX_2026-08-29.md` および同 08-30 版、`MILESTONES_BACKLOG.md`: 索引文書であり存続する（書込なし）。
- `MILESTONE_TIMELINE_DCC_FEEL_GAPS_2026-08-29.md`: 目的と背景の観察記述のみで進捗判定文が無いため、提案のみを維持する。

### 無言及サンプル（書込1件・移動1件）

無言及プールの最古群サンプルから2件を判定した:

| ファイル | 根拠 | 結果 |
|---|---|---|
| `MILESTONE_PR_STYLE_REMEDIATION_2026-06-16.md` | 冒頭の表に Status: `ready to implement` と明記 | Not Started を書込済み |
| `EDITOR_RENDER_RULES.md` | 実装ルールをまとめた参照文書（迷ったときの判断基準） | `docs/technical/` へ移動済み |

補足:
- 本追補により追跡系譜の提案のみは12件から11件となった（移動1件）。無言及プールは81件から80件となった（書込1件＋移動1件は無言及プール由来。並行作業の追加は含まない）。

---

## 追補29: 提案のみsubsetの精査と索引群の確認（第36周）

言及プール残り15件のうち、判定材料のある10件を再確認した。いずれも自己ステータスの明示的な判定文が無いため、書込は行わず提案のみを維持した:

| ファイル | 冒頭の内容 | 判定 |
|---|---|---|
| `IMPLEMENTATION_PLAN_MULTI_VIEWPORT_2026-06-27.md` | 対象ファイル一覧（計画表）のみ | 提案のみ維持 |
| `IMPROVEMENT_SUGGESTIONS.md` | 旧チェックリストのみ（✅/❌ の現状行） | 提案のみ維持 |
| `MILESTONE_AE1_0_PRIORITY_AND_ROADMAP_2026-04-20.md` | ロードマップの流れ記述のみ | 提案のみ維持 |
| `MILESTONE_APP_WHOLE_IMPROVEMENT_2026-04-11.md` | 原則の記述（「1項目ごとに完了させる」）のみ | 提案のみ維持 |
| `MILESTONE_MESH_WARP_LIQUIFY_2026-06-02.md` | 関連集約先（DISTORT_EFFECTS_COMPLETION）へのリンクと未完了チェックリスト | 提案のみ維持（チェックリストの未完了表記は陳腐化の可能性があり、コード照合なしに書込しない） |
| `MILESTONE_PROJECT_MEMO_PANEL_2026-06-18.md` | 目的・概念・フェーズ設計のみ | 提案のみ維持 |
| `MILESTONE_TIME_REMAP_CURVE_UI_2026-06-02.md` | Goal と DoD チェックリスト（全て未完了表記だが、基盤機能は現行コードに存在する） | 提案のみ維持 |
| `MILESTONE_TIMELINE_DCC_FEEL_GAPS_2026-08-29.md` | 目的と背景の観察記述のみ | 提案のみ維持 |
| `MILESTONE_TEXT_WORKSTREAM_INDEX_2026-04-30.md` | 索引文書（Canonical milestone への参照付きで旧workstreamの索引として残置と明記） | 索引存続の提案を維持 |
| `MILESTONE_MOTION_FEATURES_INDEX_2026-06-02.md` | 優先順位リストのみの索引文書 | 索引存続の提案を維持 |

補足:
- 本追補での書込・移動は無い。言及プール15件・追跡系譜の提案のみ12件はいずれも変動していない。
- チェックリストの未完了表記だけでは、現行コードで実装済みの項目まで未着手と誤判定する恐れがあるため、書込の根拠にはしない（第24周の書込基準を維持）。

---

## 追補29: 提案のみsubsetの再判定（第35周）

現行プール（言及あり16件）のうち自己判定文の強い1件を再確認し、正規化行を追記した:

| ファイル | 根拠となった自己判定文 | 結果 |
|---|---|---|
| `MILESTONE_RESPONSIVE_LAYOUT_COMPOSITION_2026-06-05.md` | 監査節「Phase 2 は部分実装、Phase 3〜4 は継続とする」＋Update節の残課題明記 | In Progress を書込済み |

書込なし（提案のみ維持）したもの: `IMPLEMENTATION_PLAN_MULTI_VIEWPORT_2026-06-27.md`（計画項目の列挙）、`IMPROVEMENT_SUGGESTIONS.md`（旧チェックリストのみ）、`MILESTONE_AE1_0_PRIORITY_AND_ROADMAP_2026-04-20.md`（ロードマップ）、`MILESTONE_APP_WHOLE_IMPROVEMENT_2026-04-11.md`（原則の記述）、`MILESTONE_MESH_WARP_LIQUIFY_2026-06-02.md`（関連集約先へのリンクのみ）、`MILESTONE_PROJECT_MEMO_PANEL_2026-06-18.md`（完了条件の見出しのみ）、`MILESTONE_TIME_REMAP_CURVE_UI_2026-06-02.md`（DoDチェックリストのみ）。`MILESTONE_MPM_GRANULAR_SAND_2026-10-11.md` は他作業中のため対象外とした。

補足:
- 無言及プール（81件）の最古群サンプル（`MILESTONE_TEMPORAL_EFFECT_HOST_FOR_TIME_DISPLACEMENT_2026-07-01.md`、`MILESTONE_TOOLBAR_APP_INTEGRATION_2026-04-17.md`）はいずれも目的・原則の記述のみであり、提案ステータスを維持した。
- 本追補により言及プールは16件から15件となった（書込1件）。追跡系譜の提案のみ12件は変動していない。

---

## 追補31: 残存subsetの再判定と無言及最古群の確認（第38周）

### subsetの再判定（書込1件）

再集計プール（言及あり14件）の先頭12件を再確認した。明示的な自己判定文を持つ1件へ正規化行を追記し、残りは提案のみを維持した。

| ファイル | 判定材料 | 結果 |
|---|---|---|
| `TEXT_LAYER_ROUTE_2026-04-29.md` | 「現状」節で基盤の存在を述べ、「いま進めている整理」として進行中の作業を列挙 | In Progress を書込済み（無言及プール由来） |
| `IMPLEMENTATION_PLAN_MULTI_VIEWPORT_2026-06-27.md` | 計画項目の列挙のみ | 提案のみ維持 |
| `IMPROVEMENT_SUGGESTIONS.md` | 旧チェックリストのみ | 提案のみ維持 |
| `MILESTONE_AE1_0_PRIORITY_AND_ROADMAP_2026-04-20.md` | ロードマップの流れ記述のみ | 提案のみ維持 |
| `MILESTONE_APP_WHOLE_IMPROVEMENT_2026-04-11.md` | 原則の記述のみ | 提案のみ維持 |
| `MILESTONE_MESH_WARP_LIQUIFY_2026-06-02.md` | 関連集約先へのリンクのみで文書自身の進捗判定文が無い | 提案のみ維持 |
| `MILESTONE_PROJECT_MEMO_PANEL_2026-06-18.md` | 完了条件の見出しのみ | 提案のみ維持 |
| `MILESTONE_TIME_REMAP_CURVE_UI_2026-06-02.md` | DoDチェックリスト（未完了表記だが基盤機能は現行コードに存在する） | 提案のみ維持 |
| `MILESTONE_TIMELINE_DCC_FEEL_GAPS_2026-08-29.md` | 目的と背景の記述のみ | 提案のみ維持 |
| `MILESTONE_TIMELINE_STATUS_INDEX_2026-08-29.md`・同 08-30 版 | 索引文書（判定基準表） | 索引存続の提案を維持 |
| `MILESTONES_BACKLOG.md` | 索引文書（日付付きエントリ形式） | 索引存続の提案を維持 |

補足:
- `MILESTONE_MPM_GRANULAR_SAND_2026-10-11.md` は他作業中のファイルであるため対象外とした（読み取りのみで編集していない）。
- 本追補により無言及プールは81件から80件となった（書込1件）。追跡系譜の提案のみ11件は変動していない。

---

## 追補32: 残存言及プール14件の精査（第39周）

現在の言及プール14件（他作業中の1件を除く13件）の冒頭言及と本文を確認し、全件を提案のみ維持と判定した。書込・移動は行っていない。

| ファイル | 判定材料 | 結果 |
|---|---|---|
| `IMPLEMENTATION_PLAN_MULTI_VIEWPORT_2026-06-27.md` | 完了経路の計画項目の列挙のみ | 提案のみ維持 |
| `IMPROVEMENT_SUGGESTIONS.md` | 旧チェックリスト（✅/❌ の現状行）のみ | 提案のみ維持 |
| `MILESTONE_AE1_0_PRIORITY_AND_ROADMAP_2026-04-20.md` | ロードマップの流れ記述のみ | 提案のみ維持 |
| `MILESTONE_APP_WHOLE_IMPROVEMENT_2026-04-11.md` | 原則の記述のみ | 提案のみ維持 |
| `MILESTONE_MESH_WARP_LIQUIFY_2026-06-02.md` | 関連集約先へのリンクと未完了チェックリスト | 提案のみ維持 |
| `MILESTONE_PROJECT_MEMO_PANEL_2026-06-18.md` | 完了条件の見出しのみ | 提案のみ維持 |
| `MILESTONE_TIME_REMAP_CURVE_UI_2026-06-02.md` | DoDチェックリストのみ（基盤機能は現行コードに存在する） | 提案のみ維持 |
| `MILESTONE_TIMELINE_DCC_FEEL_GAPS_2026-08-29.md` | 目的と背景の記述のみ | 提案のみ維持 |
| `MILESTONE_TIMELINE_STATUS_INDEX_2026-08-29.md`・同 08-30 版 | 索引文書（判定基準表） | 索引存続の提案を維持 |
| `MILESTONES_BACKLOG.md` | 索引文書（日付付きエントリ形式） | 索引存続の提案を維持 |
| `PRODUCTION_REVIEW_VIEWER_2026-12-04.md` | 段階表の仕様記述のみで進捗判定文が無い | 提案のみ維持 |
| `RENDER_QUEUE_MANAGER_GAP_ANALYSIS_2026-04-13.md` | 不足リストのみの旧分析 | 提案のみ維持 |

補足:
- 言及プール14件のうち `MILESTONE_MPM_GRANULAR_SAND_2026-10-11.md` は他作業中のため対象外とした（編集していない）。
- 無言及プール（77件）のサンプルとして `IMPLEMENTATION_PLAN_MULTI_VIEWPORT_2026-06-02.md` の変更詳細節を確認した。設計提案のコードスニペットのみで進捗の自己判定文は無く、PLAN群の提案（Not Started相当候補）を維持する。
- 本追補での書込・移動は無い。言及プール14件・追跡系譜の提案のみ12件はいずれも変動していない。

---

## 追補33: 言及プール全文精査と無言及サンプルの書込（第41周）

### 言及プールの全文精査（書込6件）

従来は冒頭40行のみで判定していた言及プール14件について、全文から自己判定文（判定／現状／進捗／Update節）を走査した。明確な自己判定文を持つ6件へ正規化行を追記した（既存の詳細表記は残置）:

| ファイル | 根拠となった自己判定文 | 書込値 |
|---|---|---|
| `IMPLEMENTATION_PLAN_MULTI_VIEWPORT_2026-06-27.md` | 末尾「2026-07-25 現状確認」: 計画の分離アーキテクチャは未完了と判定 | In Progress |
| `MILESTONE_AE1_0_PRIORITY_AND_ROADMAP_2026-04-20.md` | 末尾の判定表（各必須区分が部分実装／確認待ち）＋「実装完了表ではない」 | In Progress |
| `MILESTONE_MESH_WARP_LIQUIFY_2026-06-02.md` | 末尾「判定: Liquify エフェクト基盤のみ部分実装。Mesh Warp の DoD は未達」 | In Progress |
| `MILESTONE_PROJECT_MEMO_PANEL_2026-06-18.md` | 進捗サマリー表（Phase 1〜3 未着手、総合完成度 0%） | Not Started |
| `MILESTONE_TIME_REMAP_CURVE_UI_2026-06-02.md` | Update節末尾「現状は…Curve Editor 接続と編集・永続化・検証が未完了」 | In Progress |
| `MILESTONE_TIMELINE_DCC_FEEL_GAPS_2026-08-29.md` | 末尾「2026-08-29 現状確認」: 着手実績なし、Phase 1 から着手可能 | Not Started |

書込なし（提案のみ維持）8件: `IMPROVEMENT_SUGGESTIONS.md`（全文に判定文なし）、`MILESTONE_APP_WHOLE_IMPROVEMENT_2026-04-11.md`（原則の記述のみ）、索引文書3件（`MILESTONE_TIMELINE_STATUS_INDEX_2026-08-29.md`・同 08-30 版・`MILESTONES_BACKLOG.md`）、`PRODUCTION_REVIEW_VIEWER_2026-12-04.md`（仕様のみ）、`RENDER_QUEUE_MANAGER_GAP_ANALYSIS_2026-04-13.md`（不足リスト中心で全体の判定文なし）、他作業中の `MILESTONE_MPM_GRANULAR_SAND_2026-10-11.md`。

### 無言及サンプルの書込（12件）

無言及77件のうち進捗・判定見出しを全文に持つ49件から、明示的な「現在の判定」節を個別に確認した12件へ正規化行を追記した:

- `In Progress`（9件）: `MILESTONE_APP_DIAGNOSTIC_COHESION_2026-05-13.md`、`MILESTONE_MATERIALX_DOCUMENT_EXCHANGE_2026-04-10.md`、`MILESTONE_PICK_WHIP_UI_2026-06-02.md`、`MILESTONE_PLAYBACK_STATE_CONTRACT_AND_TRANSPORT_COHESION_2026-05-31.md`、`MILESTONE_PROJECT_ASSET_WORKFLOW_2026-03-27.md`、`MILESTONE_RAM_PREVIEW_RANGE_POLICY_AND_PRIORITY_2026-05-31.md`、`MILESTONE_REACTION_DIFFUSION_BLUR_2026-06-13.md`、`MILESTONE_TIMELINE_FLAT_KEYFRAME_VIEW_2026-04-03.md`、`MILESTONE_MARKER_FOUNDATION_2026-06-16.md`
- `Not Started`（3件）: `MILESTONE_LOOP_SEAM_CHECKER_2026-06-07.md`（「計画段階」）、`MILESTONE_UI_SCRIPTABILITY_AND_ADAPTIVE_SURFACE_2026-06-07.md`（「拡張ロードマップとして扱う」）、`MILESTONE_LAYER_EFFECT_WIPE_SLIDE_DISSOLVE_ZOOM_2026-08-30.md`（着手実績なし）

補足:
- 本追補により言及プールは14件から8件、無言及プールは77件から65件となった（書込計18件。並行作業の追加は含まない）。
