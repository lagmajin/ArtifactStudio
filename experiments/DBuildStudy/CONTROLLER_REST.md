# CompositionRenderController の残り5パーティション

## 実測結果

|対象|現行PCM MiB|整理PCM MiB|現行工程 秒|整理工程 秒|
|---|---:|---:|---:|---:|
|描画系4個|377.22|128.62|676.36|414.01|
|Impl|272.11|267.65|1255.21|1600.96|
|今回5個|649.33|396.27|1931.57|2014.97|
|前回4個|278.33|130.18|532.51|401.03|
|9個合計|927.66|526.45|2464.08|2416.00|

描画系はDrawing生成378.485秒、LayerDrawing実装35.528秒。今回5個のPCMは2個になり253.07 MiB減（39.0%）。OBJは4,038,252から4,100,998バイト。Implは4.46 MiBしか縮まらず、単独の所要時間は345.75秒増えた。今回の5個では合計4.3%長く、前回分を加えた合計では約2%短い。比較時期とマシン負荷が異なり、時間短縮の再現性は未確認。9個のPCMは3個になり401.21 MiB減（43.3%）。全体の38.68 GiBに対して約1%に相当する。

## 検証範囲

- llvm-nmで抽出したArtifact名前空間の外部自由関数11個のシンボル集合が一致。全クラスのABI同一性までは保証しない。
- 現行と整理版からEffectMaskDescriptorとcompositionQImageToCvMatを抽出したテストで、マスク合成の有効判定16組とRGBからBGRへの変換が両版で合格。
- 既存実装のimportを置き換えたコピーでPointwisePreviewCache.cpp（22.319秒）とViewNavigation.cpp（96.526秒）がコンパイル成功。後者は新しいOperations、Drawing、Implの3個を同時に使用。製品全体のリンク、CMake再構成、GPU描画比較は未実施。

## 構成

2026-12-29、x64-Debug-WideSlocTrial、Clang 24、Community、Debug。前回の[4個の実験](CONTROLLER.md)で作成した Operations を再利用した。生成物はビルドツリーの controller-study/rest に保存する。

- PointwisePreviewCache と LayerDrawingHelpers の公開宣言、RasterEffects の定義、LayerDrawing の関数宣言を Drawing に集約。LayerDrawing の本体だけを通常の実装単位に移した。既定引数は宣言に残す。
- Impl は値で保持する共有型とクラス定義があるため、パーティションを維持。以前のパーティションのimportを Operations と Drawing に置き換えた。Impl内部の関数移動は行っていない。
- 比較元は対象ソースより新しい既存のPCMとOBJ。時間は同じビルドツリーの.ninja_logの2〜3回の工程別中央値を合計。新構成はコンパイラ直接実行1回。既存の依存PCMを入力にした。負荷やページキャッシュの条件が異なる。全体ビルドの壁時計時間や再現可能な短縮率の測定ではない。
- 新構成ではDrawingの変更がキャッシュ利用元にも波及する。PCMとOBJの容量を別々に集計し、リンクやテスト、呼び出し側の再コンパイルは時間に含めない。実験コピー専用の置換処理で、製品のCMakeやソースは変更していない。

## 再現手順

前回の controller.py split が完了した同じビルドツリーで実行する。

~~~powershell
. ./out/fx-wide-env.ps1
python -B experiments/DBuildStudy/controller_rest.py rest
python -B experiments/DBuildStudy/controller_rest.py consumers
python -B experiments/DBuildStudy/controller_rest_test.py test
python -B experiments/DBuildStudy/controller_rest_report.py history
~~~
