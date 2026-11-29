# MILESTONE: 既存キーのテンポグリッド・スナップ（#12）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §3-12
**優先度:** 効果 中 / コスト S

## 1. 目的

検出済みの BPM グリッドへ、既に打ってあるキーフレームを一括でスナップする。プロパティごとに tempo を手入力する必要をなくす。

## 2. 現状（静的事実）

- `ArtifactCore/include/Animation/KeyframePatternGenerator.ixx:448-451`: 「Phase 0 は検出と量子化のみ。プレイバック同期解析とマーカー／スナップ UI は後フェーズ」と明記。
- 同 `:468-487`: `BeatGrid::quantizeFrame()` を実装。
- `ArtifactCore/src/Animation/KeyframeEditingTools.cpp:435-464`: `quantizeToBeat()` を実装。
- いずれも `tests/ArtifactCore/KeyframePatternGeneratorTest.cpp` でしか使われない。
- `Artifact/src/Widgets/Timeline/KeyPatternDialog.cpp:355`: 素の `generate()` のみを呼ぶ。
- `MILESTONE_TIME_WARP_CURVE_2026-07-07.md:84` は Beat Sync を明示的に後回しにしている。

## 3. スコープ

### 対象

- 選択キー／選択レイヤーを BPM グリッドへ量子化する操作
- 検出済み BPM を既存の BeatGrid から取得
- 1 Undo での一括適用

### 非対象

- 新規のビート検出アルゴリズム
- マーカーの自動配置（`MILESTONE_AUTO_SUGGESTION_2026-06-02.md` の範囲）
- 再生同期解析（Phase 1 のまま）

## 4. 実装フェーズ

### Phase 1: 既存 API の橋渡し

1. `quantizeToBeat()` をアプリ側のキー編集コマンドから呼ぶ
2. 量子化対象（選択キー／レイヤー全体／WORK AREA）を列挙で渡す
3. 変更前後のキー列をスナップショットとして 1 Undo にまとめる

### Phase 2: UI

1. 既存 `KeyPatternDialog` に「スナップ」操作を追加
2. BPM は検出結果を表示し、手動上書きも許す
3. プレビューで差分キー数を表示

### Phase 3: 検証

1. 120 BPM / 4 分の 1 間隔でキーが整列する
2. BPM 未検出時に安全に拒否される
3. Undo / Redo が往復する

## 5. 受入条件

- [ ] 既存キーがグリッドへスナップする
- [ ] 選択範囲が正しく限定される
- [ ] 1 Undo で戻る
- [ ] BPM 未検出／0 でクラッシュしない
- [ ] フレーム中に新規コンテナを生成しない

## 6. リスク

- 既に意図的に微妙にずらしたキーを壊す（プレビューと取り消しを必須にする）
- フレームとサンプルの丸めで 1 フレームずれる

## 7. 見積

Phase 1: 3h / Phase 2: 4–6h / Phase 3: 2–3h → 合計 9–12h

## 8. 未検証・要確認

- 検出済み BPM がどのサービスに保持されるか
- 既存キーフレームコマンドのスナップショット形式
