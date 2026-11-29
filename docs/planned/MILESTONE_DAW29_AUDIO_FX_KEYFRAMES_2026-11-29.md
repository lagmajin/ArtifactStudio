# MILESTONE: 音声 FX パラメータのキーフレーム（DAW29）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/DAW_LIKE_AUDIO_FEASIBILITY_2026-11-29.md` §5
**優先度:** 効果 中 / コスト L

## 1. 目的

コンプのしきい値やフィルタのカットオフを時間沿いに変化させられるようにする。現在は FX パラメータが即時値だけを持つ。

## 2. 現状（静的事実）

- `ArtifactCore/include/Audio/AudioEffect.ixx:18-25,44-51`: `EffectParameter` は素の値のみでキーフレーム API が無い。
- `Artifact/include/Audio/Effects/ArtifactAudioEffectBase.ixx:86-87`: 即時の set/get のみ。
- `Artifact/src/Widgets/ArtifactCompositionAudioMixerPresentation.cpp:747-760`: 編集を一回限りの Undo スナップショットで包むだけで、キー操作が無い。
- キーフレーム API はレイヤー（視覚）エフェクト側にのみ存在（`Artifact/include/AI/WorkspaceAutomation.ixx:245,251,4499,4758`）。
- `Artifact/include/VST/VSTHost.ixx:62` の `isAutomatable` は `VSTHost.cpp:541` で常に true を返すが、自動化 UI から消費されていない。
- `MILESTONE_AUDIO_MIXER_DESIGN_AUDIT_2026-07-04.md:50` は Read/Touch/Latch/Write のモード欠落、`MILESTONE_AUDIO_ROUTING_DEPTH_2026-08-20.md:53` はオートメーションを延期として扱う。

## 3. スコープ

### 対象

- 音声 FX パラメータに keyframe track を保持する契約
- 再生フレームでの補間評価（バス処理へ渡す値を 1 か所で解決）
- DAW03 のフェーダー自動化と同じ時間軸／モードを共有

### 非対象

- フル DAW オートメーションモード（Read/Touch/Latch/Write）の完成
- VST パラメータの自動化（まず組み込み FX のみ）

## 4. 実装フェーズ

### Phase 1: データモデル

1. `EffectParameter` にキー列を追加（値が無い場合は従来どおり）
2. 補間評価を 1 か所で行い、即時値を上書きしない
3. 保存／再読込の往復

### Phase 2: 評価経路

1. バス処理のフレーム開始時にパラメータ値を解決
2. ホットパスでコンテナを生成しない（事前確保済み track を参照）
3. キーが無いときのオーバーヘッドをゼロに近づける

### Phase 3: 検証

1. カットオフにキーを打つと時間沿いに変わる
2. キーを消すと即時値に戻る
3. Undo / Redo、保存／再読込が往復する

## 5. 受入条件

- [ ] 音声 FX パラメータにキーが打てる
- [ ] 再生中に補間値が使われる
- [ ] キーなしで既存挙動
- [ ] ホットパスで新規確保がない

## 6. リスク

- 音声ブロックとコンポフレームの時間解像度が異なる
- パラメータ変更とキー評価が競合し、意図しない値になる（DAW18 の Undo 境界と調整が必要）

## 7. 見積

Phase 1: 12–16h / Phase 2: 14–20h / Phase 3: 8h → 合計 34–44h

## 8. 未検証・要確認

- 既存の `SetLayerPropertyValueCommand` を音声 FX パラメータへ流用できるか
- DAW03 の「書き込みモード」とどう統合するか
