# MILESTONE: ピッチ保持タイムストレッチの本番接続（DAW04）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/DAW_LIKE_AUDIO_FEASIBILITY_2026-11-29.md` §2.2
**優先度:** 効果 高 / コスト M

## 1. 目的

既に実装されている `AudioTimeStretchProcessor` のピッチ保持経路を、音声レイヤーとオフライン処理から呼べるようにする。

## 2. 現状（静的事実）

- `ArtifactCore/include/Time/TimeRemap.ixx:175-225`: `setPreservePitch()` / `processTimeStretch()` / `processTimeStretchFFT()` / `processTimeStretchSimple()` を公開。
- `ArtifactCore/src/Time/TimeRemap.cpp:380-395`: preserve-pitch 指定時に `processTimeStretchFFT` へディスパッチ。
- 同 `:429-487`: 実体は Hann 窓 OLA グレイン（analysisHop=512, synthesisHop=analysisHop/ratio）。**FFT ではなく位相累積も無い**。
- `SuperSlowMotionEffect` も processor を持つ（`TimeRemap.ixx:309-310`）が、`TimeRemap.cpp:841-1080` は `.audio()` を呼ばない。
- 利用箇所はテストのみ（`tests/ArtifactCore/CompositionTransformTimeContractTest.cpp:662-694`）で、しかも非ピッチ保持の `Simple` 経路。
- 本番音声は `Artifact/src/Layer/ArtifactAudioLayer.cpp:1264-1330` の線形補間。

## 3. スコープ

### 対象

- ピッチ保持 processor を `ArtifactAudioLayer` の再生速度経路へ接続
- `processTimeStretchFFT()` の位相累積（真の phase vocoder）化
- fail-closed 契約（失敗時は現行の線形補間へ戻す）

### 非対象

- タイムリマップ曲線 UI（`MILESTONE_TIME_WARP_CURVE_2026-07-07.md` の範囲）
- 新しいグレインアルゴリズムの研究

## 4. 実装フェーズ

### Phase 1: 接続

1. `AudioTimeStretchProcessor` を音声レイヤーのサンプル生成経路へ注入
2. `preservePitch` フラグは既定 false（既存出力を維持）
3. サンプルレート／チャンネル数を明示的に渡す

### Phase 2: 位相累積

1. `processTimeStretchFFT()` に位相進歩の推定と再合成を追加
2. 関数名と実装を一致させる（または名前を変更して契約を明文化）
3. 既存 `Simple` 経路は維持

### Phase 3: 検証

1. 0.5x 再生でピッチが変わらないこと（正弦波 fixture）
2. 1.0x で元と一致
3. 失敗時に線形補間へ安全にフォールバック

## 5. 受入条件

- [ ] 本番コードから processor が呼ばれる
- [ ] 0.5x / 1.5x でピッチが保たれる
- [ ] 既定値で既存出力と一致
- [ ] ホットパスでバッファを毎回再確保しない

## 6. リスク

- OLA の位相不連続で「メタル的な音」が出る（Phase 2 の必須理由）
- 長い音声でレイテンシとメモリが増える

## 7. 見積

Phase 1: 8–12h / Phase 2: 16–24h / Phase 3: 8h → 合計 32–44h

## 8. 未検証・要確認

- 知覚品質の評価条件（正弦波・ speech・音楽の fixture と許容差）
- `SuperSlowMotionEffect` の audio 経路を同時に有効化するか
