# MILESTONE: 伸縮／ピッチのミキサー FX 登録（DAW22）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/DAW_LIKE_AUDIO_FEASIBILITY_2026-11-29.md` §5
**優先度:** 効果 中 / コスト M

## 1. 目的

DAW04/DAW05 で整備したピッチ保持・ピッチシフトを、ミキサーのチャンネル FX として挿入できるようにする。

## 2. 現状（静的事実）

- `Artifact/src/Audio/Effects/AudioEffectsInit.cpp:41-70`: 25 の組み込みエフェクト（compressor 〜 vibrato, VST2/3）を登録するが、`pitch_shift` / `time_stretch` / `tempo` は無い。
- `Artifact/include/Audio/Effects/ArtifactAudioEffectManager.ixx:55-58`: `createEffect()` が唯一のファクトリ面で、ミキサーは `ArtifactCompositionAudioMixerPresentation.cpp:676,701,776` からこれを使う。
- 未登録の効果は挿入も保存もできない。
- DSP 部品は存在: `ArtifactCore/include/Audio/DSP/DelayLine.ixx`, `AllPassFilter.ixx`, `LFO.ixx` と `AudioTimeStretchProcessor`（DAW04）。

## 3. スコープ

### 対象

- `pitch_shift` / `time_stretch` の 2 つの音声 FX を登録
- パラメータ（半音数／レート／ピッチ保持）を既存の `AudioEffectParameter` に載せる
- 保存／再読込と Undo 境界（DAW18）への接続

### 非対象

- 新しい DSP（DAW04/05 を呼ぶだけ）
- リアルタイム Monitor 用の低レイテンシ経路

## 4. 実装フェーズ

### Phase 1: エフェクト型

1. 2 つのクラスを既存 `ArtifactAbstractAudioEffect` 経路で定義
2. `process()` が既存 DSP を呼ぶ薄い実装に留める
3. 既定値は中立（0 半音／レート 1.0）

### Phase 2: 登録と UI

1. `AudioEffectsInit` に 2 つを追加
2. 既存の FX メニュー／パラメータエディタに自動で現れることを確認
3. DAW16 の Enum UI を適用

### Phase 3: 検証

1. 挿入して半音を変えると音程が変わる
2. レートを変えると長さが変わり、ピッチ保持フラグが効く
3. 保存→再読込で設定が残る

## 5. 受入条件

- [ ] 2 FX がメニューに出る
- [ ] パラメータが編集・保存される
- [ ] 中立設定で元と一致
- [ ] DAW18 の Undo が効く

## 6. リスク

- バスのリアルタイム処理で DAW04 のグレインが重い
- 既存の FX 数を前提にしたテストが失敗する

## 7. 見積

Phase 1: 8–12h / Phase 2: 4–6h / Phase 3: 6h → 合計 18–24h

## 8. 未検証・要確認

- ミキサー FX が固定バッファ長で動くか（グレインの先読みが可能か）
- DAW04 の完了前に着手すべきではない依存関係
