# Frame 5モジュールの比較

## 2026-12-29 計測結果

|構成|直列合計3回（秒）|中央値|公開部|C++実装|D|PCM MiB|OBJ MiB|
|---|---|---:|---:|---:|---:|---:|---:|
|current|25.98 / 36.73 / 38.98|36.73|22.41|14.32|—|91.142|2.241|
|clean|14.39 / 21.09 / 21.72|21.09|7.87|13.09|—|28.991|1.992|
|hybrid|18.69 / 18.37 / 24.06|18.69|7.19|13.21|0.126|28.991|1.999|

|PCM MiB|現行|依存整理|D併用|
|---|---:|---:|---:|
|Rate|31.382|0.061|0.061|
|Position|18.673|18.815|18.815|
|Offset|7.360|5.778|5.778|
|Time|0.431|0.041|0.041|
|Range|33.295|4.296|4.296|

全構成PCMは5個。依存整理による削減は62.15 MiB（68.2%）、現行の全体38.68 GiBに対し約0.16%。D併用と依存整理のみの差は+16バイト。現行比で合計中央値は42.6%、49.1%短縮。D併用がcleanより短かったのは2巡目のみであり、同一のインターフェース工程にも時間差があるためDによる追加短縮は未確定。

Dのみに閉じた修正ならコンパイル工程の目安は0.100〜0.138秒。cleanの各cpp単独の中央値はTime 0.234、Position 0.615、Offset 1.303、Rate 5.138、Range 5.785秒。今回の各工程からの推定で、実際の差分ビルドとリンクは未計測。公開APIを触らずcpp内で完結する変更でも通常は既存PCMの再生成を要しない。

## 比較条件

既存の x64-Debug-WideSlocTrial の build.ninja と各 .modmap から clang-cl の設定を取得。VS Community、Wide SLoc版 Clang 24、Debug、LDC 1.43.0 BetterC（-g -O0）を使用。実験コピーは同じビルドツリーの frame-study 内で構成別に隔離。製品側のCMakeやソースは変更しない。

- current は製品ソースのコピー。各構成とも入力の改行をLFに統一。
- clean はRateとRangeでQString、QJsonObjectを前方宣言し、PositionからQString、RangeとOffsetからunordered_map、unordered_set、type_traits、Timeからutilityの直接includeを削除。公開クラスのレイアウト、関数宣言、モジュール名、importは維持。
- hybrid はcleanと同じ公開ソース。5モジュールの丸め、秒とフレームの変換、加減乗除、範囲判定などを9個のC ABI関数経由で単一のDオブジェクトに移す。Qt、JSON、PImpl、演算子のラッパー、残りの計算はC++に保持。個々のスカラー演算を境界越しに呼ぶ構成の実行速度は未評価。

5つのインターフェースと5つの実装、該当時はDも毎回再コンパイル。実行順を巡回させて3巡。各コンパイラ起動から終了までを直列で合計。追加の依存先PCMとArtifactCore.libは既存生成物を利用。テストのコンパイル、リンク、全体の再ビルド、依存スキャン、キャッシュ消去は計測に含めない。各列の中央値は独立集計。構成ごとのディレクトリ名などに起因し得る微小なPCMサイズ差は圧縮効果に数えない。

## テスト結果

各構成とも112件中106件成功。追加のPublicArithmeticは全構成で成功。GoogleTestのJSONを照合し、失敗6件と各アサーションの診断が一致した。抽出したC++メソッド200シンボルの集合も一致した。現行から失敗していた以下の6件は比較条件を維持するため未修正。

- TimeCodeTest.DropFrameRoundTripsAroundEveryMinuteAndTenMinuteBoundary
- RationalTimeTest.RescaledToAvoidsIntermediateOverflowNearSignedLimits
- FrameRateContractTest.WritingFloatRateRemovesStaleRationalFields
- FrameRateContractTest.FractionalRationalJsonDoesNotTruncateExistingRate
- FrameRateContractTest.FractionalRationalJsonDenominatorDoesNotTruncateExistingRate
- FrameRateStorageScaleTest.RatesAtOrBeyondInt64LimitSaturateToMaximum

## 検証方法

FrameRateContractTest、FrameRateStorageScaleTest、FrameTimeTestを各構成でコンパイルし、対象オブジェクトを明示的にリンク。FrameRateContractTestはQJsonObjectを直接使用しているため、依存整理後に暗黙の読み込みに頼れずコンパイルが失敗した。3構成共通でテストのみに /FIQJsonObject を付与。利用元の間接include依存には同様の修正が必要な可能性がある。

追加のPublicArithmeticテストは−1000〜1000の各整数、6種類の正のfpsで公開APIの結果を確認。llvm-nmによるメソッド名の比較は抽出できた外部定義が対象。製品全体のABI互換性や全利用元のコンパイルを保証するものではない。

## 再現手順

リポジトリルートで実行する。verifyはbenchの直後に使う。GoogleTestに失敗がある場合は全構成の実行後に非ゼロを返す。集計は別途実行する。

~~~powershell
. ./out/fx-wide-env.ps1
python experiments/DBuildStudy/frame.py bench
python experiments/DBuildStudy/frame.py verify
python experiments/DBuildStudy/frame_summary.py
~~~

結果は out/build/x64-Debug-WideSlocTrial/frame-study/results.json と各構成の test.json、test.log に保存。
