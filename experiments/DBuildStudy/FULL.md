# CompositionRenderController の全21利用側を移行した試験

[6分割版](SIX.md)から[軽量版](LIGHT.md)の方式を全利用側へ拡張。製品のソース、ビルド定義は変更していない。

## 結果

|項目|6分割版|移行版|
|---|---:|---:|
|公開モジュール＋Operations＋Drawing＋Impl の PCM 合計 MiB|640.298|401.481|
|うち Impl MiB|267.375|28.558|
|初回の直列工程合計 秒|5093.169|2105.340|
|うち移行対象 秒|3922.635|934.806|
|履歴上限 32→33 秒|32.581|8.026|
|表示倍率下限 0.25→0.26 秒|115.705|1081.906|

PCMは238.817 MiB減。共通工程は公開モジュール227.987秒（既存Ninjaログ）、OperationsとDrawingの生成・分離実装、ほか7実装の計942.547秒。
移行前は過去の6分割版2064.867秒と今回計測の20本1857.768秒。移行後は過去の軽量PCMと6実装28.359秒に今回の統合実装906.447秒を加算。前回のPrivateViewは統合実装に含まれるので重複計上していない。
初回は既存の外部依存PCMを利用した個別の実測値の和。時点、マシン負荷、キャッシュ状態は異なる。Ninja並列ビルドの経過時間、依存スキャン、リンク、外部依存の再生成は含まない。容量と時間の削減はアクセサー、依存整理、翻訳単位の統合を合わせた効果。

差分4条件は今回各1回、該当する翻訳単位を直接再コンパイル。履歴編集は独立したDrawで完結する一方、倍率の1行変更で21本分を再ビルドする。初回の節約2987.829秒はこの規模の差分が約3.1回で相殺。全体をひとまとめにする構成は日常開発には推奨しない。

## 実験の境界

- 所有クラスの非公開メンバーに実行状態を格納し、生成・破棄を関数へ隔離。21本からの直接フィールド参照は利用側別の参照返却アクセサー（合計1230個）を生成し、処理呼び出しは operations 経由にした。元の Impl のメソッド定義は内部 Runtime へ移した。利用側で impl_ のポインタ保持、null判定、引数渡しは維持。
- 21本を同一の非公開翻訳単位に集約し、完全型やGPU、OpenCVの宣言を共有PCMから除外。各アクセサーは状態をコピーしない。Runtime は依然として大きく、操作APIによる完全な責務分離には至っていない。手動管理用のコード量としては過大。
- 全対象をコンパイル。llvm-nmで抽出したコントローラーの関数定義514件の装飾名集合が一致。6ヘルパーの参照と定義を確認。直接の impl_ 矢印参照と Impl のスコープ参照が残っていないことを検査。
- light.py verify で共有PCMと対象OBJを使う履歴、操作判定、マスク、世代取得テストを再実行し両上限で合格。新しい統合OBJを含む製品リンクと動作・描画検証は未実施。シンボル照合は挙動やABI全体を保証しない。

## 再現

controller.py split、controller_rest.py rest、six.py after、light.py light と各差分の出力がある実験環境が前提。x64-Debug-WideSlocTrial の controller-study/full に生成。base、unified、nav は同一入力の成功済み結果を再利用する。

~~~powershell
. ./out/fx-wide-env.ps1
python -B experiments/DBuildStudy/full.py base
python -B experiments/DBuildStudy/full.py unified
python -B experiments/DBuildStudy/full.py nav
python -B experiments/DBuildStudy/full.py edits
python -B experiments/DBuildStudy/full.py audit
python -B experiments/DBuildStudy/light.py verify
~~~
