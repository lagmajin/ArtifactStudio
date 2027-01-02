# CompositionRenderControllerImpl の状態6分割試験

前回の [Operations / Drawing 統合版](CONTROLLER_REST.md) を基準とした。製品への適用なし。
宣言は :Impl の単一PCMを維持し、状態を非仮想の基底構造体へ部分移動した。
各分類から計11関数を通常の実装単位へ移動。所有権や複数分類にまたがる処理などは引き続き Impl に残る。

|分類|実装単位の秒数|移動した処理|
|---|---:|---|
|描画|37.809|applyViewState, pushViewHistory|
|GPU|27.945|surfaceGeneration|
|レイヤー|37.258|rubberBandCanvasRect, shapeVertexMarqueeCanvasRect, lassoCanvasPolygon|
|マスク・ギズモ|24.326|maskViewNavigationLocked|
|キャッシュ|24.088|resetOnionSkinHistory, damageTracker|
|フレーム|31.626|interactionBusy, recordInteractionPerfEvent|

|対象|統合版|6分割|変化|
|---|---:|---:|---:|
|Impl PCM (bytes)|280649836|280363464|−286372 (−0.10%)|
|Impl PCM生成と同時のOBJ生成 (秒)|1600.961|1697.593|+96.632|
|追加6実装 (秒)|0|183.052|+183.052|
|Implと実装計 (秒)|1600.961|1880.645|+17.5%|
|ViewNavigation込み (秒)|1697.487|2064.867|+21.6%|
|履歴上限32→33の差分 (秒)|1667.232|32.007|−98.1%|

x64-Debug-WideSlocTrial の clang-cl を直列実行した各1回の経過時間。初回の基準は前回の実測を再利用。
既存依存PCMを利用し、スキャン、リンク、他の利用側は含まない。ViewNavigationだけでも前回96.526秒、今回の変更前構造で192.487秒と変動が大きい。
差分は対象を手動選択して再コンパイル。元は Impl 1474.745秒と ViewNavigation 192.487秒、分割後は Draw のみ。
Render 配下の直接 import 21本中、利用側は1本のみ検証。状態の型や宣言の変更時には分割後も共有PCMが無効になる。
6本とも同じ広いヘッダーとimportを使用。容量削減にはこれら依存の縮小が別途必要。

## 再現と確認

前回の controller-study/rest/new を保持した状態でルートから実行する。

~~~powershell
. ./out/fx-wide-env.ps1
python -B experiments/DBuildStudy/six.py before
python -B experiments/DBuildStudy/six.py after
python -B experiments/DBuildStudy/six.py test
~~~

controller-study/six 以下にソース、応答ファイル、計測JSONを出力。行範囲は前回ソース専用。
実際の ViewNavigation と6実装がコンパイル成功。llvm-nm で ViewClient の未定義参照と Draw の pushViewHistory 定義の装飾名が一致。
11関数の移動前後のソースを照合。履歴処理はテスト用に状態を整数に置換し、ガード3種、50件の追加、古い履歴の破棄とredo消去を両構造・両上限で確認。
基底化で内部レイアウトと初期化・破棄順が変わる。全利用側の再ビルド、アプリのリンクと描画、寿命の検証は未実施。
