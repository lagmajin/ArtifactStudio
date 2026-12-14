# マイルストーン: オーディオレイヤー統合

**ステータス:** In Progress

**最終更新:** 2026-12-09

## Update 2026-12-09 — Preserve Pitch / Pitch Shift（オーディオレイヤー拡充 第2弾）

- **Preserve Pitch**: `audio.preservePitch` を追加。非 time-remap 経路で `playbackRate != 1` のとき、trim 窓を Core `AudioTimeStretchProcessor`（Hann OLA grain、位相ボコーダではない）でストレッチしてからサンプリングする。ストレッチ結果は fingerprint（窓境界/rate/反転/シフト/チャンネル）付きでキャッシュし、ブロック毎の再計算を回避。loop/crossfade/fade/volume/pan はストレッチ後バッファに対して同じ契約で適用される。
- **Pitch Shift**: `audio.pitchShiftSemitones`（±24st、duration は保持）。ストレッチ後（または rate=1 の生窓）に duration-preserving なリサンプルで適用する。`AudioSyncTools::pitchShift` の「持続時間不変」コメントと実挙動（linear interp で長さが変わる）の不整合は既存のまま layer 側では解消した。
- **persist / UI**: JSON `audio.preservePitch` / `audio.pitchShiftSemitones`、Inspector Audio グループの Preserve Pitch / Pitch Shift 行、routing を接続。
- **テスト**: `AudioLayerRenderQueueIntegrationTest.PreservePitchAndPitchShift` を追加（2x rate でのゼロ交差数比較、+12st の doubling、RMS 維持、round-trip）。未実行。
- **未検証**: ビルド・テスト・実機すべて未実行。要確認: OLA ストレッチの音質と境界、cache の per-fingerprint 再利用、reverse+stretch の位相、loop+stretch の境界。
ステータス: Phase 1〜4 主要経路実装済み（runtime parity・異常系 UX 検証待ち、静的確認 2026-07-29）

> 2026-03-27 作成

## 現状サマリー

`ArtifactAudioLayer` は既に存在し、`loadFromPath()` / `volume` / `mute` / `hasAudio()` / `getAudio()` まで持っている。
つまり「音声を layer として保持し、composition 再生へ流す」ための土台はある。

現行コードでは AudioService の layer bus、Timeline／Inspector／Composition Audio Mixer、再生 engine、waveform 基盤まで接続されている。したがって、作成時点の「UI / timeline / project presentation との結びつきが弱い」という説明は更新が必要である。残るのは missing／decode failure の一体的な表示、source 差し替え・relink の受入、形式別 waveform／clip 診断、runtime parity である。

このマイルストーンは、`MILESTONE_AUDIO_ENGINE_2026-03.md` が扱う再生基盤とは分けて、**Audio Layer を composition / timeline / inspector に自然に載せること** に絞る。

`MILESTONE_FEATURE_EXPANSION_2026-03-25.md` では Phase 2 の Audio Production に対応する詳細ワークストリームとして扱う。

## Update 2026-08-15

`ArtifactAudioLayer` の source／volume／mute／audio payload、`ArtifactAudioService` の layer bus、composition の audio evaluation、Playback Engine の master volume／mute、Timeline／Inspector／Audio Mixer の表示・操作、`ArtifactAudioWaveform` の waveform summary を現行コードで確認した。基本的な Audio Layer の保持・編集・再生・可視化経路は実装済みとする。

未完了または未確認なのは、missing／unloaded／decode failure の UI 統一、source 差し替え／relink の全導線、波形と clip／duration／sample rate／channels 診断の接続、mute／solo／active state の runtime parity、Undo／保存再読込を含む実ファイル受入である。
Feature Expansion 側で「音声を制作能力として増やす」と定義し、本書では layer presentation と workflow 接続を詰める。

---

## Scope

