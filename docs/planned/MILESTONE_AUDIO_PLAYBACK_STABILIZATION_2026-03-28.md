# マイルストーン: Audio Playback Stabilization

**ステータス:** In Progress

**最終更新:** 2026-08-15
ステータス: Phase 1〜2／4 基盤実装済み、Phase 3 sample rate 正規化・Phase 4 診断スナップショット静的実装済み（channel 契約・実機検証待ち）

> 2026-03-28 作成

## 目的

Audio playback を、素材や再生開始タイミングの差に対してより安定させる。

このマイルストーンは、`ArtifactPlaybackEngine`、`AudioRenderer`、`AudioRingBuffer`、`ArtifactVideoLayer` の接続を見直し、
`underflow` / `overflow` / format mismatch / start-up glitch を減らすことを狙う。

---

## 背景

現状の audio path は、再生ループが `composition_->getAudio()` を都度積み、`AudioRenderer` が ring buffer から hardware へ吐き出す構造になっている。

そのため、以下が起きやすい。

- 再生開始直後の underrun
- seek 後の buffer 再構築不足
- 素材ごとの sample rate / channel 差による揺れ
- レイヤーが一瞬でも供給を落とした時の無音化

---

## 方針

### 原則

1. start 時は先に少し溜めてから出す
2. stop / seek 時に stale buffer を残さない
3. hardware clock に対して過剰に追従しすぎない
4. format / sample rate の違いはできるだけ renderer 側で吸収する
5. 失敗した時は silence で落とし、クラッシュや大きな glitch にしない

### 想定対象

- `ArtifactPlaybackEngine`
- `AudioRenderer`
- `AudioRingBuffer`
- `QtAudioBackend`
- `WASAPIBackend`
- `ArtifactAudioLayer`
- `ArtifactVideoLayer`

---

## 既存資産

- `Artifact/src/Playback/ArtifactPlaybackEngine.cpp`
- `ArtifactCore/src/Audio/AudioRenderer.cpp`
- `ArtifactCore/src/Audio/AudioRingBuffer.cpp`
- `ArtifactCore/src/Audio/QtAudioBackend.cppm`
- `ArtifactCore/src/Audio/WASAPIDevice.cppm`
- `Artifact/src/Layer/ArtifactAudioLayer.cpp`
- `Artifact/src/Layer/ArtifactVideoLayer.cpp`
- `Artifact/docs/MILESTONE_AUDIO_ENGINE_2026-03.md`
- `docs/planned/MILESTONE_AUDIO_LAYER_INTEGRATION_2026-03-27.md`

---

## Phase 1: Start-up Pre-roll

### 目的

再生開始直後の underrun を減らす。

### 作業項目

- backend start 前に一定量 buffer を貯める
- start 時に ring buffer を消さない
- pre-roll threshold と steady-state threshold を分ける

### 完了条件

- 再生開始直後の無音や途切れが減る
- start と close の責務が分かれる

---

## Phase 2: Seek / Stop Hygiene

### 目的

seek / stop 後の stale data を整理する。

### 作業項目

- stop 時に buffer を clear
- closeDevice 時に buffer を clear
- seek 時に audioNextFrame_ と buffer を再同期

### 完了条件

- seek 後に古い音が混ざらない
- stop / restart で音の残骸が出ない

---

## Phase 3: Format Normalization

### 目的

素材ごとの audio format 差を吸収する。

### 作業項目

- sample rate の正規化
- mono / stereo の扱い統一
- `ArtifactAudioLayer` と `ArtifactVideoLayer` の供給形式整理

### 完了条件

- 素材差で再生安定性が崩れにくい
- renderer 側の変換が一貫する

---

## Phase 4: Clock / Buffer Feedback

### 目的

audio state を見える化して再生の追い込みをしやすくする。

### 作業項目

- underflow / overflow の簡易 diagnostics
- buffer 水位の可視化
- audio clock と frame clock のずれ監視

### 完了条件

- どこで崩れているか分かる
- playback service の追従を調整しやすい

---

## Recommended Order

1. Phase 1
2. Phase 2
3. Phase 3
4. Phase 4

---

## Current Status

2026-03-28 時点で、`ArtifactPlaybackEngine` の pre-roll と `AudioRenderer` の buffer hygiene を入れて、開始直後の underrun を減らす方向へ進めている。

あわせて `AudioRenderer` の underflow / overflow カウンタを公開し、Phase 4 の diagnostics へつなげられる状態にした。

この文書は、`MILESTONE_AUDIO_ENGINE_2026-03.md` の派生として、実運用の glitch を減らすための workstream として扱う。

## 2026-07-25 実装監査

