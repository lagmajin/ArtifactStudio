# MILESTONE: 再生速度のピッチ保持オプション（DAW07）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/DAW_LIKE_AUDIO_FEASIBILITY_2026-11-29.md` §2.2
**優先度:** 効果 高 / コスト M

## 1. 目的

0.75x などの再生で音程が一緒に変わる問題を、ピッチ保持オプションで解消する。既存の速度 UI を音楽Previewとして使えるようにする。

## 2. 現状（静的事実）

- `Artifact/src/Playback/ArtifactPlaybackEngine.cpp:86-128`: `timeScaleAudioSegment()` は `sourcePosition = normalized*(inputFrames-1)` の線形補間。
- 同 `:949-956`: `|appliedPlaybackSpeed-1| > 1e-4` のとき常にこの経路を通る。
- 同 `:1219-1224`: 速度 setter は存在するが「ピッチ保持」の概念が無い。
- `Artifact/src/Layer/ArtifactAudioLayer.cpp:1163-1164,1261-1263`: レイヤーの `playbackRate` も `sourceStep = sourceSampleRate * playbackRate / targetSampleRate` でピッチが追従する。
- `MILESTONE_AUDIO_PLAYBACK_STABILIZATION_2026-03-28.md` はサンプルレート変換とバッファ安定の話で、ピッチ挙動は扱わない。

## 3. スコープ

### 対象

- 再生速度とレイヤー `playbackRate` に `preservePitch` フラグを追加
- 有効時は DAW04 の processor を経由
- 既定は false（既存の挙動を維持）

### 非対象

- ピッチ保持アルゴリズム自体（DAW04 の範囲）
- FFmpeg 側の速度適用（`MediaPlaybackController.cpp:1185-1188` は候補プール）

## 4. 実装フェーズ

### Phase 1: フラグと分岐

1. 接続先（再生設定／レイヤープロパティ）へ `preservePitch` を追加
2. 有効時のみ processor を呼ぶ経路を実装
3. 無効時は従来の線形補間を維持

### Phase 2: 状態と Undo

1. 設定の保存／再読込
2. レイヤープロパティ変更を既存コマンド経由へ
3. ストリップ／再生コントロールに状態表示を追加（新規シグナル禁止）

### Phase 3: 検証

1. 0.5x + preservePitch でピッチが保たれる
2. 0.5x + 既定で従来どおりピッチが上がる
3. 速度 1.0 で元と一致

## 5. 受入条件

- [ ] オプションが切り替えられる
- [ ] 有効時にピッチが保たれる
- [ ] 無効時に既存挙動
- [ ] ホットパスで毎フレーム再確保しない

## 6. リスク

- processor のレイテンシが再生開始を遅らせる
- シーク時の途中バッファに古いピッチ状態が残る

## 7. 見積

Phase 1: 8–12h / Phase 2: 5–7h / Phase 3: 5h → 合計 18–24h

## 8. 未検証・要確認

- `REPORT_PLAYBACK_CLOCK_CONTRACT_TEST_2026-11-03.md:53` の「速度二重適用」問題と独立か
- 再生中にフラグを切り替えたときの挙動
