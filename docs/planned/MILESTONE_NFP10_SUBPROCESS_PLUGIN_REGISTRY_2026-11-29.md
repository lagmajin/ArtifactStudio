# MILESTONE: サブプロセスプラグインのレジストリ登録（#10）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §3-10
**優先度:** 効果 高 / コスト M

## 1. 目的

サンドボックス（サブプロセス）で読み込んだプラグインも、DLL プラグインと同じくレジストリへ登録され、レイヤー／エフェクトファクトリを提供できるようにする。

## 2. 現状（静的事実）

- `Artifact/src/Plugin/PluginLoader.cpp:177-235`: `loadSubprocessPlugin()` はサンドボックス起動と `result.success = true` のみ。
- 同 DLL 経路 `:128-129` は `registry.registerPlugin(pd)`、`:138-140` は `onPluginLoaded(...)` を呼ぶ。
- サブプロセス経路には両方とも存在しない。
- `Artifact/src/Plugin/PluginLayerFactory.cpp:95`: `PluginLoadMode::DllInProcess` を固定しており、`:259-264` のサブプロセス分岐は通常到達しない。
- `MILESTONE_PLUGIN_PRODUCTION_HARDENING.md:17` は固定値を指摘するが、登録漏れは未記載。

## 3. スコープ

### 対象

- `loadSubprocessPlugin()` からの `ArtifactPluginRegistry::registerPlugin()`
- `onPluginLoaded()` コールバックの発火
- ロードモード選択（Auto / Dll / Subprocess）を固定値から解放

### 非対象

- サンドボックスプロトコル自体の再設計（`docs/spec/PLUGIN_ARCHITECTURE.md:153` の TBD の範囲）
- プラグインのホットリロード

## 4. 実装フェーズ

### Phase 1: 登録の対称化

1. DLL 経路と同じタイミングで register / callback を呼ぶ
2. 失敗時は登録しない（成功フラグとレジストリ状態を一致させる）

### Phase 2: ロードモード

1. `PluginLayerFactory.cpp:95` の固定を設定／フォールバック結果から選ぶように変更
2. DLL 失敗時の Auto フォールバックでサブプロセスへ移行できるようにする
3. 新規シグナル／スロットは追加せず既存コールバックを利用

### Phase 3: 検証

1. サブプロセス読み込み時にプラグイン一覧へ表示される
2. そのプラグインのレイヤーが作成できる
3. DLL 失敗→サブプロセスへ自動切替できる

## 5. 受入条件

- [ ] サブプロセスプラグインがレジストリに現れる
- [ ] `onPluginLoaded()` が発火する
- [ ] Auto フォールバックが機能する
- [ ] 失敗時にゴースト登録が残らない

## 6. リスク

- サブプロセスの能力を DLL と同じとみなすと、ファクトリ呼び出しがプロセス間境界を越えて失敗する
- 登録順の変更で既存プラグインの優先度が変わる

## 7. 見積

Phase 1: 4h / Phase 2: 8–12h / Phase 3: 5h → 合計 17–21h

## 8. 未検証・要確認

- サブプロセスプラグインがレイヤー／エフェクトファクトリを提供できるプロトコルか
- `onPluginLoaded()` の呼び出しスレッド（UI スレッド前提か）
