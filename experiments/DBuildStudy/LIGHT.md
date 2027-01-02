# Controller の共有PCM軽量化

[前回の6分割](SIX.md)と同じ範囲で、宣言・実装の境界を変更した。実験用コピーのみ。

|指標|6分割|軽量版|削減率|
|---|---:|---:|---:|
|Impl PCM (bytes)|280363464|29945556|89.3%|
|対象の初回直列合計 (秒)|2064.867|314.814|84.8%|
|履歴32→33件 (秒)|32.007|8.269|74.2%|
|ViewNavigationのscale下限0.25→0.26 (秒)|67.611|60.102|11.1%|

初回は既存依存PCMを再利用して対象だけを生成。前回の初回と履歴は保存値、倍率は今回両版を再コンパイルした。
clang-cl 直列各1回、スキャン・リンクを除く。差分は編集が必要な実装単位を手動指定。
PrivateView 初回286.455秒に対し倍率変更時60.102秒であり、キャッシュや負荷の影響を分離できていない。差分の小差には再現性の保証なし。

## 構成とコスト

- Impl 4.905秒。共有する描画状態に必要なQPointF、QQuaternion、vector、chronoのみをinclude。既存の履歴コンテナを維持。
- PrivateView 286.455秒。GPUとOpenCVの具体型、Impl定義、ViewNavigationを単一の非公開実装へ移動。クラス直下の16関数を追加でクラス外定義に変更。入れ子型の関数などは非公開側に残す。
- Draw 7.979、Gpu 7.351、Layer 4.374、MaskGizmo 1.139、Cache 1.480、Frame 1.131秒。履歴更新、世代取得、矩形変換呼び出し、操作判定、履歴クリア、操作中判定に必要な引数だけ渡す。6実装は一部処理の切り出しであり、全機能を独立させてはいない。
- 共有PCMを直接読む他の20本は移植対象外。このままでは内部メンバーにアクセスできない。製品化には個別の操作APIと利用側の変更が必要。全ファイルへ非公開定義を複製した場合のコストは含まない。

## 検証と再現

前回の six/after を残したままルートで以下を実行。成果物は既存ビルドツリー内 controller-study/six/light と after/ChangedNavigation.*。

~~~powershell
. ./out/fx-wide-env.ps1
python -B experiments/DBuildStudy/light.py light
python -B experiments/DBuildStudy/light.py navigation
python -B experiments/DBuildStudy/light.py verify
~~~

6関数の定義とPrivateView側の参照をllvm-nmで照合。新PCMをimportするテストを実OBJとリンクし、32件・33件で各50回の履歴追加とredo消去、操作中128通り、マスク8通り、世代の未登録と登録済みを確認。
LayerとCacheはコンパイルとシンボル確認まで。製品リンクと描画は未検証。
