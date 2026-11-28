# Fog HDR Lab 評価計画

**最終更新:** 2026-11-29

## 最初のキャプチャ

### 濃霧での背景評価

既存の不透明 HDR 入力と左半分だけに描画深度がある矩形を使う。密度は基準の50倍。背景距離 0（無効）と 120 m を同じカメラ・露出で比較し、変更前後で左半分と alpha が一致すること、無効時に右の背景が入力と一致すること、120 m で背景が変わり解析参照との最大 RGB 誤差が 2e-5 以下であることを確認する。シーン色が不透明な背景の検証で、透明キャンバスへ霧を足す合成契約は別扱い。表示用 PNG は Reinhard と gamma 1/2.2。Vulkan のオフスクリーン、256×144 の単一静止画を対象とし、時間安定性と性能は未検証。

2026-11-28、Vulkan の `captures-dense` で判定基準を満たした。背景距離 120 m で背景 18,432 画素が変化し、物体と alpha の不一致は 0。無効時の背景は入力と一致。背景の RGB 最大誤差は 7.252e-8。比較画像は `output/FogHdrLab/dense-background-preview.png`。通常のアプリ描画や書き出しへの接続は未検証。

色と深度を GPU テクスチャとして入力し、高さフォグを適用した後もリニア HDR として正しい値が残ることを確認する。初回は不透明な静止シーン。環境マップの読み込み、半透明、カメラ移動、アプリの表示と書き出しは後段で検証する。

- 入力は [既存の合成素材と manifest](../../docs/worklog/artifacts/fog-atmosphere-rd-2026-11-12/manifest.json)。256×144、リニア RGB float32、alpha 1。深度は視線に沿った距離を 120 で割った値で、GPU のデバイス深度ではない。設定・カメラ・素材ハッシュは manifest に従う。静的入力に乱数は使わない。
- 同じ GPU 経路で「フォグなし」「密度 0」「既存 heightFogCS の出力」「候補」を記録する。フォグなしを入力や転送の基準、既存シェーダーを実装比較の基準とする。高さに沿う解析積分と同一の設定・式で比較できる候補には既存の `f2_height_analytic.pfm` を参照として使う。
- 測定用は表示変換前の float32。目視用は全体、明部、手前と奥の境界の等倍 crop と差分。比較内で露出・表示変換を固定し、差分の倍率を記録する。
- 全体と明部・平坦部・境界を分け、RGB の最大値、1 超の画素率、非有限値、参照差の MAE・P99・最大値を記録する。密度 0 は同一フォーマットのフォグなし出力と一致、alpha は 1 を維持、非有限値と意図しない 1 へのクリップは不合格。近景から遠景への透過率と密度増加への応答は解析参照と照合する。境界のにじみや階調の段差は目視で確認する。
- 初回は Windows の実行可能な Diligent バックエンドを一つ選び、GPU・ドライバ・コミット・フォーマット・各設定を記録する。GPU 区間と readback を別に測り、同一条件でウォームアップ後の中央値・P95、追加テクスチャ容量を記録する。数値誤差と時間の予算は基準キャプチャの精度と製品のフレーム予算から決め、候補の最終比較前に確定する。実行者が測定し、採用時にユーザーが比較画像を確認する。

## 採用の順序

### 初回 GPU 実行の入出力

入力の生成と照合はリポジトリルートから行う。

```powershell
$fixture = 'docs/worklog/artifacts/fog-atmosphere-rd-2026-11-12'
$inputs = 'output/FogHdrLab/inputs'
python experiments/FogHdrLab/prepare_inputs.py "$fixture/manifest.json" $inputs
python experiments/FogHdrLab/compare_capture.py "$inputs/source.rgba32f" "$fixture/f0_no_fog.pfm"
```

