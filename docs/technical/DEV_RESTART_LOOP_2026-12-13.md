**最終更新:** 2026-12-13

# C++ 開発ループ（監視→ビルド→プロジェクト復元付き再起動）

## 目的

Artifact / ArtifactCore の C++ は静的リンクのためプロセス内ホットリロードはできない。本スクリプトは開発専用の代替として、ソース監視 → 増分ビルド → プロジェクトを開き直した再起動、を自動化する。

関連: シェーダ/スクリプト等の実行時再読込は [`SHADER_HOT_RELOAD_2026-12-13.md`](SHADER_HOT_RELOAD_2026-12-13.md) を参照（そちらで足りる変更には本ループ不要）。

## 使い方

```
# プロジェクトを指定して起動し、以降のC++変更で自動ビルド+再起動
.\tools\Watch-ArtifactDevRestart.ps1 -ProjectPath C:\work\myproject.artifactproj

# 起動前にビルド
.\tools\Watch-ArtifactDevRestart.ps1 -ProjectPath C:\work\myproject.artifactproj -BuildFirst
```

主なスイッチ: `-BuildDir`（既定 `out/build/x64-Debug-Agent-Clang24SLOC`）/ `-Target`（既定 `Artifact`）/ `-ExePath` / `-WatchDir` / `-DebounceSec`（既定2）/ `-SkipBuild`（再起動のみ）/ `-NoLaunch`（ビルドのみ）/ `-DryRun`（実行せず計画を表示）/ `-GracefulOnly`（強制終了せず再起動を中止）/ `-KillAppOnExit`。

## 動作

1. `.cpp/.ixx/.cppm/.h/.hpp/.c/.cc/.cxx` の変更を `FileSystemWatcher` で監視し、デバウンス（変化が安定してから）でまとめる。
2. `cmake --build <BuildDir> --target Artifact --parallel 8`（`VSLANG=1033`）。失敗時は実行中アプリを止めず、監視を続ける。
3. 成功時はスクリプトが起動したアプリを `CloseMainWindow` で閉じ（最大10秒）、応答がなければ警告の上で強制終了し、同じプロジェクトパスで再起動する（アプリは位置引数でプロジェクトを開く）。
4. Ctrl+C で監視を終了する。既定ではアプリは起動したまま残る（`-KillAppOnExit` で同時に止める）。

## 状態復元の限界

- 再オープンされるのはスクリプト起動時の `-ProjectPath`。アプリ内で別プロジェクトへ切り替えても追従しない。
- 強制終了時は未保存変更が失われる可能性がある（アプリの AutoSaveManager 復旧ポイントが次回起動時に復旧を促す場合がある）。編集保存後にビルドが終わる運用が前提。`-GracefulOnly` を付けると、閉じなければ再起動自体を中止する。
- 本ループは開発専用であり、配布ビルドや通常起動の経路には影響しない。

## 検証状況（2026-12-13 時点）

- スクリプト構文チェック合格。
- `-DryRun` で一時ディレクトリの変更検知→デバウンス→ビルドコマンド表示→再起動表示までを確認。
- `-SkipBuild` + ダミーアプリ（timeout.exe）で、起動→変更検知→CloseMainWindow失敗時の強制終了フォールバック→新PIDで再起動、までを確認。
- 実ビルド（`--target Artifact`）の成功経路は未検証: 現在のツリーでは無関係な `ArtifactLayerEditorWidget.cpp` の clang SLoc アサーション（既知問題）でAppRuntimeビルドが停止するため成功しない。失敗時はアプリを保持する分岐はコード検査済みだが、実行での確認は未実施。
