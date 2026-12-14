# キーボードショートカットカスタマイズUIの実装

**ステータス:** In Progress

**最終更新:** 2026-09-07
**マイルストーン**: M-SC-1 Keyboard Shortcuts Customization UI
**作成日**: 2026-04-10
**見積もり**: 12-16h
**優先度**: Low (細かいUX改善)

## 2026-08-15 現行コード照合

- ✅ `ShortcutBindings` は多数の `ShortcutId`、既定 `QKeySequence`、現在値、`setShortcut()`、event matching、JSON serialize／load、reset-to-defaults を持つ。
- ✅ `ApplicationSettingDialog` の Shortcut page はカテゴリ／検索可能な設定表、キー入力、保存／適用、既定値リセット、JSON preset export／import を提供している。
- ✅ Menu、Timeline、Composition、Viewer、Project、Render 等は中央の `ShortcutBindings` からショートカットを参照し、変更値を各 UI へ適用する経路がある。
- ⚠️ 旧案の専用 `ArtifactShortcutEditorDialog` とワークスペース別 preset は現行構成では確認できない。競合検出／上書き確認も、Shortcut page の静的コード上で完全な警告 UI として確認できない。
- ⏳ QWERTY／JIS差、コンテキスト別競合、runtime 再バインドの全 action、preset バージョン移行、実機 QA は未完了。

## 2026-09-07 実装更新

- Settings > Shortcuts に Artifact Studio / Blender tool keys / After Effects current defaults / Custom のpreset選択を追加。
- Context列、context filter、action／shortcut検索、同一context内の重複検出を追加。
- JSON import後と手動編集後はCustomとして扱う。既存のimport/export、Apply、Reset経路は維持する。
- BlenderのG/R/S連続操作とtransform controllerは今回の対象外。設定UIは既存actionとして実行可能な範囲だけを変更する。

## 概要

After Effects では、ユーザーがキーボードショートカットを自由にカスタマイズできる。
これを実装することで、ユーザーのワークフローに合わせた効率的な操作環境を提供する。

## 機能仕様

### ショートカット設定ダイアログ
**メインインターフェース:**
- カテゴリ別ツリー表示
  - `General` (新規, 開く, 保存, etc.)
  - `Timeline` (再生, 停止, キーフレーム操作, etc.)
  - `Composition` (ズーム, パン, 選択, etc.)
  - `Tools` (選択, ペン, マスク, etc.)
  - `Layers` (新規作成, 複製, 削除, etc.)

- 検索バー (コマンド名でフィルタ)
- ショートカット入力フィールド
- 競合検出と警告表示

### ショートカット割り当て機能
**サポートするキー組み合わせ:**
- 単一キー (A-Z, 0-9)
- 修飾キー + 単一キー (Ctrl+A, Alt+F1, Shift+Delete)
- ファンクションキー (F1-F12)
- 特殊キー (Space, Enter, Tab, etc.)

**競合解決:**
- 既存ショートカットの上書き確認
- 複数コマンド間での競合検出
- デフォルトに戻す機能

### プリセット管理
- `Default` (AE互換プリセット)
- `Custom` (ユーザー設定)
- プリセットの保存/読み込み
- ワークスペース別プリセット

## 実装要件
- 新規ダイアログ: `ArtifactShortcutEditorDialog`
- 設定保存: JSON 形式のショートカット設定ファイル
- ランタイム適用: 設定変更時の即時反映
- undo/redo 非対応 (設定変更のため)

### 実装場所
- `Artifact/src/Widgets/Dialogs/ArtifactShortcutEditorDialog.cppm` (新規)
- `Artifact/src/Core/ArtifactShortcutManager.cppm` (新規)
- メニュー: `Edit > Keyboard Shortcuts...`

## 技術的考慮
- QKeySequence/QShortcut の活用
- JSON 設定ファイルのバージョン管理
- 国際化対応 (QWERTY/JIS配列考慮)
- パフォーマンス: ショートカット解決の高速化

## AEとの差別化
- より詳細なカテゴリ分け
- 検索機能付き
- 競合検出の高度化
- ワークスペース別プリセット

## テストケース
- 各種キー組み合わせの割り当て/検出
- 競合時の警告表示
- プリセットの保存/読み込み
- 設定の永続化
- 国際キーボード配列対応
