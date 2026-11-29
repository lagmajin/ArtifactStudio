# MILESTONE: コンプのゲインリダクション・メーター（DAW20）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/DAW_LIKE_AUDIO_FEASIBILITY_2026-11-29.md` §5
**優先度:** 効果 中 / コスト S

## 1. 目的

ミキサーの GR バーが常に空の状態を直し、実際のコンプの圧縮量を表示する。

## 2. 現状（静的事実）

- `ArtifactCore/src/Audio/AudioBus.cpp:544-555`: `getGainReduction()` は `ArtifactCore::AudioCompressor` だけを `dynamicPointerCast` で認識し、それ以外は `1.0f`（無圧縮）を返す。
- `Artifact/include/Audio/Effects/CompressorEffect.ixx:15`: 製品で挿入されるのは別型の `Artifact::CompressorEffect`（専用の `envelopeDb_` / `threshold_` を `:40-48` に持つ）。登録は `Artifact/src/Audio/Effects/AudioEffectsInit.cpp:44`。
- `Artifact/src/Widgets/AudioMixerWidget.cpp:1082-1087`: オレンジの GR バーを `bus_->getGainReduction()` から描き、`< 0.99f` のときだけ描画する。
- したがって実際のミキサー挿入ではバーが出ない。

## 3. スコープ

### 対象

- `AudioEffect` / `ArtifactAbstractAudioEffect` にゲインリダクション取得の共通契約を追加
- `CompressorEffect` が圧縮量を返すようにする
- `AudioBus::getGainReduction()` が共通契約経由で値を集約

### 非対象

- コンプのアルゴリズム変更
- 新しいメーター描画（既存バーを流用、`QPainter` 新規追加禁止）

## 4. 実装フェーズ

### Phase 1: 共通契約

1. 効果基底に `gainReduction()` を追加（既定 1.0 = 無圧縮）
2. `Artifact::CompressorEffect` が内部エンベロープから値を返す
3. Core 型も同じ契約に載せる（互換維持）

### Phase 2: 集約と表示

1. `AudioBus::getGainReduction()` から型分岐を撤廃し、契約経由で取得
2. 複数コンプがある場合は最小値（ strongest reduction）を返す
3. 既存バーの描画条件を維持

### Phase 3: 検証

1. コンプを挿入して信号を入れるとバーが出る
2. コンプが無いとバーが出ない
3. 既存コアコンプのテストが回帰しない

## 5. 受入条件

- [ ] GR が実際に表示される
- [ ] 無圧縮で 1.0 が返る
- [ ] 型依存の分岐が消える
- [ ] ホットパスで文字列を生成しない

## 6. リスク

- 共通契約を追加すると全音声エフェクトの ABI に影響する
- 複数コンプの集約規則を誤ると表示が過大／過小になる

## 7. 見積

Phase 1: 4–6h / Phase 2: 3h / Phase 3: 3h → 合計 10–12h

## 8. 未検証・要確認

- `Artifact::CompressorEffect` が圧縮量を既に内部保持しているか
- `MILESTONE_AUDIO_BUS_INDEPENDENT_TEST_2026-10-15.md:13` の GR テストをどう拡張するか
