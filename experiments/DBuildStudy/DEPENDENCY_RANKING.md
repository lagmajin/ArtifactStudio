**最終更新:** 2026-12-29

# 依存整理でPCMを減らす候補

既存の x64-Debug-WideSlocTrial のCXX.dd、実PCMサイズ、.ninja_logを静的集計し、公開ソースを確認した。実ビルドはせず、容量・被依存数・直接のインターフェース生成時間から候補を並べる。コンパイル工程時間は各objのログ内経過時間中央値の合計で、並列ビルドの壁時計時間ではない。依存数は直接importしたコンパイル単位。候補の合算は重複する下流を含む。

## 優先順位

|順位|対象|PCM|直接依存|インターフェース秒|依存整理の狙い|
|---:|---|---:|---:|---:|---|
|1|Frame.Rate|31.38 MiB|78|6.23|QString、QJsonObjectの前方宣言。5個の試作でPCM 31.38から0.06 MiB|
|2|Frame.Range|33.30 MiB|43|7.15|Qtと実装のみの標準ヘッダーを公開面から外す。Frame試作で4.30 MiB|
|3|Property.Abstract|29.65 MiB|296|7.41|Evaluator、QColor、QVariantとvector宣言を点検。値、継承、テンプレートで必要な完全型を維持|
|4|Utils.Id|28.23 MiB|222|5.70|Boost UUID実装依存とQt hash宣言の境界。試作で20.88 MiB|
|5|Image.ImageF32x4_RGBA|29.44 MiB|233|6.39|cv::MatとQImageの前方宣言可能性。QObject継承とcv値返しは公開依存として残る。試作で25.61 MiB|
|6|Image.ImageF32x4RGBAWithCache|28.47 MiB|192|7.38|画像値、Qt、cache所有型の宣言使用を精査|
|7|Frame.Position|18.67 MiB|141|4.93|QtとTime依存を宣言で必要な型に限定。単体PCM容量は前方宣言だけでは減少しない|
|8|Audio.Segment|16.22 MiB|136|3.68|Qt・QVectorの公開値と実装限定アルゴリズムを分離|
|9|Graphics.GPUcomputeContext|17.74 MiB|126|4.52|GPU実装型を境界内に隠せるか確認|
|10|Frame.Offset|7.36 MiB|2|2.02|Frame群の一括整理候補。単体の波及は小さい|
|11|Frame.Time|0.43 MiB|1|0.21|追加費用が小さくFrame一括変更に含める|
|12|Utils.String.UniString|17.28 MiB|353|3.71|QString前方宣言と未使用import整理。4モジュール試作で容量改善なし、コンパイル時間には効果|
|13|Math.Vec|32.26 MiB|75|5.97|GLM型、inline、constexpr、Qt変換が公開契約。matrix_transform include除去ではPCM不変|

Frame 5個の個別試作では、前方宣言を含むC++整理で合計91.14から28.99 MiBへ68.2%減。単一モジュールではないため、順序は同じ種類の整理効果を見込む候補順であり容量保証ではない。

## Artifactの大容量領域

|モジュール|PCM|直接依存|インターフェース秒|所見|
|---|---:|---:|---:|---|
|Artifact.Layer.Abstract|83.23 MiB|315|89.42|Qt型に加え、効果・マスク・物理・音声・rendererなど多数をimport。単純include整理より責務分割が主題|
|Artifact.Composition.Abstract|88.12 MiB|222|129.16|QObject、QImage、QJson、QVariant、各種合成・音声・レイヤー型。巨大な宣言境界|
|Artifact.Render.IRenderer|64.35 MiB|172|38.74|QtとDiligent型が境界にある。バックエンド変更を伴わない範囲の宣言整理から|
|Artifact.Effect.Abstract|37.18 MiB|281|15.06|複数のImage、Property、ROI、Audio等をimport|
|Undo.UndoManager|91.47 MiB|95|125.63|Undo値とsnapshot型の完全性、実装分割を確認|
|Artifact.Service.Project|83.99 MiB|108|131.27|project、serialization、service境界を精査|
|Artifact.Layer.Shape|84.84 MiB|72|115.49|Layer系宣言に連なる型とテンプレートが大きい|
|Artifact.Layer.Text|85.19 MiB|56|96.35|Text、shape、font、animationの型依存が集中|
|Artifact.Widgets.CompositionRenderController-Impl|272.11 MiB|21|1255.21|コントローラ実装分割で最大の短期候補。PCM依存辺自体は21と少なく、移行元本体が再構成する生成物容量を別途測定|
|Artifact.Widgets.CompositionRenderController-ViewportGeometry|124.45 MiB|17|257.08|Geometry実装をrendererやQt境界から切り出せるか確認|
|Artifact.Widgets.CompositionRenderController-RasterEffects|90.14 MiB|22|136.65|Raster処理実装を狭いAPIへ閉じられるか確認|

ProjectSerializerは36.03 MiB、直接依存は4。PCM容量は大きいが広範囲基盤ではないため後順位。高被依存のMemory.SharedPtrは436件でも3.48 MiB、Color.Floatは198件でも0.05 MiB。依存数だけでは容量効果を見誤る。

## 試算と限界

Frame実験の5モジュールは91.14 MiBから28.99 MiBとなり62.15 MiB減った。4基盤試験のId、画像、UniString、Vecは107.21 MiBから96.07 MiBとなり11.14 MiB減った。試験は別の依存周辺を使うため数値の単純外挿はできない。

両リポジトリ全体38.68 GiBに対する仮の目安は、追加でPCM平均5〜20 MiBを100モジュール分整理できた場合の0.49〜1.95 GiB。5〜20 MiBはこれまでのPCM分布から置いた仮定で、候補モジュール実測値や削減予測ではない。コンパイル時間はinterface_sを総和しない。各工程の並列度、キャッシュ、依存スキャン、インクリメンタルdirty範囲で壁時計時間が変わる。候補を1〜3件ずつ同一presetで差分ビルドして測る。

## 推奨順

1. Frame.RateとRangeの前方宣言手法を、残るCore基盤へ適用し実測。
2. Property.Abstract、Image cache、Audio.Segmentの値・継承・テンプレート境界を絞る。
3. Artifact.Layer.AbstractとComposition.Abstractの巨大なimportを、型グループ単位で小分けにする。新規PCM追加による増加も測る。
4. CompositionRenderControllerの実装ファイルを細分化し、単体変更時のPCM・object波及と壁時計時間を測る。

公開済み型、継承、inline関数、テンプレート、値メンバーが参照する完全型は機械的に除かない。各候補で参照元を一つ選び、C++インターフェースのシンボルとテスト、PCM実量、同一presetの壁時計時間をそろえて比較する。

[追加実測と優先順位の更新](DEPENDENCY_RESULTS.md) — Shapeの通常実装化で105.17 MiB削減。Property、画像キャッシュ、音声の3件は合計1.09 MiB減で、時間短縮を確認できず。
