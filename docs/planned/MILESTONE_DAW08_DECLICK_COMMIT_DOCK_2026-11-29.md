# MILESTONE: De-click 編集の永続化ドック（DAW08）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/DAW_LIKE_AUDIO_FEASIBILITY_2026-11-29.md` §2.3
**優先度:** 効果 中 / コスト M

## 1. 目的

波形プレビューで行える de-click を「メモリ上のお試し」ではなく、保存・Undo 可能なプロジェクト編集に変える。

## 2. 現状（静的事実）

- `Artifact/include/Widgets/AudioPreviewWidget.ixx:96-118`: `setDeClickCommitHandler()` / `setDeClickUndoHandler()` を公開。
- `Artifact/src/Widgets/AudioPreviewWidget.cpp:826-834,878-905,1033-1044`: de-click ボタン、undo ボタン、選択範囲編集とハンドラ呼び出しを実装。
- `Artifact/` 全体で `setDeClickCommitHandler()` の呼び出しと `new ArtifactAudioPreviewWidget` が存在しない。
- データ側は既存: `Artifact/src/Layer/ArtifactAudioLayer.cpp:1336-1357` で範囲を `getAudio()` に適用、`Artifact/src/Undo/UndoManager.cpp:3742-3745` に `SetAudioDeClickRangesCommand`。

## 3. スコープ

### 対象

- ウィジェットをドックとして登録し、選択中の音声レイヤーを渡す
- commit / undo ハンドラを既存の Undo コマンドへ接続
- 編集範囲の保存／再読込

### 非対象

- 新しい de-click アルゴリズム
- マイク録音機能（本次の走査では実装を確認できず、未検証）

## 4. 実装フェーズ

### Phase 1: 登録

1. 既存ドック登録経路へウィジェットを追加（新規シグナル禁止）
2. 選択中の音声レイヤーを既存の選択サービスから取得
3. レイヤーが無い／音声でないときは安全に無効化

### Phase 2: ハンドラ接続

1. `setDeClickCommitHandler()` から `SetAudioDeClickRangesCommand` を発行
2. `setDeClickUndoHandler()` から Undo スタックを呼ぶ
3. 1 操作 = 1 Undo にまとめる

### Phase 3: 検証

1. 選択範囲を de-click して保存→再読込で範囲が残る
2. Undo / Redo が往復する
3. 別レイヤー選択時に古い範囲が残らない

## 5. 受入条件

- [ ] ドックから波形編集と de-click が使える
- [ ] 結果が保存される
- [ ] Undo / Redo が動く
- [ ] 新規シグナル／スロット、QtCSS なし

## 6. リスク

- ウィジェットの所有権とレイヤー寿命がずれ、古いポインタを保持する
- 誤った選択範囲で大量のサンプルを書き換える

## 7. 見積

Phase 1: 4h / Phase 2: 6–8h / Phase 3: 4h → 合計 14–16h

## 8. 未検証・要確認

- `AudioPreviewWidget` のコンストラクタが要求する依存
- de-click 範囲の JSON 保存フィールド名