入力変換の確認結果は全 36,864 画素で RGB 誤差 0、非有限値と alpha 不一致は 0、RGB 最大値 5.0、HDR 画素率 1.42144%。生成した色バッファの SHA-256 は `473aad18b676483bef3216cc70d9e70ba5fd29d182954df80e6eb3f6a19a924a`、深度は `af5bf029beeec08c6070033a696b4e6fb127b4e1dec4fff1751111c6627e68c4`。これは入力変換の確認であり GPU 出力は未取得。

入力色は `f0_no_fog.pfm`、深度は `depth_normalized_ray_distance.pfm`。両入力と `f2_height_analytic.pfm`、`gpu_height_camera_approximation_mirror.pfm` の SHA-256 が既存 manifest と一致することを確認済み。PFM から RGB を RGBA32F に展開するとき alpha に 1 を入れ、深度は R32F としてアップロードする。PFM の行順を変換する場合は色・深度・参照画像に同じ変換を適用する。

既存シェーダーの初回キャプチャは near 0、far 120、startDistance 0、camera Y 4、ground 0、density 0.008、heightFalloff 0.08。結果をまず `gpu_height_camera_approximation_mirror.pfm` と照合し、定数や方向の配線ミスを検出する。解析解との差は別に記録する。8×8 のスレッドグループで 32×18 グループを起動し、出力は RGBA32F から行ピッチを考慮して回収する。

### 評価から製品まで

候補 `heightFogAnalyticCS.hlsl` の b0 は 48 バイト。先頭から 16 バイトごとに (1) uint32 の幅と高さ、float32 の rayLimit=120 と tanHalfVerticalFov=tan(29°)、(2) float32 の cameraHeight=4、groundHeight=0、heightFalloff=0.08、extinctionAtGround=0.008×0.7、(3) float32 の fogColor=(0.46,0.59,0.72) とゼロのパディング。入力行は上から下へ並べる。密度ゼロの比較では extinctionAtGround だけを 0 にし、出力 RGBA が入力と完全一致することを判定する。既存シェーダーの b0 は別レイアウトで、同じ定数バッファの内容を流用しない。

1. **評価用経路。** [既存の HeadlessRenderer](../../tests/Artifact/DiligentHeadlessRenderer.hpp) と [GPU クロスフェードテスト](../../tests/Artifact/ArtifactVirtualTransitionGpuCrossfadeTest.cpp) の初期化・テクスチャ作成を参考にし、ルートの構成済みビルドツリーでオフスクリーン経路を用意する。測定には同テストの表示用 QImage 読み戻しを使わず、[PostProcessPassContractTest](../../tests/Artifact/PostProcessPassContractTest.cpp) の staging texture と `MapTextureSubresource` を参考に float を直接回収する。初回の比較でテクスチャの値域と深度の契約を確定する。
2. **ライブラリ。** 比較を通った距離復元・透過率・線形色合成の契約を共有化する。半透明素材で straight / premultiplied と背景合成、カメラ移動で境界のちらつき、追加解像度で品質と性能を評価してから採用する。
3. **アプリ。** 既存の合成経路に接続し、実際のシーン深度と HDR テクスチャでプレビュー・最終出力を比較する。オフスクリーンの合格とは別に、アプリの両経路を判定する。

## 初回 GPU キャプチャ結果（2026-11-28）

既存 `x64-Debug-Agent` で `ArtifactFogHdrLab` をビルドし、RTX 4070 Ti、D3D12、DXC 1.8 で実行。実行引数はリポジトリルート、`output/FogHdrLab/inputs`、`output/FogHdrLab/captures-dxc`。比較は `compare_capture.py <RGBA32F> <参照PFM>`。全 36,864 画素で非有限値・alpha 不一致ともにゼロ。

| キャプチャ | 比較参照 | RGB MAE | RGB 最大誤差 |
|---|---|---:|---:|
| `zero.rgba32f` | フォグなし入力 | 0 | 0 |
| `legacy.rgba32f` | 既存式の mirror | 1.55e-8 | 4.77e-7 |
| `legacy.rgba32f` | 高さフォグ解析参照 | 0.02860 | 0.21613 |
| `analytic.rgba32f` | 高さフォグ解析参照 | 1.69e-8 | 4.77e-7 |

