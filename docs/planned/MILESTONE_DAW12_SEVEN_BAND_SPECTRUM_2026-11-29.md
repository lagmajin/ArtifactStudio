# MILESTONE: 7 バンド・スペクトラム表示（DAW12）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/DAW_LIKE_AUDIO_FEASIBILITY_2026-11-29.md` §2.4
**優先度:** 効果 中 / コスト S

## 1. 目的

計算済みだが誰も読まない 7 バンド能量を、周波数ラベル付きの読みやすい表示へ変える。EQ 判断を音だけでなく目でできるようにする。

## 2. 現状（静的事実）

- `Artifact/src/Audio/ArtifactAudioWaveform.cpp:467-515`: `AudioAnalyzer::computeBands()` が Sub Bass / Bass / Low Mid / Mid / High Mid / Presence / Brilliance のエネルギーを返す。
- `Artifact/include/Audio/ArtifactAudioWaveform.ixx:142-149`: `BandInfo{name, lowFreq, highFreq, energy}` を公開。
- 呼び出し箇所ゼロ。
- `Artifact/src/Widgets/SpectrumAnalyzerWidget.cpp:27-43,57-79`: 名前なし 32 本のバーと減衰を描くだけ。Hz 軸・ピークホールドなし。
- 入力は `Artifact/src/Widgets/AudioMixerWidget.cpp:955` から渡される。

## 3. スコープ

### 対象

- `computeBands()` を既存スペクトラム・ウィジェットのデータ源へ接続
- バンド名と Hz 範囲のラベル表示
- ピークホールド線（既存ウィジェットの描画方式を維持）

### 非対象

- 新しい FFT の実装
- `MILESTONE_PRO_MONITORING_SCOPES_2026-08-08.md` の映像カラースコープ

## 4. 実装フェーズ

### Phase 1: 接続

1. `computeBands()` の結果をウィジェットの描画データへ渡す
2. 既存 32 バーの経路は残し、表示モードで切替
3. 非有限エネルギーは 0 として扱う

### Phase 2: 表示

1. 7 バンドの名前と Hz 範囲を描画（既存 theme token）
2. ピークホールドを追加
3. 高さ・幅の変化でレイアウトが崩れないこと

### Phase 3: 検証

1. 既知の正弦波が対応バンドで最大になる
2. 無音で全バンドが 0
3. モード切替で既存表示が戻る

## 5. 受入条件

- [ ] 7 バンドと Hz が表示される
- [ ] 既存 32 バー表示が回帰しない
- [ ] 新規 `QPainter` 直接描画なし（既存ウィジェットを変更）
- [ ] フレーム中に文字列を生成しない

## 6. リスク

- バンド境界の重複で同じエネルギーが 2 回表示される
- 既存ウィジェットの描画コードを触ると他画面に影響する

## 7. 見積

Phase 1: 2h / Phase 2: 4h / Phase 3: 2h → 合計 8h

## 8. 未検証・要確認

- `computeBands()` の出力スケール（dB か線形か）
- 既存ウィジェットのサイズ契約
