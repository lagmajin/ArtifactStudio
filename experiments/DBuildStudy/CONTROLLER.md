# CompositionRenderController の実装パーティション比較

2026-12-29。既存の x64-Debug-WideSlocTrial、Clang 24、Community、Debug。ソースをコピーし、build.ninjaのコンパイラ設定と既存依存PCMを再利用。出力は同ツリーの controller-study 配下に隔離。

## 結果

|パーティション|現行PCM MiB|変更後PCM MiB|現行 秒|変更後 秒|
|---|---:|---:|---:|---:|
|ChannelPresentation|4.30|0|28.878|14.118|
|MaskEditing|47.94|0|68.492|17.479|
|GizmoEditing|101.64|0|159.710|25.085|
|ViewportGeometry|124.45|0|275.427|37.428|
|共通の宣言 Operations|—|130.18|—|306.915|
|合計|278.33|130.18|532.507|401.025|

PCMは4個から1個、148.14 MiB減（53.2%）。OBJは5,242,370から5,310,150バイト。実装4個を全てコンパイルする工程は共有宣言を再利用できれば94.110秒。各工程1回の観測で、現行と変更版は並行実行した時間帯があり空き物理メモリが約1.3 GiBまで低下した。合計は工程の経過時間の和で、全体ビルドの待ち時間や実際の差分ビルドの計測を含まない。

## 設計と範囲

以前挙げた約833 MiBは大きい6個の小計。全9パーティションは927.66 MiBで、すべてに直接の利用者があり、Shapeのように宣言を移さずに実装用PCMを消せる候補は0個。独立した関数が中心の上記4個について型と関数宣言を内部パーティション :Operations に集約した。実装4個は通常の実装単位とし、明示的な自己importを除き :Operations をimportする。共有する宣言の変更時には再コンパイル範囲が広がる可能性がある。共通の宣言をさらに絞る余地がある。

Implは共有クラス定義、LayerDrawingHelpersとPointwisePreviewCacheはインターフェース、LayerDrawingとRasterEffectsは他のパーティションとの依存やインラインの計画構築処理を持つため今回の移植対象外。5個が同容量なら9個合計で約779.51 MiBという算術上の目安。利用元17ファイルの65本のimportの更新と再ビルド、CMakeソース登録、全体リンクは未実施。既存ImplのPCMと試作品の混在を避けた。

## 検証と再現

llvm-nmで抽出したArtifact名前空間の外部自由関数74シンボルが一致。4機能から1関数ずつアドレスを取る利用元をコンパイルし、未定義参照4個と実装側定義が一致。ベジェ補間257点、ギズモ距離、モーションパスのサンプル間隔4条件は両版の関数を抽出した実行ファイルで合格。画面表示やGPU出力の同一性は未検証。

ルートで以下を実行する。宣言抽出は今回のソースの書式に限定した実験用。再計測時は競合を避けるため順に実行する。

~~~powershell
. ./out/fx-wide-env.ps1
python -B experiments/DBuildStudy/controller.py current
python -B experiments/DBuildStudy/controller.py split
python -B experiments/DBuildStudy/controller.py consumer
python -B experiments/DBuildStudy/controller.py report
python -B experiments/DBuildStudy/controller_probe.py test
~~~

[残り5パーティションの実測と9個の合計](CONTROLLER_REST.md)
