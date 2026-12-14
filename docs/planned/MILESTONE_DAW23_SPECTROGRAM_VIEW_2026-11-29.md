# MILESTONE: 波形エディタのスペクトログラム表示（DAW23）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/DAW_LIKE_AUDIO_FEASIBILITY_2026-11-29.md` §5
**優先度:** 効果 中 / コスト M

## 1. 目的

振幅だけの波形に時間−周波数表示を重ね、ノイズやクリックの周波数帯を特定できるようにする。

## 2. 現状（静的事実）

- `Artifact/include/Audio/ArtifactAudioWaveform.ixx:124-127`: `AudioAnalyzer::computeSpectrogram(segment, timeSteps)` を公開。
- `Artifact/src/Audio/ArtifactAudioWaveform.cpp:405-435`: FFT による時間スライス実装が存在。
- `Artifact/include/Widgets/AudioPreviewWidget.ixx:56-92`: `AudioWaveformWidget` は 1 次元のサンプルピーク／位置のみを描き、`computeSpectrogram()` を呼ばない（本番呼び出しゼロ）。
- `docs/planned/MILESTONE_AUDIO_WAVEFORM_2026-03-29.md:28-30` は現在フレームのスペクトラム重ね合わせで、時間−周波数面ではない。
- `docs/planned/DIAGNOSTIC_SYSTEM_BACKLOG.md:6,23-24` はタスク診断用 GPU `AcousticSpectrogramPass` で、編集 UI ではない。

## 3. スコープ

### 対象

- `computeSpectrogram()` の結果を波形エディタの描画データへ渡す
- 時間軸を波形と揃え、周波数軸に目盛りを付ける
- 表示解像度（timeSteps / FFT サイズ）の選択

### 非対象

- 新しい FFT／GPU パス（`MILESTONE_*` の診断用パスを流用しない）
- スペクトログラム上の直接編集

## 4. 実装フェーズ

### Phase 1: データ接続

1. 選択範囲を `computeSpectrogram()` へ渡す
2. 結果を描画用の固定サイズバッファへ格納（フレーム中に再確保しない）
3. 範囲外・短いセグメントを安全に拒否

### Phase 2: 表示

1. 既存の波形描画基盤に時間−周波数面を追加（新規 `QPainter` 合成禁止）
2. 周波数目盛りと対数／リニア切替
3. 波形との縦位置を同期

### Phase 3: 検証

1. 正弦波スイープが斜めの帯として見える
2. 無音が均一な背景になる
3. 長い音声でメモリが増え続けない

## 5. 受入条件

- [ ] スペクトログラムが表示される
- [ ] 時間軸が波形と一致
- [ ] フレーム中に大きな配列を確保しない
- [ ] 既存波形表示が回帰しない

## 6. リスク

- 計算コストが選択範囲に比例し、UI が固まる（コールドパスで計算）
- カラーマップの視認性が素材に依存する

## 7. 見積

Phase 1: 6h / Phase 2: 10–14h / Phase 3: 5h → 合計 21–25h

## 8. 未検証・要確認

- 既存ウィジェットの描画が renderer DTO か `QPainter` か（AGENTS.md 準拠の確認）
- `computeSpectrogram()` の出力スケール（dB か振幅か）
