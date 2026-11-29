# MILESTONE: FFmpeg 再生速度の音声デコードへの反映（DAW21）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/DAW_LIKE_AUDIO_FEASIBILITY_2026-11-29.md` §5
**優先度:** 効果 中 / コスト M

## 1. 目的

`MediaPlaybackController::setPlaybackSpeed()` が保存されるだけで音声に反映されない状態を直し、Contents Viewer／media 経路でも速度変更が効くようにする。

## 2. 現状（静的事実）

- `ArtifactCore/include/Media/MediaPlaybackController.ixx:140-141`: `setPlaybackSpeed()` を公開。
- `ArtifactCore/src/Media/MediaPlaybackController.cpp:1185-1188`: 値をクランプして保持するだけ。`:1221,1230`: backend 再オープン時に保持するだけ。`:1520`: `info` に報告するだけ。
- 音声経路 `:1440-1487` は `audioDecoder_->decodeFrameDetailed()` と `setAudioOutputSampleRate()` のみ。
- `ArtifactCore/include/Media/MediaAudioDecoder.ixx:84-89`: `ResamplingConfig` に ratio / tempo が無い。`.cpp:95-138`: `SwrContext` に入出力レート・レイアウト・形式のみを設定。
- 対して `PlaybackClock` / `PlaybackEngine` は速度を適用するため、同じ設定が経路ごとに違う意味を持つ。

## 3. スコープ

### 対象

- 速度を音声デコーダ側のリサンプリング比率へ渡す経路
- `ResamplingConfig` に比率を追加（既定 1.0）
- 再生エンジン側との二重適用を避ける契約

### 非対象

- DAW07（ピッチ保持）のアルゴリズム（まず速度を効かせる）
- 映像フレームレートの変更

## 4. 実装フェーズ

### Phase 1: 契約

1. `ResamplingConfig` に `speedRatio` を追加
2. 速度 1.0 で既存と同じ `SwrContext` 設定になることを確認
3. 非有限値・0 を拒否

### Phase 2: 配線

1. `MediaPlaybackController` が速度変更時にデコーダ設定を更新
2. 既に再生中のバッファをどう扱うか（次チャンクから反映）を明文化
3. 再生エンジン経路と二重に効かないよう、所有者を 1 つに決める

### Phase 3: 検証

1. 0.75x で音声が長くなる
2. 1.0x で元と一致
3. Contents Viewer と Timeline で結果が一致

## 5. 受入条件

- [ ] 速度が media 音声経路に反映される
- [ ] 二重適用がない
- [ ] 既定値で既存出力と一致
- [ ] ホットパスでコンテキストを再生成しない

## 6. リスク

- 速度変更ごとに `SwrContext` を作り直すと音が途切れる
- 再生エンジンと media コントローラの両方が速度を持つため、優先順位を誤る

## 7. 見積

Phase 1: 4h / Phase 2: 8–12h / Phase 3: 6h → 合計 18–22h

## 8. 未検証・要確認

- `MILESTONE_CONTENTS_VIEWER_INDEPENDENT_TEST_2026-10-15.md:57-71` の resampler 契約との整合
- 速度変更が映像フレームへも反映されるべきか
