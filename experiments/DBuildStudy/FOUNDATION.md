# 基盤4モジュールのコンパイル比較

## 結果

|構成|3巡の合計秒|中央値 秒|公開部 秒|C++実装 秒|D 秒|PCM MiB|OBJ MiB|
|---|---|---:|---:|---:|---:|---:|---:|
|現行|45.90 / 37.39 / 29.99|37.39|19.32|18.00|—|107.211|2.612|
|依存整理|29.72 / 34.53 / 24.77|29.72|13.05|16.15|—|96.066|2.449|
|D併用|34.01 / 33.59 / 34.02|34.01|18.82|15.14|0.048|96.047|2.426|

中央値は列ごとに算出。現行比の時間短縮は20.5%と9.0%。D併用は依存整理だけの場合より中央値で14.4%長い。両者の同一ソースの公開部にも時間差があり、差全体を言語の効果とはみなせない。PCMは全構成4個でD併用の追加削減は約20 KiB。対象外のUtils.Convertor.StringのPCMは集計外で、他のビルド対象から外れる保証はない。

|PCM MiB|現行|依存整理|D併用|
|---|---:|---:|---:|
|Utils.Id|28.228|20.883|20.883|
|Image.ImageF32x4_RGBA|29.441|25.607|25.607|
|Utils.String.UniString|17.283|17.317|17.317|
|Math.Vec|32.258|32.259|32.239|

## 検証

全構成36件中35件合格。既存IdContractTestは現行にないisValid()を使うため、実験コピーのみ1か所をstatic_cast<bool>(value)に変更。全構成でIdContractTest.EmbeddedNullSuffixDoesNotTruncateMalformedUuidInputが失敗し、埋め込みNUL以降に文字がある不正なUUIDがnilにならない。比較のため現行動作を維持した。verifyはこの失敗で非ゼロ終了する。

MathVecTestと追加テスト4件（UTF-16比較、UUID順序、範囲外アクセスを含むBGRA読み書き、正規化）は合格。llvm-nmでId、UniString、画像型から抽出した106個のC++メソッドシンボルの集合が一致した。インラインのVecは利用元テストで確認。全体のABI保証は行っていない。

## 対象と条件

2026-12-29、Windows x64、Visual Studio Community、既存の x64-Debug-WideSlocTrial の Clang 24 と LDC 1.43.0 BetterC（-g -O0）。対象の .ixx 4個、.cpp 3個を毎回コンパイルし、D併用版はDオブジェクト1個も含める。Math.Vecはインライン実装のみ。CMake生成済みのbuild.ninjaと.modmapから各ファイルの設定を再利用し、対象の出力を構成別に隔離。実験コピーは全構成でLF。3巡でコンパイル順を巡回し、各コンパイラの起動から終了までを直列合計した。依存先の既存PCM、ライブラリを使用し、テストビルド、リンク、依存スキャン、起動前の入力準備を除外。OSのキャッシュは消去していない。全体クリーンビルドや製品の差分ビルドの実時間には換算できない。

## 移植範囲

|対象|C++の依存整理|Dへ移した処理|
|---|---|---|
|Utils.Id|公開側のBoostをUUID型に絞り、Qtのハッシュ関数・文字列を直接include|16バイトのnil・等価・順序判定|
|Image.ImageF32x4_RGBA|QObject継承を維持してQImageとcv::Matを前方宣言。実装はOpenCVのcore・imgprocを直接includeし未使用の標準ヘッダーを除去|getPixel・setPixelの赤青チャンネルの入れ替え|
|Utils.String.UniString|QStringを前方宣言し、実装から未使用の標準ヘッダー群とUtils.Convertor.Stringのimportを除去|UTF-16の符号単位比較を6種類の演算子で共有|
|Math.Vec|明示的なmatrix_transformヘッダーを除去。GLMの型、Qt変換、constexpr演算を維持|safeNormalizeの2D・3Dベクトル長の二乗|

公開モジュール名、既存のクラス、メソッド、テンプレートは維持。D側は4関数で、C++にQt、OpenCV、Boost、GLMと所有権の処理を残す。画像の入出力や演算全体を移した値ではない。特に画素単位の外部関数呼び出しには実行時コストがあり得る。速度やSIMDへの影響は未評価。依存整理で間接includeに依存した別の利用元には明示的なincludeが必要になる可能性がある。

## 再現方法

ルートから実行。verifyはbenchの直後に実行し、測定したオブジェクトにテストをリンクする。生成物は out/build/x64-Debug-WideSlocTrial/foundation-study/ に保存。

~~~powershell
. ./out/fx-wide-env.ps1
python experiments/DBuildStudy/foundation.py bench
python experiments/DBuildStudy/foundation.py verify
python experiments/DBuildStudy/foundation_summary.py
~~~
