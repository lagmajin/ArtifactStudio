# MILESTONE: VST スタブのエフェクトメニュー露出停止（DAW15）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/DAW_LIKE_AUDIO_FEASIBILITY_2026-11-29.md` §2.5
**優先度:** 効果 中 / コスト S

## 1. 目的

空パスの VST スタブが「Effect」としてメニューに並び、挿入しても何も処理しない状態を止める。

## 2. 現状（静的事実）

- `Artifact/src/Audio/Effects/AudioEffectsInit.cpp:37-39,68-69`: `"vst2"` / `"vst3"` を `createUnloadedVSTEffect()` として登録。実体は `createVSTEffect(std::string{})`。
- `Artifact/src/VST/VSTEffect.cpp:184-190`: 空パスのとき `loadPlugin()` をスキップし、no-op の "VST Effect" を返す（`Artifact/include/VST/VSTEffect.ixx:63`）。
- 両ミキサーの追加メニューはレジストリ ID をすべて列挙する（`AudioMixerWidget.cpp:456-477`, `ArtifactCompositionAudioMixerPresentation.cpp:665-693`）。
- そのためユーザーは「処理しないエフェクト」を挿入できる。

## 3. スコープ

### 対象

- スタブ登録をメニュー列挙から除外（またはロード済みプラグインのみ列挙）
- スタブを編集対象にした既存プロジェクトの読み込み時警告
- DAW14 のプラグイン挿入導線へ統合

### 非対象

- `createUnloadedVSTEffect()` 自体の削除（内部利用の可能性があるため残す）
- VST ホストのロード処理

## 4. 実装フェーズ

### Phase 1: 列挙のフィルタ

1. レジストリに「メニュー表示可否」を追加（文字列ではなく bool で保持）
2. スタブ登録時は表示不可にする
3. 既存の組み込み効果は従来どおり表示

### Phase 2: 既存データ

1. スタブが保存されたプロジェクトを読み込んだら警告を出す
2. 自動削除はしない（ユーザー判断に委ねる）
3. 警告は既存の診断経路に載せる（新規シグナル禁止）

### Phase 3: 検証

1. メニューから VST スタブが消える
2. 組み込み FX の数が変わらない
3. 古いプロジェクトが開ける

## 5. 受入条件

- [ ] no-op エフェクトがメニューに出ない
- [ ] 既存プロジェクトが回帰しない
- [ ] 新規シグナル／スロットなし

## 6. リスク

- `createUnloadedVSTEffect()` を内部的に使うコードがあると、列挙除外でも挙動が変わる可能性
- メニュー項目数を前提にしたテストがある

## 7. 見積

Phase 1: 2h / Phase 2: 2h / Phase 3: 1h → 合計 5h

## 8. 未検証・要確認

- `createUnloadedVSTEffect()` の他呼び出し箇所
- DAW14 と同じメニューを触るため、実装順を合わせる必要がある
