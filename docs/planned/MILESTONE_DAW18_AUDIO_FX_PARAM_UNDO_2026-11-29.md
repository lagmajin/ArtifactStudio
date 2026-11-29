# MILESTONE: 音声 FX パラメータ編集の Undo 接続（DAW18）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/DAW_LIKE_AUDIO_FEASIBILITY_2026-11-29.md` §5
**優先度:** 効果 高 / コスト M

## 1. 目的

ミキサーから EQ／コンプのパラメータを変更したとき、1 操作が Undo スタックに載るようにする。現在は値が保存されるだけで取り消せない。

## 2. 現状（静的事実）

- `Artifact/src/Widgets/AudioMixerWidget.cpp:401-408,415-417,431-433`: 汎用パラメータエディタがスピン／コンボのコールバックから直接 `setParameter()` / `setParameterValue()` を呼ぶ。before スナップショットも UndoCommand も無い。
- 同 `:556-562`: 詳細ミキサー側には Undo コールバック自体が存在しない。
- `Artifact/src/Widgets/ArtifactCompositionAudioMixerPresentation.cpp:747-761`: "Edit Parameters..." は `QDialog::finished` で空の mutator を使って `applyBusEffectChange()` を呼ぶ。
- 同 `:298-303`: `before = mixer->serialize()` をその時点で取り、`before == after` なら false を返すため、履歴が一切 push されない。
- 値自体は `ArtifactCore/include/Audio/AudioEffect.ixx:57-66` の `toJson()` で永続化される（＝欠けているのは編集境界だけ）。

## 3. スコープ

### 対象

- パラメータ編集の開始／終了を 1 つの Undo 境界にまとめる
- 空 mutator 経路を修正し、変更があったときだけ履歴を push
- 両ミキサー（詳細パネル／コンポジション側）で同じ境界を共有

### 非対象

- 新しい Undo コマンド体系の導入（既存コマンドを再利用）
- パラメータのオートメーション（DAW29 で扱う）

## 4. 実装フェーズ

### Phase 1: 境界の確定

1. 編集開始時に effect の JSON スナップショットを保持
2. 編集終了時に差分を比較し、変更があれば 1 コマンドを発行
3. 連続したスピン操作を 1 操作にまとめる（マージ policy を既定する）

### Phase 2: 既存関数の修正

1. `applyBusEffectChange()` の空 mutator を実際の変更内容へ置き換え
2. `before == after` の早期 return を履歴登録前に移動
3. 詳細ミキサーの Undo コールバックを既存のサービス経路へ接続（新規 signals 禁止）

### Phase 3: 検証

1. パラメータ変更を 1 回 Undo で戻せる
2. 変更が無いときは履歴が増えない
3. 保存／再読込が往復する

## 5. 受入条件

- [ ] 両ミキサーから Undo できる
- [ ] 空操作で履歴が汚れない
- [ ] 既存のバス編集 Undo が回帰しない
- [ ] 新規シグナル／スロットなし

## 6. リスク

- ドラッグ中の連続変更をマージしすぎると、意図した複数操作が 1 つになる
- JSON スナップショットの取得がフレーム中に走ると重い

## 7. 見積

Phase 1: 4h / Phase 2: 6–8h / Phase 3: 4h → 合計 14–16h

## 8. 未検証・要確認

- 既存 `applyBusEffectChange()` のシグネチャと呼び出し箇所
- DAW17（FX プリセット）と同じ編集境界を共有できるか