密度ゼロのファイルは入力 RGBA とバイト単位で一致。候補の最大 RGB は 4.75556。SHA-256 はゼロ密度が入力色と同じ、既存方式が `149c785e6c27b2d2e45f4ba65ce7f95dfd30325ffc695d501539043a58324082`、候補が `29bdfb9562abed21b8959ad9c2dfafd9326649cda01a88be2b4819e4ecfd662a`。

この結果は単一の不透明静止素材と単一バックエンドの数値比較。領域別・目視評価、性能、半透明、時間安定性、別解像度・別経路、製品への採用判断は未実施。

## 半透明の評価

## 局所霧・風・光の筋

最初は既存の HDR 色・深度を固定し、カメラから表面までの区間と、ワールド座標に置いた局所霧の境界を交差させる。局所霧だけ、風で密度を移動、指向性のある光を追加、の順に比較する。光は単散乱の試作とし、光源からサンプルへの遮蔽と、視線上で表面より手前にある霧の寄与を別々に検証する。

- 比較は背景にも作用する現行の高さフォグ、局所霧なし、各機能を単独で有効にした候補。区間内の一様密度は Beer–Lambert の解析解、風による密度変化と照明は同じモデルの高サンプル CPU 積分を参照にする。
- 256×144、既存のリニア HDR 色と深度、固定カメラと露出を使用する。0、0.25、0.5、0.75 秒の連続フレームを比較し、密度の模様をワールド座標で一定速度で移動させる。HDR の分布と誤差は線形データで測り、表示用 PNG は同じ Reinhard と gamma 1/2.2 を使う。
- 密度ゼロで入力一致、区間外と手前に遮蔽物がある画素では局所霧の寄与ゼロ、alpha と有限値を保持。霧領域内・境界・明部の誤差と差分画像を保存する。光は無効時に追加輝度ゼロ、光路遮蔽時は直接散乱ゼロを確認する。数値許容差とサンプル予算は参照への収束を確認した後、GPU 候補の比較前に固定する。
- 初回はオフスクリーン。GPU 時間と readback を別計測し、プレビューと書き出しはそれぞれ実アプリで確認する。半透明や 2D を含むシーンへの接続は、色と深度を同じ面から渡せる位置で別途評価する。

2026-11-28、Vulkan で局所霧、風の2時刻、光の筋、光を半分遮る場合を取得。固定の遮蔽判定を 1×2 の R32_FLOAT 光源深度テクスチャへ置き換え、全5ケースで置換前とバイト一致。遮蔽により148画素で直接光が減少し、霧だけの結果より暗い画素はなかった。遮蔽ありの CPU 128 サンプル参照に対する最大 RGB 誤差は 4.197e-5、alpha 不一致と非有限値は0件。キャプチャは `output/FogHdrLab/captures-shadow-map`。既存シーンが生成するシャドウマップ、サンプル数の収束、時間安定性、性能、製品への接続は未検証。

風だけを動かした 0〜0.75 秒の4フレームで、CPU の 128/256 サンプルを 512 サンプル参照と比較した。全フレームの最大 RGB 誤差は 128 で 0.008199、256 で 0.004172。隣接フレーム間での参照残差の最大変化はそれぞれ 0.001858、0.000974。生データは `output/FogHdrLab/shadow-convergence`。カメラ・遮蔽物は固定で、動く影の安定性やサンプル増による GPU コストは未検証。

製品側と同じビルド時埋め込みの局所霧シェーダーをラボから Vulkan で実行し、`local-device-depth`、`device-depth-beam`、`device-depth-shadow` の3ケースがファイル読み込み版とバイト単位で一致した。出力は `output/FogHdrLab/captures-local-embedded`。通常のコンポジションからの呼び出しは別途検証する。

