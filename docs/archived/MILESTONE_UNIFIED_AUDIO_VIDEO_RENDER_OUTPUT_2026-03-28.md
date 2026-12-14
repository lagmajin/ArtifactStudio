> **SUPERSEDED** — 2026-08-04: 統合先 [MILESTONE_AUDIO_PLAYBACK_STABILIZATION_2026-03-28.md](../planned/MILESTONE_AUDIO_PLAYBACK_STABILIZATION_2026-03-28.md)

# マイルストーン: Unified Audio / Video Render Output

**最終更新:** 2026-11-10

> 2026-03-28 作成

## 目的

レンダーキューで出した video 出力に、音声を同時に含められるようにする。

ここでいう「同時」は、レンダー時に video を単独で出し、その後の統合工程で audio を mux して最終出力を作ることを含む。まずは安定性を優先し、video-only の既存経路を壊さない。

---

## 現状

現時点のレンダーキューは実質 video-only で動いている。

一方で `ArtifactCore` には、video と audio を後段でまとめるための `FFmpegAudioEncoder::muxAudioWithVideo()` がすでにある。

つまり、必要なのはゼロからの音声実装ではなく、既存の video render と audio mux を一つの出力導線にまとめること。

---

## 方針

### 原則

1. 既存の video-only render を壊さない
2. 音声は optional にする
3. まずは mux 後段の統合から始める
4. 音声ソースは composition / layer から取る
5. 出力失敗時に video-only 成果を失わない

### 想定する出力形

- video-only
- audio-only
- muxed audio+video
- image sequence + separate audio

---

## Phase 1: Output Contract

### 目的

ジョブが video / audio / mux のどれを出すかを明示する。

### 作業項目

- render job に audio 出力モードを追加する
- container / codec / audio codec / bitrate を分離する
- audio 有無でジョブ状態を変えない

### 完了条件

- video-only と muxed の両方を区別できる
- 既存ジョブの意味が壊れない

---

## Phase 2: Audio Source Extraction

### 目的

レンダー用 audio を composition から取り出せるようにする。

### 作業項目

- audio layer / video layer の audio を render 用に収集する
- sample rate / channels を出力設定へ合わせる
- duration / frame range から audio 区間を切る

### 完了条件

- 1 ジョブ分の音声素材を作れる
- seek / range 変更に追従できる

---

## Phase 3: Mux Integration

### 目的

video 出力と audio 出力を最終ファイルにまとめる。

### 作業項目

- `FFmpegAudioEncoder::muxAudioWithVideo()` を render workflow に接続する
- audio codec の既定値を決める
- mux 失敗時の fallback を定義する

### 完了条件

- mp4 / mov 系で音声付き出力ができる
- video-only フォールバックが残る

---

## Phase 4: UI / Workflow

### 目的

音声付き出力を render UI から選べるようにする。

### 作業項目

- output setting dialog に audio toggle を追加する
- audio codec / bitrate の表示を追加する
- render queue で mux 状態を見えるようにする

### 完了条件

- audio 付き出力を選んでも迷わない
- 設定名と実際の挙動が一致する

---

## Non-Goals

- 完全な NLE 風 audio track editor
- 音声のリアルタイム waveform 合成
- 完全な multi-track mux editor
- codec ごとの高度な音声最適化

---

## Related

- `ArtifactCore/src/Image/FFmpegAudioEncoder.cpp`
- `Artifact/src/Render/ArtifactRenderQueueService.cpp`
- `Artifact/src/Render/ArtifactRenderQueuePresets.cpp`
- `docs/planned/MILESTONE_AUDIO_LAYER_INTEGRATION_2026-03-27.md`
- `docs/planned/MILESTONE_AUDIO_PLAYBACK_STABILIZATION_2026-03-28.md`

## Current Status

2026-03-28 時点では、render queue は video-only が基本で、audio は後段 mux のための土台がある段階。
この milestone で、audio / video を一つの出力導線にまとめる。

## 2026-07-25 実装監査

判定: Phase 1〜4 の統合経路は実装済み。audio extraction／mux の runtime 成否、複雑な seek・range、失敗時の video-only 保持は未検証。

- `ArtifactRenderJob` に integrated render、audio source path、audio codec、bitrate、channel mode、sample rate があり、JSON 保存/読込にも含まれる。
- composition audio は render snapshot から WAV に書き出し、外部 audio source と合わせて `FFmpegAudioEncoder::muxAudioWithVideo()` へ渡す。video は一時ファイルへ出し、mux 成功後に最終 output へ置き換える経路がある。
- audio の有無、external source、integratedRenderEnabled を組み合わせて video-only と muxed output を分岐し、audio export 失敗時には外部音声へ切り替えるか job failure とする処理がある。
- Render Queue UI/API には audio source、audio codec、bitrate、channel、sample rate の編集経路が存在する。
- ただし composition の複数 audio layer の mix 規約、frame range と audio trim の精度、mux failure 後に video-only 成果を残す保証、container/codec ごとの alpha・metadata・sync の実機検証は未確認。
- よって基本統合は実装済みだが、受け入れ条件を満たす runtime parity と障害時の成果物保持は未検証。

ビルド・実行確認はリポジトリ方針により未実施。
