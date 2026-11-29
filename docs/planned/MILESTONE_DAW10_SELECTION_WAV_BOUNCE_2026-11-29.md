# MILESTONE: 選択範囲の WAV 書き出し（DAW10）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/DAW_LIKE_AUDIO_FEASIBILITY_2026-11-29.md` §2.3
**優先度:** 効果 中 / コスト S

## 1. 目的

フルレンダーを走らせずに、選択した音声クリップor波形範囲を WAV として書き出す。ステム／確認用ファイルを素早く作れるようにする。

## 2. 現状（静的事実）

- `ArtifactCore/include/Audio/SimpleWav.ixx:26-27`: 32bit float WAV の `saveToFile()` を公開。
- `ArtifactCore/src/Audio/SimpleWav.cpp:225-271`: 実装済み。
- 呼び出しは `tests/ArtifactCore/AudioSimpleWavStandaloneTest.cpp:358-374` のみ。
- 本番の `AudioWriter` は `ArtifactPr/src/SequenceAudioRenderer.cpp:154-156,208` で全シーケンス書き出しに使うだけで、選択範囲の UI は無い。
- `MILESTONE_UNIFIED_AUDIO_VIDEO_RENDER_OUTPUT_2026-03-28.md` はコンポ全体のレンダ／mux で、NLE 的音声編集は明示的に対象外。

## 3. スコープ

### 対象

- 選択クリップ／選択サンプル範囲を `AudioSegment` として切り出す
- `SimpleWav` でファイルへ保存（ビット深度は 32bit float 固定）
- 保存先パスの選択（既存ファイルダイアログを流用）

### 非対象

- 16bit / 24bit PCM のオプション（既存 writer の拡張は別）
- 複数クリップの一括書き出し（ステムは将来）

## 4. 実装フェーズ

### Phase 1: 切り出し

1. 波形ウィジェットの選択範囲をサンプル index へ変換
2. 音声レイヤーから該当 `AudioSegment` を取得
3. 範囲外・空選択を拒否

### Phase 2: 保存

1. `SimpleWav::saveToFile()` を呼ぶ薄いサービス API を追加
2. 既存の保存ダイアログからパスを受け取る
3. 失敗時に理由を返す（新規シグナル禁止）

### Phase 3: 検証

1. 書き出した WAV が選択範囲と同じサンプル数
2. 値が元と一致（float 往復）
3. 空選択で無効なファイルが作られない

## 5. 受入条件

- [ ] 選択範囲が WAV になる
- [ ] サンプル数と値が一致
- [ ] 失敗時にゴーストファイルが残らない
- [ ] ホットパスで実行しない

## 6. リスク

- 選択範囲の単位（フレーム vs サンプル）を誤ると切り出しがずれる
- 32bit float WAV を扱えないプレイヤーがある（UI で明記）

## 7. 見積

Phase 1: 3h / Phase 2: 3h / Phase 3: 2h → 合計 8h

## 8. 未検証・要確認

- 現在の選択範囲をどのウィジェットが保持しているか
- `SimpleWav` のヘッダが製品ビルドに含まれるか
