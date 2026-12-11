# MILESTONE: ASR字幕生成（音声→cue＋単語タイミングsidecar） (2026-12-11)

**最終更新:** 2026-12-11
**ステータス:** Not Started（設計のみ。Lab・エンジン選定・実装は未着手）
**関連:** `docs/planned/MILESTONE_CAPTION_KARAOKE_LAYER_2026-11-28.md`（§3.1 sidecar契約、P3で生成側をscope外と明記）、`docs/planned/MILESTONE_CAPTION_SUBTITLE_2026-06-16.md` Phase 8（別milestone推奨）、`docs/technical/HOT_PATH_RULES.md`

## 1. 目的

音声/動画ファイルから字幕cue列と単語単位タイミングを自動生成し、既存の字幕基盤（SRT取込→Textキーフレーム→SRT書き出し、およびKaraoke sidecar契約）へ供給するone-step導線を作る。

## 2. 現状（2026-12-09 実コード照合で確定）

**再利用できる基盤:**
- cue中核: `SubtitleCue`（`ArtifactCore/include/NLE/Core.ixx:147-155`、range/text/language/speaker/forced/closedCaption。単語タイミングfieldなし）、`Sequence::subtitles` と編集API（`Core.ixx:225,454-457`）
- codec: `OtioAdapter` のSRT/WebVTT取込・書き出し（`ArtifactCore/include/NLE/OTIO.ixx:33-58`、実装 `src/NLE/OTIO.cpp:701-934`）。cue単位のみで単語時刻はparseしない
- UI: `ArtifactCompositionEditor.cpp` の「Import SRT/WebVTT as Text Keyframes」（`:4801-4869`、Constant補間keyframe化）と書き出し（`:4871-4926`）が実装済み
- 音声デコード（再生不要）: `FFmpegAudioDecoder`（`ArtifactCore/include/Codec/FFMpegAudioDecoder.ixx:23-32`、動画容器の音声も可）→ `AudioSegment`（planar float、`:27-36`）。16kHzモノラル化は `MediaAudioDecoder` の `ResamplingConfig`（`include/Media/MediaAudioDecoder.ixx:91-134`）で可能
- sidecarの前例: `LipSyncTrack`（`ArtifactCore/include/Audio/LipSyncTrack.ixx:18-47`、frame+confidence のJSON持続化。ただし音素のみで語彙なし）
- 供給先契約: Karaoke計画§3.1 `ArtifactCaptionWordTiming {cueIndex, wordIndex, start, end (FramePosition), confidence}`、cue本体とは分離保持（`:110-124`）。P3は「生成側（ASR等）は本mileのscope外」と明記（`:152`）

**存在しないもの（本mileで新規に必要）:**
1. ASRエンジン本体。製品コードに `whisper/sherpa/vosk` 等の参照は0件（`libs/llama.cpp/tools/mtmd/` のwhisperエンコーダ前処理はマルチモーダル入力用で文字起こし経路ではない）
2. モデル取得機構。既存ONNX系（`OnnxImageSegmenter`、`OnnxDmlLocalAgent`）はローカルパス必須でダウンロード/cache機構なし
3. 16kHzモノラルへの正規化＋長尺ストリーミングの実行契約（チャンク分割、キャンセル、進捗）
4. マイクcapture。`IAudioDevice` は `write()` のみで `read()` なし、WASAPIは `eRender` 専用。ライブ入力は本mileの対象外（後段）

## 3. Lab評価計画（experiments/AsrCaptionLab）

製品エンジン選定の前に、Python Labで精度と供給契約を検証する（house style: fixture固定＋provenance記録＋gate事前登録）。

- **fixture**: 台本が既知の音声素材。言語は ja / en / zh の3系統。出典・ライセンス・hashをmanifestに記録した素材のみ使用する（合成音声で台本を固定できるものを優先し、実在人物の声は使わない）。各言語最低1本、発話区間と単語境界の正解（ground truth）を台本から作る
- **候補lane**: (a) faster-whisper（Python検証用、製品採用対象外） (b) sherpa-onnx Python （製品候補） (c) whisper.cpp バインディングがあれば （製品候補）
- **指標**: cue文のCER（日本語）/WER（en/zh）、単語開始・終了時刻のMAE（msおよびコンポfps換算フレーム）、cue境界の誤差、RTF（処理時間/音声長）、モデルサイズと初回ダウンロード量
- **gate**: rd0の実測分布を見てから閾値を固定する（他の画像Labと同型の運用）。gate未設定の間は製品採用の根拠にしない。評価はCJK単語境界の定義（正解の分節規則）をfixture側で先に固定してから行う（Karaoke計画R3への回答を兼ねる）

