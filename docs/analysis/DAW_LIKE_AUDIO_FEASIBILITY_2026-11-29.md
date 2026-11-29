# DAW 的プロ音声機能の実現可能性と設計方針

**最終更新:** 2026-11-29

対象: `Artifact/` / `ArtifactCore/` / `ArtifactPr/` の音声・ミキサー・プラグイン・波形・解析コード。
成果物: 本稿（実現可能性と選定根拠）＋ `docs/planned/MILESTONE_DAW01〜DAW17_2026-11-29.md`（1 機能 1 ファイルの設計案）。
方法: 静的読解のみ。**子リポジトリのコード変更・ビルド・テスト・GUI 操作は未実施**（AGENTS.md に従う）。

> 実装案の索引: `docs/planned/MILESTONE_DAW_AUDIO_INDEX_2026-11-29.md`（DAW01〜DAW30、1 機能 1 ファイル）。本稿は実現可能性・選定根拠の正本。
>
> 2026-11-29 追加: §5 の候補プール 13 件も `MILESTONE_DAW18` 〜 `MILESTONE_DAW30` として個別実装案ファイル化した。§5 の表は当時の見送り理由の記録であり、現在は全 30 件が個別案を持つ。

## 1. 結論

「DAW っぽいプロ音声機能」は、**新規 DSP をゼロから書くよりも、既にコンパイルされている処理を UI／保存／呼び出しへ接続する方が圧倒的に安い**。5 領域の調査で 30 候補が見つかったが、その大半は次の 3 類だった。

1. **実装済みだが本番から呼ばれない DSP**: `AudioSyncTools::normalize/pitchShift/timeStretch/fadeIn/fadeOut`、`AudioAnalyzer::computeSpectrogram/computeBands/computeCorrelation`、`AudioTimeStretchProcessor`。
2. **値を計算しているが UI に出ない計測**: `AudioSpectrum` の LUFS/LRA、`AudioBus` の per-channel RMS/peak、`computeBands()` の 7 バンド。
3. **UI はあるがデータ源が偽物／誤型**: ストリップのメーターはフェーダー値から合成、GR メーターは別型のコンプばかりを見る、VCA を宛先に選ぶと無音になる。

したがって最初に着手すべきは「派手な新機能」ではなく **§4 の S コスト 6 件**（DAW01 / DAW10 / DAW11 / DAW12 / DAW15 / DAW16）である。これだけでミキサーの信頼性が大きく上がる。

## 2. 領域別の現状

### 2.1 Mixer / ルーティング / オートメーション

- `ArtifactCore/src/Audio/AudioMixer.cpp:883-886`: VCA バスは `zero()` して `continue` するため、`:931-936` のルーティング先処理に到達しない。一方 `Artifact/src/Widgets/AudioMixerWidget.cpp:738-748,786-812` は VCA を宛先候補として列挙する。**選ぶと無音になる**。
- `Artifact/include/Audio/ArtifactAudioLimiter.ixx:20-23`: `threshold_=0.9`, `lookAheadMs_=3`, `attackMs_=1`, `releaseMs_=100` が private で setter なし。`ArtifactAbstractComposition.cpp:5600,5661` は常にこの固定値でリミッタ／ソフトクリップを通す。
- `Artifact/src/Audio/ArtifactAudioMixer.cpp:88-101`: `applyLayerVolume()` はベース値を書くだけ。`Artifact/src/Layer/ArtifactAudioLayer.cpp:1114-1115` はキーがあれば補間値が優先するため、再生中のフェーダー操作が黙って無視される。
- その他: FX パラメータ編集の Undo 欠落、4 スロット固定、GR メーターの型不一致（§5 候補プール）。

### 2.2 時間伸縮 / ピッチ

