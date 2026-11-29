# MILESTONE: 詳細ミキサーの FX スロット動的化（DAW19）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/DAW_LIKE_AUDIO_FEASIBILITY_2026-11-29.md` §5
**優先度:** 効果 中 / コスト S

## 1. 目的

詳細ミキサーの FX ラックを 4 つ固定ではなく、実際のエフェクト数に合わせて増減できるようにする。

## 2. 現状（静的事実）

- `Artifact/src/Widgets/AudioMixerWidget.cpp:624`: `for (int i = 0; i < 4; ++i) fxLayout->addWidget(new AudioEffectSlotWidget(bus, i, this));` とリテラル固定。
- `ArtifactCore/include/Audio/AudioBus.ixx:82-89`: `addEffect()` / `insertEffect()` / `getEffectCount()` は上限を持たない。
- `Artifact/src/Widgets/ArtifactCompositionAudioMixerPresentation.cpp:268-279`: コンポジション側は `getEffectCount()` でチェーン全体を読む。
- 挿入自体は `AudioMixerWidget.cpp:468-475,490-513,534-536` で可能だが、5 番目以降にスロットが無く、バイパス／削除操作もできない。

## 3. スコープ

### 対象

- `getEffectCount()` に合わせてスロットを生成／破棄
- 追加／削除後も順序とインデックスが一致する
- 既存の 4 スロット表示は最初の 4 つとして維持

### 非対象

- エフェクト数の上限導入（必要なら別途）
- スロット UI の再デザイン（QtCSS 禁止）

## 4. 実装フェーズ

### Phase 1: 同期関数

1. チェーン長とウィジェット数を比較して差分を調整する関数を追加
2. 挿入／削除／移動の既存コマンド後にその関数を呼ぶ
3. 新規シグナル／スロットは追加しない

### Phase 2: 表示

1. 5 番目以降のスロットにもバイパス／削除ボタンを表示
2. スクロール可能な領域に収める（既存レイアウトを利用）
3. 空スロットは従来どおり「追加」を促す

### Phase 3: 検証

1. 5 つ挿入すると 5 つ表示される
2. 途中を削除すると番号が詰まる
3. 4 つ以内の既存プロジェクトが回帰しない

## 5. 受入条件

- [ ] 任意の数の FX が管理できる
- [ ] 順序と UI スロットが一致する
- [ ] 既存表示が変わらない
- [ ] フレーム中にウィジェットを作らない

## 6. リスク

- ウィジェット再生成でフォーカスや編集中の値が失われる
- チェーン長が変わらない場合に不要な再構築が走る

## 7. 見積

Phase 1: 3h / Phase 2: 3h / Phase 3: 2h → 合計 8h

## 8. 未検証・要確認

- `AudioEffectSlotWidget` の生成コスト
- DAW18 の Undo 境界と呼び出し順をどう揃えるか
