# MILESTONE: コンポジション・ミキサーへのプラグイン挿入（DAW14）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/DAW_LIKE_AUDIO_FEASIBILITY_2026-11-29.md` §2.5
**優先度:** 効果 高 / コスト M

## 1. 目的

プライマリのコンポジション・ミキサーから VST3/VST2/CLAP プラグインを挿入し、ネイティブ UI を開けるようにする。ホストと UI は既に別ウィジェットに存在する。

## 2. 現状（静的事実）

- `Artifact/src/Widgets/ArtifactCompositionAudioMixerPresentation.cpp:658-716`: 「エフェクトを追加」は `ArtifactAudioEffectManager::getAvailableEffects()` のみを列挙。
- 同 `:718-839`: メニューは Edit Parameters / Remove / Duplicate / Enable / Move のみで、プラグイン挿入も「プラグイン UI を開く」も無い。
- `Artifact/src/Widgets/AudioMixerWidget.cpp:479-536`: VST3/VST2/CLAP の挿入を実装。`:564-574`: ネイティブエディタのダイアログを実装。
- ただし `AudioMixerWidget` は `ArtifactCompositionAudioMixerWidget.cpp:260` の埋め込みサブパネルに留まる。
- `MILESTONE_AUDIO_PLUGIN_EDITOR_WINDOWS_2026-09-24.md` はそのサブパネルの話で、`MILESTONE_VST3_HOST_2026-07-03.md` はホスト内部。

## 3. スコープ

### 対象

- コンポジション・ミキサーの FX メニューへ「プラグインを追加」を追加
- 既存の挿入処理／エディタダイアログを再利用（新規実装なし）
- 挿入したプラグインの保存／再読込とバス chain への反映

### 非対象

- VST3/CLAP ホスト自体の改修
- プラグインのスキャン／検索パス UI（候補プール）

## 4. 実装フェーズ

### Phase 1: 経路の共有化

1. `AudioMixerWidget` の挿入処理を再利用できる関数へ切り出す
2. コンポジション側の FX メニューからそれを呼ぶ
3. 空パスのスタブ（DAW15）は候補から除外

### Phase 2: エディタと保存

1. 「プラグイン UI を開く」を既存ダイアログへ接続
2. プラグイン ID／パラメータを既存バスの JSON へ保存
3. 再読込時にプラグインを復元（失敗時は無効として保持）

### Phase 3: 検証

1. コンポジション・ミキサーから VST3 を挿入できる
2. UI が開き、変更が音に反映される
3. 保存→再起動→再読込で復元される

## 5. 受入条件

- [ ] 3 形式のプラグインが挿入できる
- [ ] ネイティブ UI が開く
- [ ] 保存／再読込が往復する
- [ ] 新規シグナル／スロットなし

## 6. リスク

- ダイアログの所有権が 2 つのミキサーで競合する
- プラグイン復元失敗時にプロジェクト全体が開けなくなる

## 7. 見積

Phase 1: 6–8h / Phase 2: 12–16h / Phase 3: 8h → 合計 26–32h

## 8. 未検証・要確認

- 既存のバス JSON がプラグイン ID を保持できるか
- サブパネルとプライマリミキサーで同じバスを同時に編集した場合の挙動