- `Artifact/src/Audio/ArtifactAudioWaveform.cpp:692-695`: `pitchShift()` は `rate=pow(2,semitones/12)` で `timeStretch()` を呼ぶだけ。`timeStretch()`（`:646-690`）は線形インデックス再サンプリングで、**「時間を変えずにピッチ」という宣言と矛盾**する。
- `ArtifactCore/include/Time/TimeRemap.ixx:175-225`: `AudioTimeStretchProcessor` に `setPreservePitch()` / `processTimeStretch()` / `processTimeStretchFFT()` がある。実装（`TimeRemap.cpp:429-487`）は Hann 窓 OLA のグレインで、**FFT でも位相累積でもない**のに `FFT` と名付いている。本番の利用はゼロ（`SuperSlowMotionEffect` も `.audio()` を呼ばない）。
- `Artifact/src/Playback/ArtifactPlaybackEngine.cpp:86-128,949-956`: 速度変更は素の再サンプリングで、ピッチが追従する（0.75x で声が高くなる）。
- `ArtifactCore/src/Media/MediaPlaybackController.cpp:1185-1188`: `setPlaybackSpeed()` は保存されるだけで、音声デコード経路（`:1440-1487`）に反映されない。

### 2.3 録音 / 波形編集 / テイク

- `Artifact/include/Widgets/AudioPreviewWidget.ixx:96-118` に de-click の commit/undo ハンドラ、`Artifact/src/Widgets/AudioPreviewWidget.cpp:826-905,1033-1044` にボタンと選択編集があるが、`setDeClickCommitHandler()` の呼び出しとウィジェット生成が本番に無い。Undo コマンドとデータモデルは既存（`UndoManager.cpp:3742-3745`, `ArtifactAudioLayer.cpp:1336-1357`）。
- `ArtifactCore/include/Audio/SimpleWav.ixx:26-27` の 32bit float WAV writer は tests のみが利用。選択範囲を書き出す UI が無い。
- マイク録音そのものの実装は今回の走査では確認できなかった（未検証）。

### 2.4 Loudness / メーター / 解析

- `Artifact/src/Audio/ArtifactAudioMixer.cpp:520-543`: ストリップのメーターは `volumeToMeterDb(strip->volume())` で、**「実 RMS ではない」とコメントされている**。マスターのみ実 RMS。
- `Artifact/src/Audio/ArtifactAudioWaveform.cpp:467-515`: `computeBands()` が 7 バンド（Sub Bass〜Brilliance）を計算するが呼び出しゼロ。`SpectrumAnalyzerWidget.cpp:27-43` は名前なし 32 本のバーを描くだけ。
- 同 `:384-465`: 位相／コヒーレンス／スペクトログラムを実装するが UI・テストを含む呼び出しゼロ。
- `ArtifactCore/src/Audio/AudioSpectrum.cpp:45-88,118-263`: LUFS / LRA / True Peak を計算するが、JSON 等へのシリアライザが無い。

### 2.5 音声エフェクト / プラグイン

- `Artifact/src/Widgets/ArtifactCompositionAudioMixerPresentation.cpp:658-716`: プライマリのコンポジション・ミキサーは `ArtifactAudioEffectManager` の組み込み効果しか追加できない。VST3/VST2/CLAP 挿入とネイティブ UI は `AudioMixerWidget.cpp:479-574` に実装済みだが、こちらは埋め込みサブパネルに留まる。
- `Artifact/src/Audio/Effects/AudioEffectsInit.cpp:37-39,68-69`: `"vst2"` / `"vst3"` は空パスの `createVSTEffect()` を返すスタブで、両ミキサーの追加メニューに**何も処理しない効果として露出**している。
- `Artifact/include/Audio/Effects/ArtifactAudioEffectBase.ixx:54-70`: `Enum` / `Int` と `enumValues` を定義するが、`AudioMixerWidget.cpp:398-418` は Bool 以外を全部 `QDoubleSpinBox` で表示する。`enumValues` の利用箇所ゼロ。
- 音声 FX のプリセットは視覚エフェクト用 `ArtifactEffectPreset` のみで、Audio カテゴリが無い（JSON 化自体は `ArtifactAudioEffectBase.ixx:97-117` に存在）。

## 3. 既存計画との重複で除外したもの

