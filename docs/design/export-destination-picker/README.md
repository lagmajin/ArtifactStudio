# Export Destination Picker 採用モック

**最終更新:** 2026-12-07

## 採用画像

- `export-destination-picker-dcc-concept-2026-09-12.png`

## 採用範囲

- Places、destination browser、output previewの3ペイン構成
- base name、version、frame token、subfolder pattern、insert token
- format、frame range、推定容量、空き容量、最終filenameの事前表示
- non-overwriteを既定とするconflict policyと具体的な衝突説明

## 責務境界

- 保存先と最終output pathの構築・検証を担当する。
- render開始、encoder設定、frame生成、queue mutationは既存Render Queue経路へ渡す。
- 衝突時に暗黙上書きせず、Create next versionを安全な既定とする。
- 推定容量を確定値として表示せず、estimateであることを明記する。

## 実装状況

- Render Output Settings の Browse 操作を `RenderDestinationPickerDialog` に置き換えた。
- folder、base name、version、image-sequence token、extensionと最終pathを一画面で確認できる。
- 既存ファイルがある場合は、確定pathを次の空きversionへ進める。暗黙の上書きは行わない。
- 画像連番は `[####]` と実際の `name_0001.ext` 形式の既存フレームを照合し、プレビューを次の空きversionへ進める。
- 同じ保存先ディレクトリの連番一覧はピッカー表示中に再利用し、入力のたびにディレクトリ全走査を繰り返さない。レンダー開始時には最新の競合状態を再確認する。
- 保存先ボリュームの空き容量を表示し、空き容量が足りない場合は警告する。
- H.264/H.265 のビットレート指定対応バックエンドでは、目標ビットレート、音声設定、フレーム数から動画の予想サイズを表示する。20%の計画余裕を含む概算であり、実サイズは変動する。
- 画像連番は内容と圧縮方式でサイズが変わるため、事前の確定的なサイズ見積りを表示しない。
- format、codec、frame rangeの編集とrender queue mutationは既存の Render Output Settings／Render Queue の責務として残す。

## 生成プロンプト要約

render destination browserにversion／frame token、subfolder、conflict policy、filename result、推定容量／空き容量を統合し、確定前に出力結果を読めるDCC専用画面を指定した。