- `Artifact/src/Layer/ArtifactAudioLayer.cpp`
- `Artifact/include/Layer/ArtifactAudioLayer.ixx`
- `Artifact/src/Widgets/Timeline/ArtifactLayerPanelWidget.cpp`
- `Artifact/src/Widgets/ArtifactPropertyWidget.cpp`
- `Artifact/src/Widgets/ArtifactProjectManagerWidget.cpp`
- 必要に応じて `Artifact/src/Widgets/Render/ArtifactCompositionRenderController.cpp`
- 必要に応じて `Artifact/src/Widgets/Control/ArtifactPlaybackControlWidget.cpp`

## Non-Goals

- Audio mixer 本体の全面実装
- system audio device の下位実装刷新
- video/audio 同期エンジンの全面再設計
- waveform の DSP 実装をここで完結させること

## Background

今の `ArtifactAudioLayer` は、`sourcePath` と `volume` と `mute` を持つ軽量な layer になっている。
`getAudio()` も実装されており、少なくとも playback engine 側から PCM を供給できる状態に近い。

ただし、UI から見ると audio layer はまだ「触れるが、見え方が弱い」。
レイヤーヘッダでの可視化、プロパティ面での source / volume / mute の分かりやすさ、再生中の状態表示、missing / unloaded / muted の区別が薄い。

---

## Phase 1: Property / Presentation Sync

- 目的:
  - Audio Layer の基本状態を inspector と timeline で一貫表示する

- 作業項目:
  - `sourcePath` / `volume` / `muted` の表示整理
  - `isLoaded` / `hasAudio` / `missing source` の区別を UI に出す
  - layer header で audio state が一目で分かるようにする
  - project view 側で audio asset と layer の関係を追えるようにする

- 完了条件:
  - Audio Layer の source / mute / volume が明確に見える
  - 未ロード / ミッシング / ミュートの違いが追える

- 進捗メモ:
  - 2026-03-27: layer panel に audio state chip を追加し、Muted / Volume を見える化
  - 2026-03-27: 既存の audio icon 表示とあわせて、layer row 上で audio layer を識別しやすくした

## Phase 2: Timeline / Playback Integration

- 目的:
  - Audio Layer を timeline / playback の状態表示へ接続する

- 作業項目:
  - layer panel の audio toggle と実動作の同期
  - playback control との state sync
  - solo / mute / current layer の見え方を audio layer でも統一
  - 再生中の audio active 状態を UI へ反映

- 完了条件:
  - Audio Layer を再生対象として把握できる
  - mute / solo / active state の UX が他 layer と揃う

- 進捗メモ:
  - 2026-03-27: playback engine 側で audio を先読みバッファに積むようにして、再生時の underrun を減らす方向に入った
  - 2026-03-27: renderer の buffer 水位を見て供給を継続する形に寄せた
  - 2026-03-27: timeline 左ペインの layer row に再生中の audio output indicator を追加し、音が出る layer を green blink で示すようにした
  - 2026-03-27: indicator は icon 列と重ならないよう左端の color bar 内に収めた

## Phase 3: Visualization / Diagnostics

- 目的:
  - 音声 layer を見た目で把握しやすくする

- 作業項目:
  - wave / peak / clip の簡易表示
  - mixer strip で 0dBFS 超過時に赤い `CLIP` 警告を表示
  - missing source / decode failure / empty source の表示
  - duration / sample rate / channels の表示整理
  - 音声レイヤーの種類アイコンや色分け

- 完了条件:
  - Audio Layer の中身が最低限見える
  - 異常系の切り分けがしやすい

- 進捗メモ:
  - 2026-03-27: mixer strip に 0dBFS 超過時の赤い `CLIP` 警告を追加

## Phase 4: Import / Relink / Workflow

- 目的:
  - audio source の追加・差し替えを実運用しやすくする

- 作業項目:
  - import から Audio Layer を作る導線
  - source 差し替え / relink の整理
  - clipboard / drag&drop / project browser 連携
  - undo / redo と組み合わせた安全な編集

- 完了条件:
  - Audio Layer の source 更新が迷わない
  - 参照切れ時の再接続ができる

