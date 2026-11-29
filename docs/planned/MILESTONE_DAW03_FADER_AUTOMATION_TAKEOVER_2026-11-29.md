# MILESTONE: フェーダーのオートメーション・テイクオーバー（DAW03）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/DAW_LIKE_AUDIO_FEASIBILITY_2026-11-29.md` §2.1
**優先度:** 効果 高 / コスト M

## 1. 目的

`audio.volume` / `audio.pan` にキーがあるとき、再生中にミキサーのフェーダーを動かすと、その時点のキーを上書き／挿入できるようにする。現在はベース値を書くだけで再生中に無視される。

## 2. 現状（静的事実）

- `Artifact/src/Audio/ArtifactAudioMixer.cpp:88-101`: `applyLayerVolume()` はレイヤーのベース `setVolume()` のみを更新。
- `Artifact/src/Widgets/ArtifactCompositionAudioMixerPresentation.cpp:1359-1381`: ベース値の `SetLayerPropertyValueCommand` を記録。
- `Artifact/src/Layer/ArtifactAudioLayer.cpp:1114-1115`: `getAudio()` はキーがあれば `interpolateValue(RationalTime(blockFrame, fps))` を優先。
- 同 `:805-807`: `setLayerPropertyValue` からベースの `setVolume` への変換が存在するのみ。
- ストリップには「オートメーション中」表示も Touch/Write モードも無い。

## 3. スコープ

### 対象

- フェーダー操作時の「現在フレームへキーを書く」経路（既存キーフレームコマンドを再利用）
- 通常モード（ベース値を書く）と書き込みモードの明示的な切替
- ストリップへの自動化状態表示（既存の状態表示ウィジェットを流用）

### 非対象

- フルの Read/Touch/Latch/Write モード実装（`MILESTONE_AUDIO_MIXER_DESIGN_AUDIT_2026-07-04.md:50` の範囲）
- 新しいイベント／シグナル配線

## 4. 実装フェーズ

### Phase 1: 書き込み先の選択

1. 操作時に「キーあり・再生中・書き込みモード」なら現在フレームのキーを更新／挿入
2. それ以外は従来のベース値更新を維持
3. 両者を 1 Undo にまとめる

### Phase 2: UI

1. 既存のフェーダー／パン・ウィジェットにモード表示を追加
2. モード切替は既存メニュー／ショートカット基盤に載せる（固定キー禁止）
3. キーが無いときは書き込みモードを選べないようにする

### Phase 3: 検証

1. 再生中にフェーダーを動かすとキーが増える
2. 停止中はベース値だけが変わる
3. Undo / Redo、保存／再読込が往復する

## 5. 受入条件

- [ ] キーがあるトラックでフェーダーが効く
- [ ] 書き込みモードで現在フレームにキーが入る
- [ ] 通常モードの従来挙動が変わらない
- [ ] 新規シグナル／スロットなし

## 6. リスク

- 再生中に毎フレームキーを作るとキー数が爆発する（操作開始／終了の境界で 1 キーにまとめる）
- フレームと音声ブロックのタイムベースがずれる

## 7. 見積

Phase 1: 6–8h / Phase 2: 6–8h / Phase 3: 5h → 合計 17–21h

## 8. 未検証・要確認

- 既存キーフレーム挿入コマンドの API 名
- 再生中の現在フレームを取得する既存サービス経路
