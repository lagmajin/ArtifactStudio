# CompositionRenderController の状態依存とD計算の分離

[7分割版](ROLES.md)を基準とする実験用コピー。製品へは未適用。

## 実測

|工程|元の7組|8組|9組（所有分離）|
|---|---:|---:|---:|
|全PCM MiB|401.481|401.481|401.481|
|うちImpl MiB|28.558|28.558|28.558|
|全体初回の直列換算 秒|2753.591|2925.739|2913.906|
|非公開実装と新規D 秒|1554.698|1726.846|1715.013|
|非公開実装と新規D OBJ bytes|35967227|37228653|38883546|
|Frame FOV 45→46度 秒|239.245|140.493|140.493|
|Overlay 最大ラベル24→25 秒|248.933|195.144|195.144|
|Input ハンドル16→17 秒|206.030|232.137|232.137|
|Lifecycle 色ターゲット数4→5 秒|266.910|202.597|134.289|
|キャッシュ上限16→17 Miピクセル 秒|250.578|0.061|0.061|
|Navigation 下限0.25→0.26 秒|96.190|92.362|92.362|
|Draw 履歴32→33 秒|7.636|7.718|7.718|

各1回。既存x64-Debug-WideSlocTrialのclang-clとLDC 1.43.0、DはbetterC -g -O0。計測対象はコンパイラ起動からOBJ生成まで。初回は各工程の実測時間の和。共通1198.893秒は前回の公開モジュール・共通パーティション・関連実装・軽量Impl・6ヘルパーの記録。元の7組の初回、Navigation、Drawも前回記録。旧版の残る差分は今回再コンパイル。8組と9組で同一の工程は同じ値を使用した。ソース生成、スキャン、リンク、外部依存の生成と並列効果は含めていない。負荷やキャッシュで時間は変動する。変更を同時に入れたため各施策単独の寄与は分離できない。

## 実装

- 実行状態の追加8クラスにあった642フィールドを、使用先と元の宣言順を基に260個の連続したグループへ分けた。各実装は必要なグループの定義だけを読み、所有側で定義した参照取得関数からアクセス。従来の共通6状態、型宣言、参照取得関数の宣言は共通。型変更が常に1ファイルで済む保証はない。細かい関数呼び出しとコード増加の実行コストは未計測。
- Frame 178、Overlay 230、Input 276フィールドの定義を参照。8組ではLifecycleが全状態を所有。9組ではStorageに所有を移してLifecycle（Host）は290フィールドを参照。全体レイアウト変更のため3組以外も再ビルド。
- 直接includeは従来86からFrame 62、Overlay 61、Input 64、Host 64へ削減。OpenCVの一括ヘッダーを除き、cv::Matを扱う箇所にcore.hppを残した。DiligentのRenderDevice、未使用のQtヘッダーも除外。推移依存の消滅は意味しない。
- FrameExecutionとOverlaysを独立してコンパイル。9組の初回秒数はFrame 230.153、Overlay 293.890、Input 334.829、Host 133.951、Storage 45.360、Navigation 100.668、Gpu 199.979、Editing 232.194、Paths 142.356、D 1.633。
- Dにキャッシュ縮尺、楕円ブラシ輪郭33点、ドラッグ変換の倍率と回転係数、視線方向の4計算を移した。入力側は回転係数をループ前に求める。C ABIの固定長出力は呼出側で確保。Dの初回1.633秒と変更時0.061秒は別の実測。キャッシュ上限をC++に残した場合も別ファイル化すれば再コンパイルを局所化できるため、この差は言語だけの効果とはいえない。

## 検証

全OBJ生成成功。llvm-nmで旧版のコントローラー関数514件と一致。4関数のC ABI定義と参照を照合。新規の外部参照はCRT数学関数5個のみ。D実OBJとC++参照式をリンクし、有限入力各1024件、計4096件の最大絶対誤差は0。入力全域の等価性や描画一致は未確認。既存ヘルパーの履歴32/33件等も合格。依存ライブラリを除いた9組＋Dの診断リンクは未定義シンボル1908件で失敗、重複定義の報告なし。製品全体のリンク、実行、描画とランタイム性能は未検証。

## 再現

7分割版の実験出力がある環境で実行。出力は controller-study/full/ports。入力と応答ファイルが同じ成功済みC++工程は再利用する。testmath は既存D OBJを再テストする。

~~~powershell
. ./out/fx-wide-env.ps1
python -B experiments/DBuildStudy/ports.py prev
python -B experiments/DBuildStudy/ports.py kernels
python -B experiments/DBuildStudy/ports.py ports
python -B experiments/DBuildStudy/ports.py deltas
python -B experiments/DBuildStudy/ports.py oldmath
python -B experiments/DBuildStudy/ports.py isolate
python -B experiments/DBuildStudy/ports.py reportports
python -B experiments/DBuildStudy/light.py verify
~~~