| 候補 | 既存文档 |
|---|---|
| Beat Sync（曲へ自動変速）の一般論 | `MILESTONE_TIME_WARP_CURVE_2026-07-07.md:66,84`（別 milestone に延期と明記）→ 本稿の DAW06 は**音声サンプルを伸縮する**点で別 |
| キーへ BPM スナップ | `MILESTONE_NFP12_TEMPO_GRID_SNAP_2026-11-29.md` |
| 音声→キーフレーム焼き込み | `MILESTONE_NFP11_AUDIO_TO_KEYFRAMES_2026-11-29.md` |
| チャンネルストリップ FX のコアバス接続 | `MILESTONE_NFP09_AUDIO_MIXER_FX_CHAIN_2026-11-29.md` |
| マルチチャンネル出力／ダウンミックス | `MILESTONE_MULTICHANNEL_AUDIO_OUTPUT_2026-07-02.md` |
| VST3 ホスト本体／エディタウィンドウ | `MILESTONE_VST3_HOST_2026-07-03.md`, `MILESTONE_AUDIO_PLUGIN_EDITOR_WINDOWS_2026-09-24.md` |
| 放送向け LUFS 測定／正常化 | `MILESTONE_BROADCAST_MEDIA_FOUNDATION_2026-08-06.md` |
| AEP/MOGRT、headless executor | `MILESTONE_DCC_INTEROP_2026-06-28.md`, `MILESTONE_OUT_OF_PROCESS_RENDER_CRASH_RECOVERY_2026-11-20.md` |
| 映像カラースコープ（Vector/Parade 等） | `MILESTONE_PRO_MONITORING_SCOPES_2026-08-08.md`（音声の位相スコープとは別） |

## 4. 採択した 17 件

| ID | 機能 | 領域 | コスト | ファイル |
|---|---|---|---|---|
| DAW01 | VCA 宛先の明示拒否 | Mixer | S | `MILESTONE_DAW01_VCA_ROUTE_REJECTION_2026-11-29.md` |
| DAW02 | 最終リミッタの公開・保存 | Mixer | M | `MILESTONE_DAW02_OUTPUT_LIMITER_CONTROLS_2026-11-29.md` |
| DAW03 | フェーダーのオートメーション・テイクオーバー | Mixer | M | `MILESTONE_DAW03_FADER_AUTOMATION_TAKEOVER_2026-11-29.md` |
| DAW04 | ピッチ保持タイムストレッチの本番接続 | Time | M | `MILESTONE_DAW04_PITCH_PRESERVING_STRETCH_2026-11-29.md` |
| DAW05 | 真の半音ピッチシフト | Time | M | `MILESTONE_DAW05_SEMITONE_PITCH_SHIFT_2026-11-29.md` |
| DAW06 | Match Tempo（BPM へ伸縮） | Time | M | `MILESTONE_DAW06_MATCH_TEMPO_2026-11-29.md` |
| DAW07 | 再生速度のピッチ保持オプション | Time | M | `MILESTONE_DAW07_PRESERVE_PITCH_PLAYBACK_2026-11-29.md` |
| DAW08 | De-click 編集の永続化ドック | Rec | M | `MILESTONE_DAW08_DECLICK_COMMIT_DOCK_2026-11-29.md` |
| DAW09 | クリップ処理ラック（正規化／ピッチ／伸縮／フェード） | Rec | M | `MILESTONE_DAW09_CLIP_DSP_RACK_2026-11-29.md` |
| DAW10 | 選択範囲の WAV 書き出し | Rec | S | `MILESTONE_DAW10_SELECTION_WAV_BOUNCE_2026-11-29.md` |
| DAW11 | ストリップの実 RMS/ピーク・メーター | Meter | S | `MILESTONE_DAW11_REAL_STRIP_METERS_2026-11-29.md` |
| DAW12 | 7 バンド・スペクトラム表示 | Meter | S | `MILESTONE_DAW12_SEVEN_BAND_SPECTRUM_2026-11-29.md` |
| DAW13 | 位相相関／Lissajous スコープ | Meter | M | `MILESTONE_DAW13_PHASE_SCOPE_2026-11-29.md` |
| DAW14 | コンポジション・ミキサーへのプラグイン挿入 | FX | M | `MILESTONE_DAW14_PLUGIN_IN_COMPOSITION_MIXER_2026-11-29.md` |
| DAW15 | VST スタブのメニュー露出停止 | FX | S | `MILESTONE_DAW15_VST_STUB_GATING_2026-11-29.md` |
| DAW16 | Enum/Int 音声 FX パラメータ UI | FX | S | `MILESTONE_DAW16_AUDIO_FX_ENUM_UI_2026-11-29.md` |
| DAW17 | 音声 FX ユーザープリセット | FX | M | `MILESTONE_DAW17_AUDIO_FX_PRESETS_2026-11-29.md` |

