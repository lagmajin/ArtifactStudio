# MILESTONE: ストリップ・メーターを実 RMS/ピークへ（DAW11）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/DAW_LIKE_AUDIO_FEASIBILITY_2026-11-29.md` §2.4
**優先度:** 効果 高 / コスト S

## 1. 目的

コンポジション・ミキサーのストリップ・メーターがフェーダー位置を表示している問題を直し、実測の RMS／ピークを表示する。

## 2. 現状（静的事実）

- `Artifact/src/Audio/ArtifactAudioMixer.cpp:520-543`: 全ストリップを `volumeToMeterDb(strip->volume())` で設定し、`:530-532` に「参照値であり実 RMS ではない」とコメント。実 RMS が渡るのはマスターだけ（`:542-543`）。
- `Artifact/src/Widgets/ArtifactCompositionAudioMixerPresentation.cpp:1351-1352`: その合成値を `AudioLevelMeterWidget` へ渡す。`:1716` ではマスターの実値を使う。
- `ArtifactCore/include/Audio/AudioBus.ixx:117-120`: `getPeakLevel(int)` / `getRMSLevel(int)` が任意チャンネルに対して存在する。
- `Artifact/src/Audio/ArtifactAudioWaveform.cpp:519-629`: `AudioLevelMeter`（attack/release, peak-hold, clip 信号）は実装済みだがインスタンスが無い。

## 3. スコープ

### 対象

- 各バス／ストリップから実 RMS／ピークを取得してメーターへ渡す
- 既存 `AudioLevelMeter` をストリップにインスタンス化
- クリップ表示のしきい値を 1 か所で定義

### 非対象

- 新しいメーター描画（`QPainter` 禁止、既存ウィジェットを流用）
- ピークホールド時間の UI 公開（既定値のみ）

## 4. 実装フェーズ

### Phase 1: データ源の切替

1. `applyLayerVolume()` のメーター書き込みをバス実測値へ変更
2.  audio が無いストリップは 0（または -inf）を返す
3. マスター経路は現行を維持

### Phase 2: メーター・インスタンス

1. ストリップ生成時に `AudioLevelMeter` を 1 つ確保
2. フレーム中は値の更新のみ（再確保なし）
3. ピークホールド／クリップ信号を既存 UI へ接続

### Phase 3: 検証

1. フェーダーを動かしてもメーターが同じなら値が正しい
2. 音量を上げてクリップすると表示が出る
3. 無音ストリップが 0 になる

## 5. 受入条件

- [ ] メーターがフェーダーではなく信号を追う
- [ ] クリップ表示が機能する
- [ ] ホットパスでアロケーションがない
- [ ] マスター表示が回帰しない

## 6. リスク

- 実測値のスケール（線形か dB か）が既存 UI とずれる
- メーター更新がフレーム中にロックを取る

## 7. 見積

Phase 1: 3h / Phase 2: 4–5h / Phase 3: 2h → 合計 9–10h

## 8. 未検証・要確認

- `AudioLevelMeter` のスレッド前提（音声スレッドか UI スレッドか）
- 既存 `AudioLevelMeterWidget` が受け取る値の単位
