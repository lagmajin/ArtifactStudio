# MILESTONE: LUFS トレンド表示（DAW27）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/DAW_LIKE_AUDIO_FEASIBILITY_2026-11-29.md` §5
**優先度:** 効果 中 / コスト M

## 1. 目的

内部に保持されているラウドネス窓の履歴を時間系列として表示し、長い素材での音量ドリフトやダイナミクス変化を見えるようにする。

## 2. 現状（静的事実）

- `ArtifactCore/include/Audio/AudioSpectrum.ixx:94-100`: `std::vector<LoudnessWindow>`（startFrame / frameCount / meanSquare / lufs）を bounded で保持。
- `ArtifactCore/src/Audio/AudioSpectrum.cpp:217-257`: 3 秒窓を prune し、short-term エネルギーと 10/95 パーセンタイル LRA を計算。
- 出力はスカラー `getShortTermLufs()` / `getLoudnessRangeLufs()` のみ（`AudioSpectrum.ixx:56-65`）。
- `Artifact/src/Widgets/AudioMixerWidget.cpp:968-974`: 静的な 5 行テキストラベルを描くだけで、履歴の consumer が存在しない。
- `MILESTONE_BROADCAST_MEDIA_FOUNDATION_2026-08-06.md:57-65` は測定値と正常化で、時系列 UI は無い。

## 3. スコープ

### 対象

- 内部履歴を読み取る API（コピーではなく参照、値型）
- 横軸＝時間、縦軸＝LUFS のトレンド描画（既存ウィジェットの描画方式を流用）
- Momentary / Short-term の切替

### 非対象

- 新しい窓算法（既存の 3 秒窓を維持）
- DAW26 の JSON 書き出し（値の共有は DAW26 に委譲）

## 4. 実装フェーズ

### Phase 1: 履歴 API

1. 履歴への読み取り専用アクセスを追加
2. 窓数・サンプル数を固定容量で公開（フレーム中にコピーしない）
3. 空履歴を安全に扱う

### Phase 2: 描画

1. 既存のミキサー表示にトレンド領域を追加（新規 QPainter 合成禁止）
2. 目盛りと現在値を表示
3. 切替で Momentary / Short-term の系列を選ぶ

### Phase 3: 検証

1. 音量を上げるとトレンドが上がる
2. 無音で下限に張り付く
3. 长时间再生でメモリが増えない

## 5. 受入条件

- [ ] トレンドが時間系列で表示される
- [ ] 2 系列が切替できる
- [ ] 履歴が bounded のまま
- [ ] フレーム中にベクタをコピーしない

## 6. リスク

- 履歴の公開 API を安易に追加すると変更可能性を広げる（読み取り専用に限定）
- 描画頻度が高いと UI が重くなる

## 7. 見積

Phase 1: 3h / Phase 2: 8–12h / Phase 3: 4h → 合計 15–19h

## 8. 未検証・要確認

- `LoudnessWindow` が公開型か（非公開なら読み取り API の戻り値を設計）
- 既存ラベルを残すかトレンドに置き換えるか