判定: Phase 1〜2 と Phase 4 の基盤は実装済み。Phase 3 の統一 format 契約と実機での underrun/seek 同期検証は未完了。

- `ArtifactPlaybackEngine` は target/start threshold を分けた pre-roll、buffer 水位を見ながらの供給、枯渇時の silence 補填、audio resync 時の clear を持つ。
- `AudioRenderer` 側の bufferedFrames、underflow/overflow 観測と、stop/close/seek 周辺の buffer hygiene が playback engine と接続されている。
- `ArtifactPlaybackEngine::audioDiagnostics()` / `ArtifactPlaybackService::audioDiagnostics()` / `ArtifactAudioService::playbackDiagnostics()` で device、buffer水位、実sample rate／channel数、format mismatch、open retry、resync、clock correction、underflow、overflow のスナップショットを取得できる。
- App Debugger の playback diagnostics 表示へ device、buffer、format、underflow／overflow を接続した。
- renderer 実sample rate と source が異なる場合、enqueue 前に線形リサンプリングする経路を追加した。channel downmix は既存 Core renderer に委譲する。
- format mismatch カウンタは composition 切替時にリセットし、診断対象の境界を明確にした。
- seek 系は media source の decoder flush／cursor 更新を含む経路があり、AudioLayer/VideoLayer の音声供給も mixer・playback へ接続されている。

## Update 2026-08-15 — 順序監査

現行コードで pre-roll、buffer threshold、seek／stop 時の `clearBuffer()`、silence 補填、source sample rate の線形 resampling、underflow／overflow／format mismatch diagnostics、FFmpeg decoder flush を再確認した。コード上で追加すべき重複経路は見つからなかった。

未完了または未検証なのは、全 channel layout の実機受入、device clock drift、seek／stop／restart 後の stale audio、実機 underrun 改善効果である。今回はビルド・テストを実行していない。

## 2026-08-15 現行コード監査

- `ArtifactPlaybackEngine` は target/start threshold を分けた pre-roll、buffer 水位を見ながらの供給、枯渇時の silence 補填、audio resync 時の clear を持つ。
- `AudioRenderer` の bufferedFrames、underflow/overflow、stop/close/seek の buffer hygiene と、App Debugger の playback diagnostics 表示まで静的に確認できる。
- renderer 実 sample rate への線形 resampling、decoder flush／cursor 更新、AudioLayer/VideoLayer の音声供給経路も実装されている。
- ただし全 channel layout の正規化、seek 後 stale audio の完全排除、underrun/overflow の実機結果、device clock drift の runtime parity はコード検索だけでは証明できない。
- よって静的基盤は進んでいるが、Phase 3 の統一 channel 契約と実機検証は未完了として扱う。
- ただし全 backend の sample rate/channel 正規化契約、hardware clock と frame clock の drift correction、seek/stop/restart 後の stale audio が混ざらないことの実機確認、underrun 低減効果の runtime 測定は未確認。スクラブ側は stop に加えて start/re-entry 時にも旧バッファを破棄する静的対策を追加済み。
- buffer 水位や counters の公開は diagnostics の基盤だが、ユーザー向けの継続的な表示・記録と再生テスト行列は未確認。

ビルド・実行確認はリポジトリ方針により未実施。

## Update 2026-08-15

- `ArtifactPlaybackEngine` の pre-roll／buffer threshold／silence 補填／resync clear、`AudioRenderer` の buffer hygiene と underflow／overflow counters を再確認。
- sample rate の線形 resampling、decoder flush／cursor 更新、AudioLayer／VideoLayer の供給、App Debugger の playback diagnostics 接続を確認。
- 全 channel layout の正規化、device clock drift、seek／stop／restart 後の stale audio、underrun 改善効果、継続的な診断記録と実機テスト行列は未完了・未検証。

`ArtifactPlaybackService` の内部 audio clock fallback を再確認し、controller だけでなく `ArtifactPlaybackEngine` にも `audioOffsetSeconds_` と `audioTimer_` を渡すよう修正した。外部 clock provider 未設定時も、engine の既存 `syncWithAudioClock()` が内部 audio clock を参照できる状態になった。device clock drift、seek 後の実音声一致、実機での補正効果は引き続き未検証とする。

## Update 2026-08-15 — M-RD-7 統合先確認

M-RD-7 は本書へ統合済みのため、別系統の audio/video mux 実装は追加しない。render queue 側の integrated render／音声設定／`muxAudioWithVideo()` 接続と、playback 側の pre-roll／resync／diagnostics はそれぞれ現行コードに存在する。残課題は channel layout、device clock drift、seek 後の同期、mux／再生の実機受入れである。