## 4. フェーズ計画

| Phase | 内容 | 対象 |
|---|---|---|
| P0 | Lab評価とエンジン選定（§3）。選定根拠（精度・word timestamp品質・ライセンス・配布形態・ビルド影響）を本mileへ追記 | `experiments/AsrCaptionLab/` |
| P1 | 生成サービス: ファイル→16kHzモノラル正規化→ASR→`SubtitleCue`列＋`ArtifactCaptionWordTiming` sidecar。長尺はチャンク実行＋キャンセル＋部分結果の破棄規則を明示。モデル取得はhash検証付きダウンロード＋cache（MatteLabの `MODELS.md` 規律を流用）。**原則としてArtifact側で完結させ、Core変更は行わない**（エンジン置き場所上Core変更が要る場合は作業を止めて承認を取る） | `Artifact/src/`（新規サービスは既存ファイルへの追記を優先し、新規module追加は設計レビュー対象） |
| P2 | 導線: 音声/動画レイヤー選択→「ASRで字幕生成」。生成結果は既存SRT取込経路（Textキーフレーム化）へ流し、SRT sidecar書き出しは既存経路を再利用。新規シグナル/スロット追加なし、Undoは既存コマンド（`SetLayerPropertyKeyframesCommand` / `MacroUndoCommand`）へ相乗り | `ArtifactCompositionEditor` の既存メニュー群の隣 |
| P3 | （Karaoke計画P3の消費側が入った後）生成時にsidecarをプロジェクトへ保存し、Karaoke表示へ直結する | Karaoke計画との接続 |

**範囲外:** マイクcapture・リアルタイム字幕・話者分離（diarization）・翻訳。いずれも本mileでは扱わない。

## 5. 受入条件（ビルド許可後に確認）

- 3言語fixtureで cue文CER/WER と単語時刻MAE がLabで固定したgateを満たす
- ja/en/zh のオフライン音声認識がファイル入力のみで完結する（ネットワーク必須経路なし。モデル取得は初回のみ）
- 生成されたcue列＋sidecarが既存SRT書き出しで往復し、cueIndex/wordIndex の対応が崩れない
- 長尺ファイルでチャンク実行がキャンセル可能で、中断時に部分結果がプロジェクトへ混入しない
- 推論はコールドパス（書き出し/生成操作時）のみ。プレビュー/再生のホットパスへASRを持ち込まない

## 6. リスクと未決事項

| # | 項目 | 対処 |
|---|---|---|
| R1 | エンジン・モデルライセンスが未確認（モデルごとに配布条件が異なる） | P0で候補ごとに確認し、結果を本mileへ記録してからP1へ進む。未確認のモデルを同梱しない |
| R2 | 日本語の単語分節が正解定義依存 | §3のfixture分節規則を先に固定し、wordIndexの意味を生成側と消費側で共有する |
| R3 | sherpa-onnx導入は `onnxruntime` 既存依存に乗る一方、whisper.cppは新規third_party（CMake再スキャン要因） | P0の選定でビルド影響を比較材料にする。新規third_party追加は設計レビュー対象 |
| R4 | Karaoke P3（消費側）が未実装 | sidecarはプロジェクトJSONへ保存可能な形で先行生成し、消費側は後から接続する（生成物として単体で検証可能にする） |
| R5 | 大規模モデルのダウンロード量・cache肥大 | モデルサイズを指標に含め、cache上限と削除導線をP1で決める |

## 7. 検証状況

- 2026-12-11: 設計のみ。2026-12-09の静的調査結果（SubtitleCue/OtioAdapter、FFmpegAudioDecoder、LipSyncTrack、Karaoke §3.1契約、ONNX前例、マイクcapture不在）に基づき起票
- **未実施:** Lab評価、エンジン選定、ビルド・テスト・CMake・実機（いずれも別途許可が必要）
