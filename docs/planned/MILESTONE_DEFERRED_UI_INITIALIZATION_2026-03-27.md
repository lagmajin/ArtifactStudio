# Deferred UI Initialization / Lazy Load (2026-03-27)

**ステータス:** In Progress

**最終更新:** 2026-08-15
**判定:** lazy dock／visible thumbnail warmup の基盤は実装済み。全 UI の遅延化と性能受入れは未完了。

## Goal

アプリ起動直後の重い初期化を減らし、最初の表示と初回操作の待ち時間を短くする。

特に以下のような「数が多い」「素材が重い」「見えないのに全部作っている」経路を後回しにする。

- SVG / icon の同期読み込み
- thumbnail の同期生成
- dock / viewer / inspector の初回全件構築
- large list / tree の初期展開
- playback / render / diagnostic の重い初期接続

## Motivation

現在のアプリは、機能が増えるほど起動時の eager load が効いてくる。
実際に、

- `Asset Browser` の thumbnail
- `Contents Viewer` のメディア種別切替
- `Timeline` の各種 icon
- `Console` / `Diagnostics` の初期表示

は、ユーザーが最初に触る瞬間より前に全部準備しなくても成立する。

## Definition Of Done

- 起動直後に必須でない UI が後から構築される
- icon / thumbnail / preview の重い処理が段階化される
- first paint / first interaction が軽くなる
- 表示順序と状態同期が崩れない
- lazy load しても項目の見え方が不自然にならない

## Work Packages

### 1. Icon Warmup Split

対象:

- toolbar
- playback control
- timeline / layer panel
- asset browser

内容:

- 共有 icon cache を持つ
- 起動時は最低限の icon のみ先に読む
- それ以外は first show / first use で warmup する

状態:

- 2026-03-27 時点で、いくつかの widget で delayed icon load の方向に寄せ始めた
- 2026-03-27 時点で、`ArtifactContentsViewer` の video / 3D model page を first use まで遅延生成するようにした
- 2026-03-27 時点で、`ArtifactPropertyWidget` の初回 rebuild を show 後の event loop に遅延するようにした
- 2026-04-08 時点で、`Playback Control` / `Debug Console` / `AI Chat` を lazy floating dock に寄せた

### 2. Thumbnail / Preview Deferral

対象:

- asset browser
- contents viewer

内容:

- 一覧表示時は placeholder を出す
- thumbnail は queue / timer / background task で少しずつ埋める
- visible 範囲だけ優先して読む

状態:

- 2026-03-27 時点で、`Asset Browser` の thumbnail warmup queue を入れ始めた

### 3. Dock / Panel First Show Load

対象:

- console
- diagnostics
- properties
- contents viewer

内容:

- panel 初回表示まで heavy widget を作らない
- hidden panel の data refresh を遅延する
- パネル切替時だけ必要な state を構築する
- `Debug Console` / `AI Chat` / `Playback Control` のような非必須 dock は first show まで構築しない

### 4. Deferred Playback / Render Bootstrap

対象:

- playback service
- render queue

内容:

- 起動時に全部の backend を初期化しない
- 最初に必要な backend だけ作る
- diagnostic / warmup を初回再生後に回す

### 5. State Sync Safety

対象:

- project / composition / selection sync
- layer panel
- timeline

内容:

- lazy load しても current composition / current layer の追従が壊れないようにする
- 初回 load 後に state を再同期する

## Recommended Order

1. Icon Warmup Split
2. Thumbnail / Preview Deferral
3. Dock / Panel First Show Load
4. Deferred Playback / Render Bootstrap
5. State Sync Safety

## Notes

`Asset Browser`、`Contents Viewer`、`Timeline`、`Console` のような高頻度 UI から効く。
非必須 dock は first show / first use まで遅延して、初回表示を軽くする。

このマイルストーンは「見た目を変える」より「最初の体感を軽くする」ためのもの。
`Asset Browser`、`Contents Viewer`、`Timeline`、`Console` のような高頻度 UI から効く。

---

## Static audit follow-up (2026-07-25)

現行ソースを確認した結果、dock の遅延生成と一部 widget の初回処理遅延は実装済みだが、マイルストーン全体の性能効果と state sync の網羅的な検証は未完了である。

| Work package | 現状 | 判定 |
|---|---|---|
| Icon Warmup Split | lazy dock 機構と一部の delayed icon/load 経路は存在するが、全対象の共有 icon cache と warmup 完了は未確認 | 部分実装 |
| Thumbnail / Preview Deferral | Asset Browser の thumbnail warmup queue の基盤はあるが、visible 優先・段階処理の全経路は未確認 | 部分実装 |
| Dock / Panel First Show Load | `ArtifactMainWindow` に placeholder、factory、first-show materialization、生成時間・失敗状態の記録がある | 実装済み（基盤） |
| Deferred Playback / Render Bootstrap | render 初期化の遅延箇所はあるが、playback/render backend 全体の遅延初期化は未確認 | 部分実装 |
| State Sync Safety | selection sync や deferred event は存在するが、lazy load 後の全 panel の再同期を検証できる証拠は不足 | 未確認 |

## Update 2026-08-15

`ArtifactMainWindow` の placeholder／factory／first-show materialization、生成時間・失敗状態の記録、非必須 dock の遅延生成、Asset Browser の非同期 thumbnail／waveform queue、Property／Viewer の初回処理遅延を現行コードで確認した。lazy UIの基盤は実装済みである。

一方、全対象の共有 icon cache／warmup、visible範囲優先の全thumbnail経路、Playback／Render backend全体の遅延初期化、lazy load後の全panel再同期、first paint／first interactionの定量効果は未確認。全UIの遅延化と性能受入は pending とする。

**判定**: Dock / Panel の基盤は実装済み、他の項目は部分実装または検証待ち。first paint / first interaction の改善量はビルド・実行計測なしには完了扱いにしない。

## 2026-08-15 現行コード照合

`AppMain.cppm`／`ArtifactMainWindow.cppm` で、placeholder、factory、first-show materialization、floating／tabbed lazy dock、生成時間・失敗状態の記録、dock layout の保存／復元を再確認した。Asset Browser は placeholder と visible／近傍優先の非同期 thumbnail warmup、Contents Viewer／Property Editor／Timeline には初回生成を遅延する導線がある。

一方、icon cache の全体統合、Playback／Render backend の全面的な遅延初期化、hidden panel の refresh 抑制、lazy load 後の全 panel state 再同期は未確認。first paint／first interaction の改善量、終了時 watcher／factory の安全な破棄も runtime 未検証である。今回はビルド・テストを実行していない。
