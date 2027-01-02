# 依存整理と実装パーティションの計測

2026-12-29。既存の x64-Debug-WideSlocTrial で Wide SLoc版Clang 24、Community、Debug のコンパイル設定を再利用した。ソースは実験コピーで、製品のPCMとオブジェクトは入力としてのみ使用。時間は各コンパイラ起動から終了までの直列合計で、リンク、依存スキャン、他のターゲットは含めない。

## Property、画像キャッシュ、音声

|対象|現行 MiB|整理 MiB|現行 秒|整理 秒|
|---|---:|---:|---:|---:|
|Property.Abstract|29.653|29.426|10.17|13.14|
|Image.ImageF32x4RGBAWithCache|28.469|27.543|10.60|11.03|
|Audio.Segment|16.222|16.291|2.94|3.23|
|合計|74.345|73.259|23.75|27.40|

3巡の各行の中央値。合計は現行30.31、20.10、23.75秒、整理27.40、27.20、28.89秒。容量は1.086 MiB減、時間は安定した改善が見られない。全ての公開モジュールを維持。

- PropertyはMath.Interpolation.Typesを直接importし、QColorを前方宣言。実装から未使用の標準ヘッダー群を削った。別途、Script.Expression.Evaluatorのimportを同名クラスの前方宣言に置き換える案は、単独PCMが生成できても実装で不完全型エラーとなった。他モジュールに所属する型のため、この案は除外した。
- 画像キャッシュはDiligentのインターフェースを前方宣言し、RefCntAutoPtrを維持。実装はDeviceContext.hを直接includeした。
- Audio.Segmentはutilityだけを除去した。公開値のQVectorとインライン演算のalgorithm、limitsを維持した。

現行・整理版ともAbstractPropertyModulationTest、AudioSegmentStandaloneTest、画像キャッシュのCPUコピーと交換の計15件に合格。PropertyのテストにはQVariant、optional、memoryを両構成で明示的に読み込ませた。GPU経路は対象外。

## Shapeの実装パーティション

公開側のShape.Path、Shape.Group、Shape.LayerのPCMは維持。各実装の :Impl を外し、明示的な自己importを削除した。テストのオブジェクトは両構成で共用した。

|対象|削減 MiB|現行 秒|通常実装 秒|
|---|---:|---:|---:|
|Path|41.94|15.26|8.87|
|Group|24.04|6.92|4.44|
|Layer|39.19|11.37|8.57|
|合計|105.17|33.55|18.97|

3巡の合計は現行43.687、33.547、27.067秒、通常実装29.711、18.965、18.106秒。各列の中央値で43.5%短縮。OBJは6,200,698から6,200,170バイト。実装用PCMが3個減る。既存ビルドツリーに古いPCMが残る場合はディスク上の容量が直ちに減るとは限らない。

ShapeGroupContractTest.cpp と ShapeLayerContractTest.cpp の計21件中18件成功。両構成で同じ3件が失敗した。

- NestedRotatedAnchoredTransformsMatchIndependentCornerMapping
- ClonePreservesNestedParentChainAndIsolatesEveryLevel
- MoveOnlyDegeneratePathKeepsItsLocationWhenSampledAndInterpolated

[レビュー用パッチ](shape-implementation.patch)はArtifactCoreを基準とし、CMakeLists.txtとcmake/ArtifactCoreSources.cmakeで対象3ファイルを通常実装に移す。git apply --check で適用可能性を確認した。コンパイラ直接実行での比較であり、CMake再構成と本体ビルドは未検証。

## 再現

リポジトリルートから次を実行する。forwardは診断再現用で、実装のコンパイル失敗を想定する。結果はビルドツリー内のproperty-studyとshape-studyに保存する。

~~~powershell
. ./out/fx-wide-env.ps1
python -B experiments/DBuildStudy/property_try.py forward bench verify
python -B experiments/DBuildStudy/shape_study.py measure check
~~~
