# Milestone: Python API & Scripting Console (M-PY-1)

**最終更新:** 2026-12-10
**ステータス:** In Progress

## 🎯 目的
`ArtifactStudio` の操作を外部および内部からプログラム可能にし、大量の処理（バッチレンダリング、アセット整理、コンポジション生成）を自動化するための基盤を構築する。また、ユーザーが独自のツール（プラグイン）を作成できるエコシステムを提供する。

## 🏗️ アーキテクチャ構成
1. **`ArtifactPythonBridge`**: 
   - `pybind11` を活用し、C++ モジュール (`ArtifactCore`, `ArtifactStudio`) の各クラスを Python オブジェクトとしてエクスポートする。
2. **`ScriptingConsoleWidget`**:
   - `QPlainTextEdit` ベースの組み込みレピュル (REPL)。
   - コードのシンタックスハイライト、オートコンプリート。
3. **`PluginManager`**:
   - 特定のフォルダにある `.py` ファイルを読み込み、アプリのメニューやツールバーにボタンを追加する機能。

## 📅 実装フェーズ

### Phase 1: Python Bridge 基盤 (2026-04-10 - 2026-04-20)
- [ ] `pybind11` のプロジェクト導入と CMake 構成の整理。
- [ ] `ArtifactCore::Project`, `ArtifactCore::Composition`, `Artifact::AbstractLayer` の基本エクスポート。
- [ ] シンプルな Python スクリプトからの「プロジェクト作成、レイヤー追加」の動作確認。

### Phase 2: 組み込みコンソール UI (2026-04-21 - 2026-04-30)
- [ ] `ScriptingConsoleWidget` の実装。
- [ ] 標準入出力 (`sys.stdout`, `sys.stderr`) のウィジェットへのリダイレクト。
- [ ] カレントオブジェクト ( `app`, `project`, `selected_layers` ) への直接アクセス変数の定義。

### Phase 3: 自動化ワークフロー & プラグイン (2026-05-01 - 2026-05-15)
- [ ] `M-FE-6 Script hook` との統合。
- [ ] Python からレンダリングキューへのジョブ追加 API の拡充。
- [ ] シェルからのヘッドレス実行モード（コマンドライン引数でのスクリプト実行）の検討。

## 🚀 期待される成果
- After Effects の ExtendScript や Blender の Python API に匹敵する強力な自動化環境が手に入る。
- 非 GUI 環境（サーバー等）でのバッチレンダリングが可能になる。

## 🔗 関連マイルストーン
- [M-FE-6 Batch / Macro / Script Entry](MILESTONE_FEATURE_EXPANSION_2026-03-25.md)
- [M-APP-1 Application Cross-Cutting Improvement](MILESTONE_APP_CROSS_CUTTING_IMPROVEMENT_2026-03-27.md)

## Update 2026-11-17 — API の小さな正確性修正（静的確認のみ）

`Artifact/src/Export/Python/ArtifactPythonAPI.cpp` を修正した。

- **AE utility ラッバーの無限再帰を修正**: ネイティブ登録名を `_native_rename_selected_layers` / `_native_clean_selected_layers` / `_native_trim_comp_to_content` に変更し、Python 側デフォルト引数付きラッパーがそれらを呼ぶようにした。以前はラッパーが公開名 `artifact.clean_selected_layers` 等を自分自身で上書きしており、呼び出すたびに再帰していた。
- **`set_layer_property` の数値対応**: 旧実装は全値を `toBool()` で解釈していた。`opacity` とドット区切りのレイヤープロパティパス（例 `transform.position.x`）を `double` として渡せるようにし、`get_layer_property("opacity")` も数値を返すようにした。プロパティ名は小文字正規化の既存規約を維持する。

ビルド・実機実行は未実施（AGENTS.md 制約）。再帰修正は静的読み取りで confirmed だが、実行確認は今後のビルド時に実施する。

## Update 2026-11-20 — OS/System API 初期実装

