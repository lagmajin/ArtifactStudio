# MILESTONE: 外部レンダラ後のエンコード設定忠実性（VPO12）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/VP_OFFLINE_RENDER_NEW_IDEAS_2026-11-29.md` §2.3
**優先度:** 効果 高 / コスト S

## 1. 目的

外部レンダラ経路で書き出したシーケンスを動画にまとめるとき、ジョブで選んだ codec／profile／bitrate を尊重する。現在は h264 固定になる。

## 2. 現状（静的事実）

- `Artifact/src/Render/ArtifactRenderQueueService.cpp:4014-4068`: `encodeSequenceToVideo()` が mp4/mov/mkv と default で `encodeJob.codec = "h264"`、`-c:v libx264` をハードコード。
- 同 `:4042,4045,4065`: `-b:v` / `-crf` / `-profile` / `-preset` / GOP が job から渡されない。
- 同 `:4220-4223`: 外部レンダジョブ完了後に使われる唯一のエンコーダ。
- `Artifact/src/Render/ArtifactRenderQueueEncoder.cpp:740-785,834-913`: 通常経路は codec / profile / bitrate / timecode を完全に扱う。
- `MILESTONE_EXTERNAL_RENDERER_DESIGN_2026-04-22.md` は snapshot / CLI / diagnostics で、エンコード忠実性は扱わない。

## 3. スコープ

### 対象

- `encodeSequenceToVideo()` が job の codec / profile / bitrate / preset / GOP を読む
- 既存 `ArtifactRenderQueueEncoder` の設定組み立てを再利用
- 未対応 codec は明示的に拒否し、黙って h264 に落とさない

### 非対象

- 外部レンダラの CLI / プロトコル変更
- 新しいコーデックの追加

## 4. 実装フェーズ

### Phase 1: 設定 bridge

1. ジョブのエンコード設定を 1 つの値型へ変換する関数を共有化
2. 外部経路のエンコーダへ渡す
3. 未対応値は理由付きで失敗させる

### Phase 2: 接続

1. `encodeSequenceToVideo()` からハードコードを削除
2. 通常経路と同じ引数建てにする
3. 引数文字列をフレーム中に生成しない（ジョブ境界のみ）

### Phase 3: 検証

1. ProRes 指定で外部レンダしても ProRes になる
2. bitrate 指定が反映される
3. 未対応 codec で明確なエラーが出る

## 5. 受入条件

- [ ] codec / profile / bitrate が反映される
- [ ] 黙って h264 に落ちない
- [ ] 通常経路が回帰しない
- [ ] 失敗時に不完全な動画が残らない

## 6. リスク

- 外部レンダラが作ったフレーム形式と選択 codec が不一致で失敗する
- 引数組み立てを共有化すると通常経路の既存引数が変わる

## 7. 見積

Phase 1: 3h / Phase 2: 3h / Phase 3: 2h → 合計 8h

## 8. 未検証・要確認

- `ArtifactRenderQueueEncoder` の設定型が外部経路から参照可能か
- 未対応 codec の判定表