---

## Recommended Order

1. Phase 1: Property / Presentation Sync
2. Phase 2: Timeline / Playback Integration
3. Phase 3: Visualization / Diagnostics
4. Phase 4: Import / Relink / Workflow

---

## Validation Checklist

- [ ] Audio Layer の source / volume / mute が inspector で見える
- [ ] layer header で audio state が分かる
- [ ] mute / solo / playback state が timeline と一致する
- [ ] missing / unloaded / muted の違いが表示される
- [ ] source 差し替えが project workflow に自然に繋がる

---

## Recommended Execution Order

1. Property / Presentation Sync
2. Timeline / Playback Integration
3. Visualization / Diagnostics
4. Import / Relink / Workflow

## 2026-07-25 実装監査

判定: Phase 1〜4 の主要な layer／timeline／playback／visualization／workflow 経路は実装済み。runtime の音声同期・異常系・全 UI 表示は未検証。

## 2026-08-15 現行コード監査

- `ArtifactAudioLayer` は volume / pan / mute、source asset identity、AudioCache、sample rate / channel / duration、waveform data/summary、PCM shared payload、JSON 保存復元を実装している。
- Timeline/Layer Panel 側には audio state、mute/volume、waveform／output indicator、mask 等と混同しない audio 表示経路があり、Playback Service は audio diagnostics と RAM/preview 経路を持つ。
- Localize / Relink Shared と source version drift 後の PCM／waveform／resample 切替も Asset Instance Sharing の共通経路に接続されている。
- ただし音声の実機同期、scrub 時の audio clock、decode failure／missing／empty source の UI 表現、複数 audio layer の solo/mute 混在は runtime 未検証。
- よって Phase 1〜4 の静的実装は進んでいるが、全体ステータスは runtime parity 待ちのままとする。

- `ArtifactAudioLayer` は source、volume、mute、audio payload、waveform summary、JSON 保存/復元を持ち、Timeline は audio icon、state、volume/mute、再生中 indicator を表示する。
- `ArtifactAudioService`、`ArtifactAudioMixer`、`ArtifactPlaybackEngine`、composition の `hasAudio`/active layer 集計が音声レイヤーを playback 経路へ接続している。
- Timeline track painter、Composition Render Controller、Contents Viewer、Asset Browser に waveform/preview 経路があり、clip／peak／RMS の表示基盤も存在する。Audio layer の追加、source 置換、relink、WorkspaceAutomation、Undo 経路も確認できる。
- missing / decode failure / empty source の全状態を inspector・timeline・project view で一貫表示すること、solo/mute の実音声挙動、複数 layer の mix、sample rate/channel 変換、再生中 indicator の実機同期は未確認。
- よって Audio Layer の workflow 接続は大きく進行済みだが、受け入れ条件の runtime parity と異常系 UX は検証待ち。

ビルド・実行確認はリポジトリ方針により未実施。

## Update 2026-08-15

現行コードを追加確認した。`ArtifactAudioLayer` は source／asset identity、volume／pan／mute、AudioCache、PCM payload、waveform summary、sample rate／channel／duration、JSON 保存復元を持つ。`ArtifactAudioService`／`ArtifactAudioMixer`／`ArtifactPlaybackEngine`、Timeline／Layer Panel、Composition の audio 集計、Asset Browser／Contents Viewer の waveform／preview、source 置換・relink・Undo・WorkspaceAutomation まで接続されている。

未完了・未検証なのは、音声 clock と scrub の同期、solo／mute の実音声挙動、複数 audio layer の mix、sample rate／channel 変換、missing／decode failure／empty source の全 UI 状態、再生中 indicator の実機一致である。Phase 1〜4 の静的基盤は実装済み、runtime parity と異常系 UX は pending とする。

Composition Audio Mixer の現行 owner-draw メーターには、左右レベル・ピーク線に加えて、左右いずれかのピークが 0 dBFS 以上になったとき赤いクリップインジケーターを表示する経路を追加した。既存の volume／pan／mute／solo／routing 同期と master メーターを壊さない範囲の診断表示であり、実機でのピーク保持時間や runtime parity は未検証とする。