局所霧の製品レンダラー API（`prepareLocalFog` / `applyLocalFog`）を Vulkan のラボから呼び、描画したカメラ深度と製品シャドウマップを入力した。出力 `output/FogHdrLab/captures-local-renderer-api/shared-local-pass-shadow.rgba32f` は同じ実行のラボ直接呼び出し `device-depth-shadow.rgba32f` とバイト単位で一致。通常のプレビュー・書き出しのフレームから設定を渡す経路には未接続。

## 半透明の実行手順と結果

`prepare_inputs.py` に `--alpha-pair` を付け、同じ HDR 色と深度から、画面の左から右へ alpha が 0〜1 に変わる二種類の素材を作る。片方は straight RGB、もう片方は RGB に alpha を掛けた premultiplied。候補シェーダーの定数バッファの末尾は uint32 の premultiplied フラグを使う。

キャプチャ後に `compare_alpha.py <入力straight> <出力straight> <出力premultiplied>` で、暗い背景と HDR 背景への合成を比較する。alpha の変化と完全透明画素の premultiplied RGB 漏れは 0 件を要求する。合成後の最大 RGB 差は今回の入力値域（最大 5）に対して float32 の丸めを数回分見込み、各領域で 2e-6 以下を暫定基準とする。差があれば色表現とキャプチャ条件を確認し、領域の目視評価も行う。

このケースは単一深度の面を背景へ合成したときの色表現を検証する。フォグそのものを背景側にも描画するケースや、異なる深度を持つ半透明レイヤーの重なりは別の評価とする。

2026-11-28 に RTX 4070 Ti、Vulkan 1.4.341、ドライバ 98.352.0、DXC 1.10 で取得。完全透明 9,360、半透明 18,288、不透明 9,216 画素。両背景で半透明の最大 RGB 差は 2.459e-7、残りの領域では 0。alpha 不一致と透明画素の premultiplied RGB 漏れはともに 0 件で、数値基準を満たした。

キャプチャは `output/FogHdrLab/captures-alpha`、表示用比較は `output/FogHdrLab/alpha-comparison.png`（Reinhard、gamma 1/2.2、等倍データを最近傍で2倍表示）。SHA-256 は straight が `4124211ff0cc199ca30ebd44ed13e3209cb72e8dd27f5b8232db61a0c484c687`、premultiplied が `202263f6561b6f99279ecb5f4370f533c570ac6df329a5f8b6ac042cf0494628`。

同じ Vulkan 実行の不透明ケースも解析参照と照合した。RGB MAE は 1.699e-8、最大誤差は 4.768e-7、密度ゼロは入力とバイト一致。不透明ケースは先行 D3D12 実行と同程度の精度だが、キャプチャのバイト列は異なる。現在の共有構成では `D3D12_SUPPORTED=FALSE` のため、半透明の D3D12 評価は未実施。D3D12 を明示した起動はデバイス初期化で終了した。

## カメラの上下移動

`prepare_camera_sweep.py output/FogHdrLab/camera-inputs` で、同じワールドシーンを高さ 2〜4 m、0.25 m 刻みの 9 フレームで再投影する。カメラは水平を維持し、各フレームで 256×144 の色・深度と解析参照を生成する。ホストの第4引数に各フレームのカメラ高さを渡し、`compare_capture.py` で対応する参照と照合する。評価するのは、シーン内容の変化を含む各フレームでの参照からの残差。照明や遮蔽が変わる場合、時間フィルター、実アプリでのちらつきは別途評価する。

2026-11-28 の Vulkan 実行では全 9 フレームで非有限値・alpha 不一致ともに 0。フレームごとの RGB MAE の最大は 2.131e-8、全フレームを通した最大 RGB 誤差は 3.279e-7。出力とフレームごとのハッシュ・測定値は `output/FogHdrLab/camera-captures`、表示用 GIF は `output/FogHdrLab/camera-lift.gif`。このケースは半透明の重なりを含まない。

