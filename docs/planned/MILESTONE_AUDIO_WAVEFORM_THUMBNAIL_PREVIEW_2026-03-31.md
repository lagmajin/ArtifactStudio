> **SUPERSEDED** — 2026-08-04: 統合先 [MILESTONE_AUDIO_WAVEFORM_2026-03-29.md](MILESTONE_AUDIO_WAVEFORM_2026-03-29.md)

**最終更新:** 2026-08-15

# マイルストーン: Audio Waveform Thumbnail Preview

**ステータス:** In Progress

ステータス: Phase 1／2・初期 UX 実装済み（長時間音声・cache 運用・表示整合・runtime 検証待ち、静的確認 2026-07-29）

> 2026-03-31 作成

## 目的

アセットブラウザや関連ビューで、音声ファイルのサムネイルとして波形プレビューを表示する。

単なるアイコンではなく、音の密度や区切りが一目で分かるようにする。

---

## 背景

音声アセットは現在のところ、基本的にアイコン表示に近い。

波形が見えると:

- 無音やピークの有無が分かる
- 近い内容のファイルを見分けやすい
- 編集対象の選定が速くなる

---

## 方針

### 原則

1. wave preview は thumbnail の拡張として扱う
2. 重い解析は非同期化する
3. 表示用の簡易波形と、再生/編集用の高精度波形を分ける
4. まずは mono / stereo の基本波形で十分
5. 未解析時は通常アイコンへ fallback する

### 想定する表示

- 全体の振幅 envelope
- 中央線を基準にした上下波形
- クリップ位置や duration の視覚化

---

## Phase 1: Waveform Extraction

### 目的

音声ファイルから thumbnail 用の波形データを生成する。

### 作業項目

- FFmpeg もしくは既存 audio decode 経路から PCM を取得する
- sample を縮約して preview 用 envelope に落とす
- cache key を file path + size + sample rate で管理する

### 完了条件

- 音声 1 ファイルから軽量波形データを作れる
- 生成が UI を止めない

---

## Phase 2: Thumbnail Rendering

### 目的

waveform を `QPainter` で描画し、サムネイルとして表示する。

### 作業項目

- normalized amplitude を線/面で描く
- background / accent / peak 色を theme と合わせる
- thumbnail cache に波形 pixmap を保存する

### 完了条件

- Asset Browser で音声の見た目が判別しやすい
- 小さな表示でも波形と分かる

---

## Phase 3: UX Integration

### 目的

waveform preview をワークフローに乗せる。

### 作業項目

- hover / detail panel で波形プレビューを出す
- render queue / source inspector と整合する
- long audio の warmup / cache eviction を整える

### 完了条件

- 音声素材がプロっぽく見える
- 検索 / sort / status 表示と共存できる

## 2026-07-25 現状確認

Asset Browser には音声ファイルを対象にした波形サムネイル生成が実装済み。`QtConcurrent`／`QFutureWatcher` による非同期処理、最大30秒の軽量読み込み、peak／RMS envelope の描画、生成中の通常アイコン fallback、失敗パスの記録、thumbnail cache、世代番号による古いジョブ破棄、300ms hover preview が存在する。

未完了または未検証なのは、cache key のファイルサイズ／更新時刻／sample rate 連携、長時間音声全体の代表性、cache eviction、詳細パネル・Source Inspector・Render Queue との表示整合、実行時の大量アセット負荷である。判定は「Phase 1／2と初期UXは実装済み、長時間音声と運用面の仕上げが残る」とする。

## Update 2026-08-15

Asset Browser の非同期 waveform thumbnail、生成中 fallback、失敗時 fallback、generation による stale job 破棄、hover preview と cache 経路を現行コードで再確認した。Phase 1／2 と初期 UX は実装済み相当だが、長時間音声の代表性、cache eviction、source metadata 変更時の全表示面更新、Source Inspector／Render Queue との整合、大量アセット時の runtime 負荷は未完了または未検証とする。

追加確認として、Asset Browser の thumbnail 用 decode は現在 `SimpleWav` 経路に限定されており、FFmpeg の一般音声 decode 経路とは接続されていない。WAV 以外の音声形式を thumbnail 対象として完全対応するには、既存 `FFmpegAudioDecoder` を使った非同期抽出契約が必要であり、今回は既存 decoder の責務を重複実装しないため未変更とした。
