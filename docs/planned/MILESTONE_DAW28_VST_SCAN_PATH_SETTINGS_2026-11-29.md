# MILESTONE: VST／CLAP スキャンパスの設定公開（DAW28）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/DAW_LIKE_AUDIO_FEASIBILITY_2026-11-29.md` §5
**優先度:** 効果 中 / コスト M

## 1. 目的

プラグインの検索パスを設定画面で管理し、挿入のたびにファイルを選び直さなくて済むようにする。

## 2. 現状（静的事実）

- `Artifact/include/VST/VSTHost.ixx:74-77,85-91`: `scanPlugins()` / `addSearchPath()` / `getPluginInfo()` / `getPluginParameters()` を公開。
- `Artifact/src/VST/VSTHost.cpp:243-253`: 既定パスをハードコード。`:297` の `scanPlugins()` に呼び出し箇所ゼロ。
- `ArtifactCore/include/CLAP/CLAPHost.ixx:647`, `src/CLAP/CLAPHost.cpp:1364`: `scanPlugins()` はあるがアプリからの呼び出しが無い。
- `Artifact/src/Widgets/Dialog/ApplicationSettingDialog.cpp:3102-3159`: `appDir/plugins` だけを `QPluginLoader` で走査し、`:3230-3249` で Qt プラグインのロード／アンロード only。
- ミキサーへの挿入は毎回ファイルダイアログ（`AudioMixerWidget.cpp:480-520`）。
- `MILESTONE_VST3_HOST_2026-07-03.md:153,162` は検索パスを共有基盤として挙げ、統合ブラウザ（C4）を計画するが、Settings の露出は無い。

## 3. スコープ

### 対象

- 設定画面に検索パス一覧（追加／削除／再スキャン）を追加
- 既存 `addSearchPath()` / `scanPlugins()` を呼ぶ薄いサービス API
- スキャン結果の保持と保存／再読込

### 非対象

- 統合プラグインブラウザ（`MILESTONE_VST3_HOST_2026-07-03.md` C4 の範囲）
- 新しいプラグイン形式の対応

## 4. 実装フェーズ

### Phase 1: API

1. VST / CLAP のスキャンを 1 つのサービス API から呼ぶ
2. 既定パスは既存ハードコードを維持し、ユーザー設定を上乗せ
3. 結果を値型（ID / パス / 表示名）で返す

### Phase 2: UI

1. 既存設定ダイアログにパス一覧を追加（QtCSS 禁止）
2. 追加／削除／再スキャンを既存ボタンで操作
3. 保存／再読込でパスが残る

### Phase 3: 検証

1. パスを追加してスキャンするとプラグインが見つかる
2. 削除すると再スキャンで消える
3. 既存の Qt プラグイン設定が回帰しない

## 5. 受入条件

- [ ] 検索パスが設定できる
- [ ] `scanPlugins()` が呼ばれる
- [ ] 保存／再読込が往復する
- [ ] 新規シグナル／スロットなし

## 6. リスク

- スキャンが UI スレッドをブロックする
- CLAP と VST で設定の所在が別になり、ユーザーが混乱する

## 7. 見積

Phase 1: 5h / Phase 2: 8–10h / Phase 3: 5h → 合計 18–20h

## 8. 未検証・要確認

- `VSTHost` と `CLAPHost` の所有権（シングルトンかインスタンスか）
- スキャン結果をどの設定ファイルへ保存するか
