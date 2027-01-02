# CompositionRenderController の非公開実装7分割

[全21本の一括版](FULL.md)を基準にした実験用コピー。Artifact 本体は未変更。

|指標|元の6分割版|軽量PCM＋一括版|軽量PCM＋7分割版|
|---|---:|---:|---:|
|全PCM MiB|640.30|401.48|401.48|
|Impl PCM MiB|267.38|28.56|28.56|
|初回直列換算 秒|5093.169|2105.340|2753.591|
|履歴32→33 秒|32.581|8.026|7.636|
|表示倍率下限0.25→0.26 秒|115.705|1081.906|96.190|

非公開実装は906.447秒から1554.698秒へ増加。単体OBJ 21,486,532 bytes に対して7個で35,967,227 bytes。PCM追加なしでも型定義の再解析とオブジェクト出力が増えた。
一括版に対する初回の増加648.251秒に対し、倍率編集で985.716秒節約。今回の値ならこの編集1回で逆転する。履歴のみの変更ならどちらも同じ独立した Draw を再コンパイルするため、差を構造上の改善とは扱わない。

## 構成

|実装|元のソース群|所要秒|
|---|---|---:|
|Navigation|ViewNavigation, ViewportSettings|65.845|
|Lifecycle|本体、CompositionBinding, Diagnostics、状態所有と共通処理|269.415|
|Gpu|GpuPasses, GpuPresentation, GpuResources|128.497|
|Frame|FrameExecution, Overlays|373.668|
|Input|Interaction, MouseMove, MousePress, MouseRelease|325.317|
|Paths|PathEditing, MotionPath, PaintEditing, RigEditing|201.388|
|Editing|LayerEditing, TextEditing, Tracking|190.568|

既存の6状態に加え、Runtime の残りのフィールドを機器・ツール、パイプライン、表示設定、ジェスチャー、ビューポート、プレビューキャッシュ、編集、表示・スケジュールの8状態クラスに移動。初期化と破棄の順序を保つため連続した宣言を非仮想基底にまとめた。所有はLifecycleに限定し、フレーム公開処理は所有側の関数から状態を取得する。

7組に同一の非公開型定義を生成し、extern "C++" で型とメンバー定義を同じリンケージに統一した。共有PCMには追加しない。各組は依然として全状態のレイアウトを見る。状態型や共通宣言の変更では7組とも再コンパイル対象。責務ごとに完全に依存を切り離した構造ではない。

## 計測条件と確認

clang-cl、x64-Debug-WideSlocTrial。最終構成の7組および差分を各1回直列に実測。初回合計は共通1170.534秒と共有PCM・既存6ヘルパー28.359秒を前回記録から加算。比較対象2版は前回の結果。外部依存の再構築、スキャン、リンク、並列実行は含まない。差分は該当する実装だけを直接再コンパイルした。
状態境界調整前の試行では非公開実装1163.159秒、全体2362.052秒、倍率62.429秒、履歴7.413秒。実行ごとの負荷差を含み、小差は断定できない。

llvm-nm によるコントローラー関数定義514件の集合が一致し、7組をまとめて照合した外部への未解決参照に追加なし。7 OBJのみを対象にした重複定義検査では重複エラーなし。依存ライブラリを渡さない診断リンクは未定義シンボル1904件で失敗。製品全体のリンク、起動や描画は未確認。light.py verify は履歴の両上限、マスク判定、操作中判定、世代取得で合格。このテストでリンクするのは共有PCMと既存ヘルパーであり、非公開7組の動作までは検証しない。

## 再現

前回の full/new/Unified.cpp と各PCM・ヘルパーを保持した環境で実行。ソース生成は前回版との完全一致を前提とする。生成物は controller-study/full/roles 以下。roles は同一入力で成功済みの7組を再利用する。delta は差分2件のみ再実行。

~~~powershell
. ./out/fx-wide-env.ps1
python -B experiments/DBuildStudy/roles.py roles
python -B experiments/DBuildStudy/roles.py checkroles
python -B experiments/DBuildStudy/light.py verify
~~~
