# MILESTONE: AudioMixerChannelStrip の FX チェーン配線（#09）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §3-9
**優先度:** 効果 中 / コスト S

## 1. 目的

Mixer のストリップ単位でエフェクトを追加できる公開 API を、実際の音声処理へ接続する。現状は ID 文字列を保持するだけで音に影響しない。

## 2. 現状（静的事実）

- `Artifact/src/Audio/ArtifactAudioMixer.cpp:296-299`: `AudioMixerChannelStrip::addEffect()` は `impl_->effectChain_.append(effectId)` のみ。
- 同 `:316-318`: `effects()` がそのリストを返すだけ。
- `Artifact/src/Widgets/ArtifactCompositionAudioMixerWidget.cpp:410`: 未使用・常に空であることを明記。
- 実 FX は `Artifact/src/Widgets/ArtifactCompositionAudioMixerPresentation.cpp:710` が `AudioBus` へ直接追加している。
- `MILESTONE_MULTICHANNEL_AUDIO_OUTPUT_2026-07-02.md:224` はストリップが `AudioBus` を持つと述べるのみ。

## 3. スコープ

### 対象

- `addEffect()` から `coreBus_->addEffect()` への橋渡し
- ストリップ UI からの FX 追加／削除／順序変更
- 既存 Presentation の直接追加経路と一本化

### 非対象

- 新しい audio effect の実装
- マルチチャンネル出力の変更

## 4. 実装フェーズ

### Phase 1: 配線

1. `addEffect()` が effect インスタンスを生成し、`coreBus_` へ追加する
2. 失敗時に `effectChain_` へ追加しない（状態の不整合を防ぐ）
3. 削除／移動 API を同じ経路に載せる

### Phase 2: UI 統合

1. Widget 側の「未使用」パスをストリップ API 経由へ変更
2. Presentation の直接追加を 1 か所に集約
3. 既存 FX 設定の保存／再読込

### Phase 3: 検証

1. ストリップから追加した FX が再生に効くこと
2. 順序変更が音に反映されること

## 5. 受入条件

- [ ] `addEffect()` が実際のバスへ反映される
- [ ] 効果が保存／再読込で往復する
- [ ] 二重追加で二重に鳴らない
- [ ] 既存 Presentation 経路の挙動が変わらない

## 6. リスク

- 文字列 ID から実 effect を生成するファクトリが未整備なら、配線前にファクトリが必要
- Presentation と Widget の両方から追加され、二重適用になる

## 7. 見積

Phase 1: 3–4h / Phase 2: 3–5h / Phase 3: 2h → 合計 8–11h

## 8. 未検証・要確認

- `effectChain_` の文字列 ID を effect 生成へ変換する既存 API の有無
- `coreBus_` が null のときの挙動