推奨順: DAW01 → DAW10 → DAW11 → DAW12 → DAW15 → DAW16 → DAW02 → DAW03 → DAW08 → DAW14 → DAW17 → DAW04 → DAW05 → DAW06 → DAW07 → DAW09 → DAW13。

## 5. 候補プール（今回はファイル化しない 13 件）

| 候補 | 根拠 | 見送り理由 |
|---|---|---|
| FX パラメータ編集の Undo | `AudioMixerWidget.cpp:401-433`, `ArtifactCompositionAudioMixerPresentation.cpp:747-761` | DAW17 の保存契約とまとめて扱う方が効率が良い |
| 4 スロット固定の解除 | `AudioMixerWidget.cpp:624` | S だが DAW14 の FX ラック改修と同じ箇所 |
| GR メーターの型不一致 | `AudioBus.cpp:544-555` vs `CompressorEffect.ixx:15` | S だがエフェクト共通の GR 契約設計が必要 |
| FFmpeg 再生速度の音声反映 | `MediaPlaybackController.cpp:1185-1188` | DAW07 と概念が近く、まず再生側を確定する |
| 伸縮／ピッチのミキサー FX 登録 | `AudioEffectsInit.cpp:41-70` | DAW04/05 の DSP が固まってから |
| スペクトログラム表示 | `AudioWaveform.cpp:405-435` | DAW12 のバンド表示で十分な情報が出る |
| ArtifactPr クリップのフェード | `SequenceAudioRenderer.cpp:193-205` | 別プロダクト（ArtifactPr）のモデル変更 |
| 5.1/7.1  per-channel メーター | `AudioBus.ixx:117-120` | マルチチャンネル出力側の契約確認が先 |
| 計測値の JSON/AI 書き出し | `AudioSpectrum.cpp:45-88` | 保存スキーマの設計が必要 |
| LUFS トレンドグラフ | `AudioSpectrum.ixx:94-100` | 内部履歴の公开 API 設計が必要 |
| VST スキャンパスの設定公開 | `VSTHost.ixx:74-91` | `MILESTONE_VST3_HOST` のブラウザ計画と重複気味 |
| 音声 FX パラメータのキーフレーム | `AudioEffect.ixx:18-25` | L コスト。オートメーションの基盤（DAW03）が先 |
| VST2 パラメータメタデータ | `VSTHost.cpp:526-541` | S だが DAW15 のスタブ整理と同じ領域 |

## 6. 共通の設計制約

- 新規シグナル／スロットは追加しない。既存のコマンド／サービス／イベント経路を再利用する。
- QtCSS / `QColorDialog` / 新規 `QImage` / `QPainter` は追加しない。メーターは既存の `AudioLevelMeterWidget` と renderer DTO を流用する。
- 音声処理のバッファ変換は暗黙に行わず、サンプルレート／チャンネル数を明示的に渡す。
- 再生中のパラメータ変更はホットパス扱いとし、文字列生成・コンテナ拡張を避ける。
- `MILESTONE_BROADCAST_MEDIA_FOUNDATION_2026-08-06.md` の BS.1770 契約と重複する計測値は、そちらを正本として参照する。

## 7. 未検証・注意

- マイク入力／録音の実装有無は本次の走査では確認できなかった。DAW08 は「既存波形の編集」に限定する。
- ピッチ保持グレインの知覚品質、位相スコープの表示契約は未検証。実装前に評価条件を固定する。
- 子リポジトリ（Artifact / ArtifactCore / ArtifactPr）のコードは一切変更していない。実装にはユーザーの明示許可が必要。
