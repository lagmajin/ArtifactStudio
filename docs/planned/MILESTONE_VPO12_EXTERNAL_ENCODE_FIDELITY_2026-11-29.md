# MILESTONE: 外部レンダラ後のエンコード設定忠実性（VPO12）

**最終更新:** 2026-12-07
**ステータス:** In Progress（実装済み・ビルド／実動確認待ち）
**元分析:** `docs/analysis/VP_OFFLINE_RENDER_NEW_IDEAS_2026-11-29.md` §2.3
**優先度:** 効果 高 / コスト S

## 1. 目的

外部レンダラ経路で書き出したシーケンスを動画にまとめるとき、ジョブで選んだ codec／profile／bitrate／preset／GOP を反映し、失敗時に不完全な最終動画を残さない。

## 2. 現状（2026-12-07 静的確認）

- `encodeSequenceToVideo()` はジョブの codec、profile、bitrate、preset、GOP、pixel format を FFmpeg 引数へ変換する Encoder モジュールの helper を使う。
- 未対応 codec／profile は理由付きで失敗し、既定 H.264 へ黙って置き換えない。
- エンコード先は拡張子を保った UUID 付き partial file とし、成功時だけ最終パスへ移す。明示 overwrite 時は既存出力を一時退避してから置換する。
- helper は通常の codec 既定値を使い、software FFmpeg では無効な NVENC 向け XPU preset override を適用しない。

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
2. 外部経路のエンコーダ引数へ変換する
3. 未対応値は理由付きで失敗させる

### Phase 2: 接続

1. `encodeSequenceToVideo()` からハードコードを削除
2. 通常経路の codec mapping と job 由来の既定値を使う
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

- ProRes profile、bitrate、H.264/H.265 の preset／GOP が実際の FFmpeg 出力へ反映されるか確認する
- 未対応 codec／profile のエラーと partial file の後始末を実動で確認する
- 通常の Render Queue encoder に回帰がないことを確認する
