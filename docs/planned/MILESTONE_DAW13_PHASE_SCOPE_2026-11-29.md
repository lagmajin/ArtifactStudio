# MILESTONE: 位相相関／Lissajous スコープ（DAW13）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/DAW_LIKE_AUDIO_FEASIBILITY_2026-11-29.md` §2.4
**優先度:** 効果 中 / コスト M

## 1. 目的

モノラル再生での位相打消しを目視で診断できるようにする。LUFS／ピーク・メーターでは検出できない問題を扱う。

## 2. 現状（静的事実）

- `Artifact/include/Audio/ArtifactAudioWaveform.ixx:76-83`: `AnalyzerType::Phase` / `Lissajous` を宣言。
- 同 `:120-127`: `computeSpectrum()` / `computePhase()` / `computeSpectrogram()` を公開。`:138-140`: `computeCorrelation()`。
- `Artifact/src/Audio/ArtifactAudioWaveform.cpp:384-403`: 複素 FFT 位相、`:405-435`: スペクトログラム、`:441-465`: 正規化ステレオ相関を実装。
- `Artifact/src` / widgets / tests に呼び出し箇所ゼロ（宣言・定義・W_OBJECT_IMPL のみ）。
- `MILESTONE_PRO_MONITORING_SCOPES_2026-08-08.md:14-37` は映像の Vector/Parade/Histogram で、音声位相は対象外。

## 3. スコープ

### 対象

- 既存 `computePhase()` / `computeCorrelation()` をスコープ表示へ接続
- Lissajous（左右を X/Y に置く）と相関計（-1〜+1）の 2 表示
- マスター／選択バスのいずれを表示するかの切替

### 非対象

- 新しい解析アルゴリズム
- 波形エディタへのスペクトログラム統合（候補プール）

## 4. 実装フェーズ

### Phase 1: 解析接続

1. 既存解析器をバス出力へ接続（新規シグナル禁止）
2. モノラ入力では「位相情報なし」を返す
3. 計算結果を表示用の値型にまとめる

### Phase 2: 表示

1. 既存の描画基盤（renderer DTO／既存ウィジェット）で Lissajous を描く
2. 相関係数を数値とバーで表示
3. QtCSS / 新規 `QPainter` 合成を追加しない

### Phase 3: 検証

1. 同一信号（モノ相当）で相関 ≈ +1
2. 反転信号で相関 ≈ -1
3. 無音で 0／無効表示

## 5. 受入条件

- [ ] 2 表示が動作する
- [ ] 反転位相を検出できる
- [ ] モノラ／無音で安全
- [ ] フレーム中に大きな配列を確保しない

## 6. リスク

- 位相の表示スケールと相関の意味が利用者に伝わりにくい
- 既存の解析関数がステレオ固定を前提としている

## 7. 見積

Phase 1: 6h / Phase 2: 12–16h / Phase 3: 6h → 合計 24–28h

## 8. 未検証・要確認

- `computeCorrelation()` の入力契約（チャンネル数・サンプル数）
- 既存ウィジェットのどこへスコープを追加するか