## Update 2026-08-23 — 機能拡充と API 整備（trim / playback rate / mute setter）

ドナー比較（`J:/dev/ArtifactStudio_DAW_AUDIO_GAP_COMPARISON_2026-08-16.md` および RECHECK）の「非破壊範囲編集」P1 スライスとして、`ArtifactAudioLayer` に次の変更を行った。ビルド・実機検証はリポジトリ方針により未実施。

### 不具合修正

- 作業ツリーの `getAudio()` リサンプルキャッシュ照会部が、宣言より前のローカル変数 `volume` / `effPan` / `effClipGainDb` を参照しておりコンパイルが通らない状態だった。有効パラメータ算出をキャッシュ照会前に移動して解消した。
- タイムリマップ有効時の `getAudio()` がサンプルを生成しても `false` を返し、composition の mixer / direct sum 両経路で音声が破棄される（remap 音声が無音になる）バグを修正。`producedFrames > 0` であれば remap 経路も `true` を返す。remap 中のキャッシュ保存は従来どおりバイパスする。
- アニメート済み `audio.volume` / `audio.pan` / `audio.clipGainDb` の評価タイミングをプレイヘッド位置から要求ブロックの comp フレームへ変更し、preview と export のフレーム毎一致性を改善した。

### 機能拡充

- 非破壊 trim in/out（秒）を追加。`setTrimInSeconds` / `trimInSeconds` / `setTrimOutSeconds` / `trimOutSeconds`。`getAudio()` の再生元ソース区間を `[trimIn, duration - trimOut]` に制限し、fade in/out はこのウィンドウ内で測定する（trim=0 では従来動作と同一）。`buildWaveformData()` も同じ可聴ウィンドウを映す。
- 定速 playback rate（0.1〜8.0 倍）を追加。`setPlaybackRate` / `playbackRate`。タイムリマップ無効時の非 remap 経路に適用され、remap 有効時は無視される。fade と波形もレートを反映する。
- 明示的ミュート setter `setMuted(bool)` を追加（`mute()` はトグル互換で維持）。`audio.muted` property path、JSON 復元、`ArtifactAudioService::setLayerBusMuted`、`ArtifactAudioMixer`、Layer Panel の compare+toggle 経路をすべて setter 経由に統一した。

### 永続化・UI・API 接続

- JSON: `audio.trimInSeconds` / `audio.trimOutSeconds` / `audio.playbackRate` を保存・復元（旧プロジェクトは欠落キーでデフォルト値）。リサンプリング結果キャッシュのキーにも trim/rate を追加。
- Property Editor: Audio グループに Trim In / Trim Out / Playback Rate を追加し、`setLayerPropertyValue` 経路を接続。
- Service: `ArtifactAudioService` に `setLayerTrim` / `layerTrim` / `setLayerPlaybackRate` / `layerPlaybackRate` を追加。
- WorkspaceAutomation: `setAudioLayerTrim` / `getAudioLayerTrim` / `setAudioLayerPlaybackRate` / `getAudioLayerPlaybackRate` コマンドをスキーマ・ディスパッチ・実装に登録し、`ArtifactTestAIToolBridge` に存在チェックを追加（未実行）。

### 既知課題（今回の静的監査で確認、未修正）

- mixer 有効時、レイヤー volume / pan が getAudio 内適用とバスフェーダー適用で二重にかかる（詳細は `Insight.md` 2026-08-24 項目）。legacy 直加算経路は単回のため、mixer の有無で音量・定位が変わる。ゲインステージング所有者の一元化は別スライスで対応する。

### 未検証

- trim/rate 設定時の実音声受入、project reopen 復元、エクスポート parity
- playback rate 変更時の scrub / 再生中シークの挙動
- remap + trim 同時使用時の境界（ウィンドウ外フレームの無音化）