## 異なる深度の半透明面の重なり

### 製品へ移す最初の単位

深度復元の事前診断では、256×144 の既存視線距離から FOV 58° の画素ごとの視線を用いて view Z を求め、near 0.1 m、far 120 m の透視投影深度を float32 に丸めた。倍精度で逆変換した視線距離の絶対誤差は、通常深度で P99 3.671 mm・最大 4.136 mm、逆深度で P99 1.453 µm・最大 2.396 µm。これは深度値の量子化だけの診断で、実シェーダーの演算精度、深度形式、行列、背景クリア値の確認は別途必要。

1. 高さ密度の積分と HDR 色合成の関数を先に共通化する。入力は世界座標での視線両端の高さ、視線距離、消散係数、色と alpha の表現。評価用の正規化距離、水平カメラ前提、ファイル読み戻しは呼び出し側に置く。既存の静止・半透明・カメラ移動キャプチャを回帰参照にする。
2. 不透明 3D の候補経路は [Render Queue の Beauty Motion Blur 直前](../../Artifact/src/Render/ArtifactRenderQueueService.cpp#L8219)。ここで色と live depth に同時アクセスできる。ただし [live depth は現在の DSV の SRV](../../Artifact/src/Render/ArtifactIRenderer.cpp#L6021) で、評価素材の距離ではない。投影から距離と高さを復元する契約を決め、背景の深度クリア値、カメラ投影、既存ターゲットとの読み書きの競合を確認してからオフスクリーンで接続する。Render Queue の確認結果をプレビューの証明には使わない。
3. 半透明は各面の深度を保持している経路で評価を行う。一枚の合成済み深度では後ろの面を復元できないため、単一の合成後パスを半透明対応として扱わない。既存の Atmospheric Depth エフェクトとは別の契約にする。

### アプリの呼び出し位置の確認

HDR の実レンダラー検証では `initializeHeadless()` が作る既定の色ターゲットをそのまま使わない。色は `RenderConfig::MainRTVFormat` の RGBA8 sRGB で、フォグの前に明部が量子化・クリップされるため。最初の検証では外部の float RTV と対応する D32 DSV を同じ 3D 描画にセットする。[メッシュ描画](../../Artifact/src/Render/ArtifactIRenderer.cpp#L3052) は実際の色ビューの形式を MeshRenderer に渡すため、その経路を候補とする。フォグ前のカラーで 1 超を確認してから、同じ深度と対になるカメラでフォグを実行する。RGBA8 を後から float に変換した出力を HDR の証拠にはしない。

プレビューの [SSGI 適用ブロック](../../Artifact/src/Widgets/Render/ArtifactCompositionRenderController.cpp#L46681) と書き出しの [Beauty Motion Blur ブロック](../../Artifact/src/Render/ArtifactRenderQueueService.cpp#L8219) は、既存の DSV の SRV と別の出力 UAV を使える接続例。どちらも合成済みの色に作用するため、任意のレイヤー構成には適用できない。最初の製品検証は単一の不透明 3D 描画に限定し、同じ描画で書いた色・深度・カメラを渡す。GPU パスには色と同じサイズの別出力を渡し、描画先を解除してから実行する。半透明または 2D を含む経路で使うには、対応する面の色と深度を確保する位置まで接続を戻す。

2026-11-28、Render Queue の Beauty PNG 経路で `BeautyPngAppliesLocalFog` を Vulkan 実行。単一の不透明 3D キューブと、画面方向を覆うローカルフォグ設定で、OFF/ON の PNG を出力した。ON では物体画素が青く変わり、四隅の背景画素も変化し、alpha は維持された。画像は `output/FogHdrLab/export-final/captures/render_queue_local_fog_on_0001.png`（OFF は `render_queue_local_fog_off_0001.png`）。これは書き出し経路の実描画確認で、物体の奥行き勾配、別レイヤー構成、半透明、アニメーションは未評価。

### Composition Viewport の実表示

評価対象は本番 `CompositionRenderController` の GPU 合成・表示経路。単一不透明 3D モデルで、遠近投影 (`FrontTop`) と正投影 (`Front`) の霧 OFF/ON を同じコントローラー・GPU デバイス上で比較する。製品の float 中間面とシーン深度を使い、Presented Frame の PNG を取得する。受け入れ条件は、各投影で OFF/ON が異なること、青い霧色がモデル中央を青側へ動かすこと（中央の blue > red）、モデル中央の alpha が維持されること。表示キャプチャの統計は PNG の8-bitコード値として扱い、HDR float の物理値や線形色の証明には使わない。全体とモデル中央を同条件で目視し、背景透明度と色の向きを確認する。時間安定性、性能、D3D12との比較は未評価とする。

2026-11-28、`CompositionControllerAppliesLocalFog` を Windows の native QPA と Vulkan で実行。テストの viewport は 320×240 logical、Presented Frame は device pixel ratio 1.25 の 400×300 PNG。入力は `tests/models/light_composition_icosphere.obj`、fog bounds はモデル中心 ±240、tint は logical RGB `(0.12, 0.65, 0.95)`、density `0.015`、wind `0`。カメラ準備を `setLocalFogCamera` に一般化し、正投影では逆 view-projection から各画素の near-plane ray origin を復元する。既存の `setViewportOrientation(FrontTop)` と `Front` API を使い、同じ Composition Render Controller で遠近・正投影を続けて評価した。Composition の HDR image surface はリポジトリ契約どおり BGRA 値順であるため、fog tint も BGRA として渡す。

テストは合格。遠近投影の霧なし／あり中央は `(214, 133, 127, 255)` / `(98, 209, 251, 255)`、RGB が変化した画素は 37,958 / 120,000、RGB 平均絶対差は 32.784。正投影は `(217, 135, 128, 255)` / `(99, 208, 254, 255)`、48,332 / 120,000 画素、平均絶対差は 41.837。両方で中央の blue > red、中央 alpha 維持、背景の隅 `(0, 0, 0, 0)` を確認した。画像は `output/FogHdrLab/preview-dual-projection/composition_local_fog_off.png` / `composition_local_fog_on.png` と `composition_orthographic_local_fog_off.png` / `composition_orthographic_local_fog_on.png`。この fixture は20面の低ポリ球であり、密度 `0.015` では物体全体が強く青に寄る。画面内の距離勾配を読み取る品質、半透明・複数モデル、動き、フレーム安定性、GPU時間・メモリ、D3D12、実ユーザー操作による調整は未評価。

#### 2026-11-28 目視レビューと次の比較

上記の既存 PNG を開いて確認したところ、OFF はほぼ均一な赤みのある八角形、ON はほぼ均一な水色の八角形で、奥行き方向の霧としては読めない。これは画素差が大きいことだけでは視覚品質を示さない例であり、現状画像はフォグの見た目の合格証拠にしない。

原因候補をコードで確認した。テストの `setCurrentScale(60, 60)` は X/Y のみを設定し、Z は既定値 1 のままだったため、直径約 3.24 unit の薄い球になっていた。`transform.scale.z` は `getProperty` の animation channel として解決されるが、`setLayerPropertyValue` はこの transform channel を更新しない。fog fixture は既存の3軸 API `setScale(RationalTime(0, 24), 60, 60, 60)` で深さを設定する。fog の箱はモデル中心から Z 方向へ ±240 unit、カメラは中心の +500 unit 側にある。現行式は `T = exp(-density * rayLengthInsideBox)` で、代表長 240 unit の場合、密度 `0.015` は `T ≈ 0.027`、密度 `0.003` は `T ≈ 0.487` となる。これは単純化した代表光路の計算であり、各画素の実際の光路長や画質を示す測定値ではない。

2026-11-29、Z scale 60 の fixture を使い、同じ視点・ライト・volume で density `0.001` と stress 値 `0.015` を含む perspective / orthographic の OFF・moderate・dense 6枚を取得した。統合後のソースから作ったバイナリで最初に実行したとき、fog 適用が失敗し、dense と moderate の出力が一致してテストが落ちた。原因は HDR layer target が UAV bind flag なしで作られ、fog compute pass の出力ビューが null だったこと。`hdrLayerRaster` が有効なときだけ `RenderPipeline.Layer` に UAV を追加した後、Vulkan の `CompositionControllerAppliesLocalFog` が合格した。BGRA の channel 契約は維持した。

修正後の PNG を目視すると moderate は両投影でモデル面を見分けられ、dense は青寄りの fog が強く形状情報が減る。8-bit PNG 上の不透明画素 RGB 平均絶対差（コード値）は OFF→moderate / OFF→dense で perspective `20.061 / 54.016`、orthographic `13.674 / 36.125`。perspective 中央 RGBA は `(156,123,122,255)` → `(177,152,162,255)` → `(105,206,244,255)`、orthographic は `(216,134,128,255)` → `(241,161,162,255)` → `(129,204,240,255)`。密度間の不透明画素 RGB 平均絶対差は perspective `45.179`、orthographic `32.015`。OFF との差分で alpha 最大差は1コード値、透明背景 RGBA の不一致は0画素。画像は `output/FogHdrLab/preview-dual-projection/composition_local_fog_{off,moderate,on}.png` と `composition_orthographic_local_fog_{off,moderate,on}.png`。これらは8-bit Presented Frame の表示確認で、HDR float の物理値を証明しない。現状は単一低ポリ球での見え方確認であり、自然な密度調整、複雑な実シーン、箱境界の連続性、動き、フレーム安定性、GPU 時間・メモリ、D3D12 は未評価。

### 製品と同じ形式の深度ビューを使った検証

シーン照明用の局所霧では、光源の投影範囲内でシャドウマップに遮られない区間だけ直接光を加える。同じ光源で遮蔽物の有無を比較し、遮られる区間で輝度が落ち、投影範囲外では照明を無効にした結果と一致することを確認する。既存の固定ビームは同じ入力で変更前のキャプチャとの一致を確認する。

2026-11-28 に Vulkan のオフスクリーン検証で、照明なしに比べ 1,222 画素が明るくなり、遮蔽物により 268 画素の直接光が減った。明るさの順序、alpha、投影範囲外の RGB に不一致はなかった。既存の固定ビームの出力も変更前と SHA-256 が一致した。生データは `output/FogHdrLab/captures-scene-light`。比較画像は `python experiments/FogHdrLab/review_scene_light.py output/FogHdrLab/captures-scene-light output/FogHdrLab/scene-light-comparison.png` で再生成できる。PNG の SHA-256 は `28093f01ba28413ca71b1db5bff0b31cf49b02f82f72e3654db9472b312fab03`。製品のプレビューと書き出しでの一致、アニメーション時の安定性、フレーム時間は未検証。

プレビューへの接続後は、透明画素を含むプリマルチプライド RGBA 入力で、プレビュー用ストレート BGRA の RGB を alpha で再度乗算して元の順序に戻す。各画素の RGB 最大誤差を 5e-6 以下、alpha の不一致は 0、変換後にも RGB が 1 を超える画素があることを要求する。風速ゼロで光源の投影外を比較するときは、閉形式と積分の演算順差を見込み 5e-5 以下を要求する。更新後のシェーダーは DXIL と Vulkan 1.1 SPIR-V にコンパイルでき、SPIR-V は `spirv-val` を通過した。追加した画像評価を実行するにはラボを再ビルドし、`premultiplied.rgba32f` を含む入力で全キャプチャを再取得する。更新後の Vulkan 描画では、静止時の投影外最大誤差が 2.623e-5、RGB 往復最大誤差が 1.034e-7、alpha 不一致が 0 件、変換後の HDR 画素が 264 で、各基準を満たした。生データは `output/FogHdrLab/captures-scene-light-early`。

2026-11-28 に Vulkan で `ArtifactFogHdrLab` をビルド・実行。製品のオフスクリーンターゲットと同じ D32_FLOAT の DSV を GPU でクリアし、R32_FLOAT の SRV を `Artifact/shaders/Compute/HeightFogDeviceDepthCS.hlsl` へ渡した。forward-Z、near 0.1、far 120、FOV 58°、カメラ高さ 4。背景深度 1 の出力は HDR 入力とバイト一致。view Z 12 m の平面に対応する深度では、CPU の倍精度解析参照との差は RGB MAE 1.234e-7、最大 2.384e-6。非有限値・alpha 不一致は 0 件。結果は `output/FogHdrLab/captures-device-depth`。

続けて、深度専用のパイプラインで左半分に view Z 12 m 相当の矩形をラスタライズし、右半分はクリア値のままにした。最初の Vulkan キャプチャでは全144行で左半分が平面の定数深度ケースに、右半分が背景クリアケースにバイト単位で一致した。この段階では頂点シェーダーがクリップ座標を直接出力した。

次に、`ArtifactCameraLayer::projectionMatrix` と同じ Qt の透視投影と Y 反転を使い、ワールド座標の矩形を描画した。逆行列には、その描画に使用した view-projection をそのまま使う。Vulkan の `output/FogHdrLab/captures-qt-camera/device-depth-raster.rgba32f` を、クリア領域を含む倍精度の解析参照 `output/FogHdrLab/qt-camera-raster-reference.pfm` と比較し、RGB MAE 3.295e-8、最大 9.537e-7、非有限値・alpha 不一致 0。製品のカメラオブジェクトや描画サービスを通した検証、プレビューと書き出しへの組み込みは未実施。

続けて製品と同じ `ArtifactCore::MeshRenderer` で、カメラ前方 12 m の発光三角形を RGBA32_FLOAT と D32_FLOAT に描画し、その色と深度を共有フォグパスに渡した。Vulkan の `output/FogHdrLab/captures-mesh` では、メッシュ 5,590 画素すべてでフォグ前後の色に差があり、背景 31,274 画素の不一致は 0。最大 RGB は 4.8434 から 4.6657 に変化し、alpha 不一致と非有限値はともに 0。ラボからの MeshRenderer 直接呼び出しであり、製品のカメラオブジェクトや描画サービスはまだ通していない。

`ArtifactRender` をビルドし、同じ Vulkan デバイスとコンテキスト上で `ArtifactIRenderer::prepareHeightFog` と `applyHeightFog` を呼び出した。 `output/FogHdrLab/captures-renderer-api` の `renderer-mesh-fogged.rgba32f` は、同じ発光メッシュの色とラスタライズ深度を共有 GPU パスへ直接渡した `mesh-fogged.rgba32f` とバイト単位で一致した。通常のプレビューと書き出しからは未接続。

2026-11-28、Vulkan。入力は半透明ペアと同じ HDR 色・alpha を2面で共有し、深度を 12/120 と 48/120 に固定した。各面を個別に GPU でフォグ処理した後、手前の面を奥の面に linear RGB の source-over で合成。比較する単一深度方式では両面に手前の深度を使う。フォグが RGB に対するアフィン変換で alpha を保存するこのケースでは、これは合成済みの面に手前の深度で一度フォグをかける場合と同等。

2面を別々の深度で処理したとき、straight と premultiplied から得た合成結果の最大差は 3.505e-7。手前の深度だけで処理した場合との差は、半透明の18,288画素で画素ごとの最大 RGB 差を平均して 0.01039、最大 0.19491。キャプチャは `output/FogHdrLab/layers-capture`、比較画像は `output/FogHdrLab/layered-fog-comparison.png`。これはオフスクリーンのシェーダーと合成モデルの評価で、実アプリのレイヤー合成順は未検証。
