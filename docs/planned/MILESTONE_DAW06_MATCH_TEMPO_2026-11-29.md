# MILESTONE: Match Tempo（音声クリップを BPM へ伸縮）（DAW06）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/DAW_LIKE_AUDIO_FEASIBILITY_2026-11-29.md` §2.2
**優先度:** 効果 高 / コスト M

## 1. 目的

ループ素材の BPM を検出し、プロジェクトの BPM へピッチを保ったまま伸縮する。DAW の「Match Tempo」相当を、既存の検出器・再生レート・伸縮カーネルだけで実現する。

## 2. 現状（静的事実）

- `ArtifactCore/include/Animation/KeyframePatternGenerator.ixx:489-503,601-604,708-719`: `BeatGridDetector::detectFromPcm()` / `BeatGrid::quantizeFrame()` / `generate()` の BPM 上書きを実装。
- `Artifact/src/Layer/ArtifactAudioLayer.cpp:745-747,1163-1164,1261-1263`: `audio.playbackRate` は source-step 倍率として使われる（ピッチも変わる）。
- `ArtifactCore/include/Time/TimeRemap.ixx:175-225`: ピッチ保持伸縮 processor は存在するが本番未使用（DAW04）。
- `Artifact/src` / `ArtifactCore/src` に targetBpm→伸縮比率→`AudioSegment` の変換は存在しない。

## 3. スコープ

### 対象

- 選択した音声レイヤーの PCM から BPM を検出
- `ratio = targetBpm / detectedBpm` を算出し、ピッチ保持で伸縮
- 結果を新規アセット／クリップ長の更新として反映し、1 Undo にまとめる

### 非対象

- キーフレームを拍へスナップする処理（`MILESTONE_NFP12_TEMPO_GRID_SNAP_2026-11-29.md`）
- 新しいビート検出アルゴリズム
- リアルタイム同期再生

## 4. 実装フェーズ

### Phase 1: 検出と比率

1. 既存 `detectFromPcm()` をサービス経由で呼ぶ
2. 検出失敗（低確信度）時に実行を拒否
3. 比率と検出結果を UI へ表示

### Phase 2: 伸縮

1. DAW04 の processor を呼んで新しい `AudioSegment` を作る
2. 元クリップを置換するか新規アセットにするかを選択可能に
3. 1 Undo で戻る

### Phase 3: 検証

1. 120 BPM のループを 140 BPM へ合わせると長さが 120/140 倍になる
2. ピッチが変わらない
3. 検出失敗でクラッシュしない

## 5. 受入条件

- [ ] BPM 検出値が表示される
- [ ] 目標 BPM へ伸縮される
- [ ] ピッチが保たれる
- [ ] 保存／再読込で結果が残る
- [ ] 新規シグナル／スロットなし

## 6. リスク

- ビート検出が BPM を 2 倍／半分で誤る（オクターブ誤り）
- 伸縮後のクリップが元のタイムライン長と食い違う

## 7. 見積

Phase 1: 6–8h / Phase 2: 10–14h / Phase 3: 6h → 合計 22–28h

## 8. 未検証・要確認

- `detectFromPcm()` の確信度が取得できるか
- 既存 `MILESTONE_TIME_WARP_CURVE_2026-07-07.md:84` の「Beat Sync は別 milestone」と本件の責務境界