`ArtifactCore::CorePythonAPI::registerSystemAPI()` に `artifact.core.system` の filesystem／process 操作を追加した。既定では書き込み先を上書きせず、書き込み destination symlink を拒否する。テキスト読取量は16 MiB（絶対上限256 MiB）、directory listingは10,000 entries、tracked process handleは128個に制限する。通常 directory の再帰削除、shell command string、同期 process wait、process stdout/stderr capture は提供しない。任意 path access に対する sandbox はなく、trusted script 前提である。process handle は Python interpreter 内だけで管理され、アプリ終了後の child process の扱いは保証しない。

外部 Python fallback は `execute()` ごとに subprocess を起動するため、従来の `py.execute()` による Core API 登録は後続スクリプトへ残らなかった。`PythonEngine::registerPreludeCode()` を追加し、Core API の Python 定義を各 external execution に再投入するようにした。これにより pure Python の `artifact.core.*` helper は external runtime でも使える。`artifact.*` の C++ callbacks は in-process bridge を必要とするため external runtime では引き続き未対応。

- `path_exists` / `is_file` / `is_directory` / `list_directory`
- `read_text` / `write_text` / `create_directory` / `delete_file`
- `copy_file` / `move_file`
- `start_process` / `process_status` / `terminate_process` / `forget_process`

API 契約とサンプルは `docs/technical/ARTIFACT_PYTHON_API_GUIDE.md` に記録した。静的確認のみで、ビルド、Python wrapper compile、runtime、Windows process／filesystem behavior は未検証。sandbox／permission prompt、設定ストア編集、large-file streaming、process output capture は未実装。

## Static Audit (2026-07-25)

計画時点から実装が進み、`ArtifactCore::PythonEngine` に Python 初期化／終了、文字列・ファイル実行、式評価、global 値、C++ function 登録、stdout／stderr callback、interactive console line、search path 管理がある。`CorePythonAPI` は math／color／DSP／system／composition API を登録し、`ArtifactPythonAPI` は選択 layer の rename／cleanup／trim 等を公開する。App 起動時の script scan、Python Hook Manager、Script Menu、WorkspaceAutomation／MCP 経由の自動化経路も確認できる。

一方、計画が想定した pybind11 による `ArtifactCore`／`ArtifactStudio` の型付き Python object export、独立した `ScriptingConsoleWidget`（QPlainTextEdit REPL、syntax highlight、completion）、`app`／`project`／`selected_layers` の直接オブジェクト公開、render queue の完全な Python API、headless CLI 実行、sandbox／権限・実行時間制限、runtime の Python interpreter／output redirect 検証は未確認である。現状は登録関数を中心とした bridge で、型安全な object model と専用 console UI は別途必要である。

判定: **Python 実行基盤と限定 API は実装済み。** Phase 1 の full bridge、Phase 2 の専用 console、Phase 3 の headless／plugin workflow は未完了または未検証である。

## 現行コード監査 (2026-08-15)

`PythonEngine` は pybind11／外部 Python fallback、execute／evaluate、登録関数・global、stdout callback、複数行 console line を持ち、`CorePythonAPI`／`ArtifactPythonHookManager` から限定 API を登録できる。専用 `ScriptingConsoleWidget`、typed object model の全面 export、sandbox／権限・時間制限、履歴・補完、headless CLI の一貫した受入れは現行コードでは確認できない。したがって Python bridge の基盤は進展済みだが、Phase 1 の full bridge と Phase 2〜3 は未完了・runtime 検証待ちとする。

## Update 2026-12-10 — Wrapper 外部化

公開 `artifact.*` wrapper を `Artifact/src/Export/Python/artifact_api.py` に分離し、C++ callback 登録後に読み込むようにした。Artifact の `ArtifactPythonAPIScripts` target は build runtime directory へ同 file を copy し、`ARTIFACT_DEPLOY_DIR` があれば配布先の `scripts/internal` にも copy する。wrapper の引数整理・純 Python helper の変更は既存 C++ binary で反復できる。一方、新規 native callback、C++ bridge、layer init params の変更には Artifact の C++ build が必要。

Python API の次の実装 slice は [NFP24: Python API のレイヤー種別拡張](MILESTONE_NFP24_PYTHON_LAYER_TYPES_2026-11-29.md)。source path／registered Footage ID を受け取る layer 作成 wrapper と native init-param mapping を追加した。runtime build、script、保存／再読込の確認は未実施。
