[共通 GPU API と拡張の設計](COMMON_API.md)

# DTextGpuLab

[第7段階　Bindless・Render Graph・GPUタイムスタンプ比較](GRAPH_BENCHMARK.md)


[第6段階　グラフィックス描画・Diligent比較・Agility SDKとVulkan拡張の設定](GRAPHICS.md)


Windows x64 の単独実験。D の BetterC とネイティブ DX12 / Vulkan で、同じ文字アトラスを 960×540 の不透明な背景に合成する。Diligent、Qt、CMake、C++ のビルドは不要。Metal は未実装。

## 再現

x64 の Visual Studio Developer PowerShell でルートから実行。Windows SDK、Vulkan SDK（VULKAN_SDK）、lld-link、LDC 1.43、Python と numpy が必要。既存アトラスの取り込みには opencv-python、代替入力には Pillow と游ゴシック、動画には imageio-ffmpeg と opencv-python を使う。

    python experiments/DTextGpuLab/run.py --video

output/fast-text-core に ArtifactCore で作った atlas.png と glyphs.txt があれば使う。なければ Pillow で同じ文字列の代替入力を作る。フォントの形や配置は異なる。テスト対象は固定12文字で、入力はローカルの信頼できるものに限る。output/d-gpu に実行ファイル、シェーダー、入力、90枚の RGBA8 生データ3本（合計約534MiB）、任意の動画を生成する。--rebuild は全てを作り直す。SDKやコンパイラを変更したときに使う。

- scene.d が文字位置、角度、色を更新。各 GPU と CPU は同じ変換済み整数を使う。main.d が実行を制御する。
- composite.hlsl は DXIL と SPIR-V に変換。シェーダー変更だけなら D の再ビルドは不要。dx.d または vk.d の変更は該当バックエンドだけを再ビルドする。
- DX12 は1個のルート UAV とアップロード、デフォルト、読み戻し用の3バッファ。フェンスを毎回待つ。Vulkan は最初の物理デバイスでホスト可視かつコヒーレントなストレージバッファを使用し、毎回キュー完了を待つ。いずれも1プロセス1デバイス、1フレームずつ同期する比較用実装。
- API 宣言は必要最小限の手書き。DX12 の COM スロットは継承分を含め Windows SDK 10.0.26100.0 x64 に合わせた。SDK の条件付き宣言を二重に数えない。製品化には生成バインディング、デバイス選択・喪失対応、非同期化、ライフタイムの管理が必要。エラー時はプロセス終了で回収する。外部シェーダーや任意のアトラスを読み込む用途は想定しない。

## 評価

[EVALUATION_PLAN.md](EVALUATION_PLAN.md) に対し2026-12-29に手元のWindowsで実行。ArtifactCore のアトラスを使い、CPU、DX12、Vulkan の各186,624,000バイトの SHA-256 はいずれも 7D08819BCA24B2D11A4B3BBBFAED6C1F0A0A8BA4C73B5BA96294614D3681F353。全90枚で差0、両端は背景のみ、全画素α255。整数の被覆率と表示用RGBの補間を検証する。リニアライト合成や製品の色管理を検証するものではない。等倍の輪郭と登場・波・退場の抽出フレームを確認した。主観的な時間安定性の全編レビューは未実施。

本体ビルド並行時の一例。DコンパイルはDX12 156ms、Vulkan 134ms、リンク65/61ms。90枚の起動・初期化・転送・同期・ファイル出力込みは CPU 609ms、DX12 1950ms、Vulkan 1495ms。平均6.8/21.7/16.6ms。各バッファは2,278,400バイト、DX12 合計約6.52MiB、Vulkan 約2.17MiB（要求サイズのみ）。目安内だがGPUがCPUより遅い。GPU単独の処理時間や常駐量、製品の再生速度は未測定。

## Diligent 置換候補の独立試験

    python experiments/DTextGpuLab/run.py --layers

compute.d の入力・出力サイズと 8×8 スレッドの dispatch 設定を DX12 / Vulkan で共有する。文字モジュールをリンクしない。layers.d は RGBA8 の線形・乗算済み色を受け、layers.hlsl で整数 source-over を行う。表示用 RGB の文字デモとは色契約が異なる。入力寸法は最大1920×1080、前景と背景は同寸法、移動量は整数。1プロセス1サイズ。

入力はリトルエンディアン uint32 の幅・高さ・パス数、その後パスごとに int32 の X/Y オフセット、初回だけ背景、毎回前景。画像は上から順に RGBA8、行パディングなし。出力は各段階の RGBA8 を連結。2回目以降は前の出力領域をそのままGPUで参照する。テストのため全段階を読み戻し、入力バッファには初期背景を含む領域を毎回コピーする。転送削減や非同期実行の最適化は未実施。

test_layers.py は固定シードと独立の倍精度参照を使う。1×1、17×9、960×540、1920×1080、各8パスで2 API計64枚が全チャンネル一致。不正なヘッダー、寸法、入力不足、乗算済み条件違反の計8件を拒否。文字デモの90枚比較も別に行う。生成物は output/d-gpu 内で上書きされる。

本体の切替前に必要な比較は、製品の浮動小数点・HDR・色管理、既存Diligent経路との実フレーム比較、非同期キューとリソース寿命、デバイス喪失、表示、メモリと実時間の計測。現在の対象は計算パイプラインのみ。製品ターゲットやサブモジュールには接続していない。

## 第4段階　実テクスチャ、非同期投入、シェーダー管理

2026-12-29。Windows x64 の Community Developer PowerShell から次を実行する。Vulkan SDK の Khronos validation layer と SPIR-V Tools も必要。既存デモの入力ファイル、Qt、Diligent、C++ の再ビルドは不要。

    python experiments/DTextGpuLab/test_async.py

- texturequeue.d は3枠の Ring と2本の ShaderCache を実装する。単一スレッド、単一デバイス、1キュー用。start → acquire → resize → submit → collect → close → clear → stop の順に使う。回収前のパイプライン破棄は禁止。ハンドルを所有する構造体はコピーしない。
- texdx.d は R32_UINT の Texture2D、UAV、256バイト境界の読み戻し、コマンドアロケーターとリストを枠ごとに所有する。キューのフェンス値を使い、回収時にポーリングする。
- texvk.d は R32_UINT の VkImage、ビュー、ストレージイメージ用記述子、ホストコヒーレントな読み戻しバッファ、コマンドプール・バッファとフェンスを枠ごとに所有する。計算書き込みから転送読み取り、転送書き込みからホスト読み取りへバリアを入れる。
- 同じ寸法では再確保しない。未回収があればリサイズと終了を拒否する。満杯なら submit は0、成功なら非ゼロのチケットを返す。collect は指定した枠の完了を待ち、行パディングを除いた画素を呼び出し元に返す。失敗時はテストプロセスを終了する。デバイス喪失からの復旧は未実装。
- HLSL から DXIL / SPIR-V への変換はテスト起動時に外部 DXC で行う。D はバイナリの簡易ヘッダー検査と内容比較、パイプライン生成・再利用・解放を担当する。固定レイアウト専用で各バイナリは256KiB未満、信頼できる入力を想定する。ディスクからの読み込みは acquire ごとに行うため、本番の描画ループでは取得済みハンドルを使う。永続キャッシュとホットリロードは未実装。

### 実測と適用範囲

各APIで1×1、257×131、1920×1080を12枚ずつ。3件ずつ投入して2番、1番、3番の順に回収し、全72枚がCPUの座標・フレーム番号・反転フラグから求めた値に完全一致した。各APIのテクスチャ生成9件、パイプライン生成2件、キャッシュヒット36件。満杯、回収中のサイズ変更と終了、短い出力領域、二重回収、不正ヘッダーも検査する。結果ログは output/d-gpu/async/dx.log と vk.log。既存の文字・レイヤー試験は run.py と run.py --layers で別途実施する。

未回収数はGPUの並列実行数を示さない。毎回読み戻す整合性テストで、表示・速度向上・HDR・複数キュー・実アプリへの適合は未検証。本体の既存経路は変更しない。

## 第5段階　RGBA16F / RGBA32F と GPU 内の4パス合成

Community Developer PowerShell から実行。Vulkan SDK、NumPy、LDC、lld-link は上記と同じ。約810MBの最終結果を output/d-gpu/hdr に書き出す。

    python experiments/DTextGpuLab/test_hdr.py

hdrtest.d が3枠を使い、各解像度で2回ずつ投入する。hdr.hlsl の初期化に続いて、座標と時刻から生成した前景を線形・乗算済み source-over で3回合成する。同じ画素だけを読むため1面を更新できる。DX12 の UAV バリアと Vulkan の compute 間のメモリバリアで順序を保証し、中間の3面はCPUに戻さない。近傍を読むフィルタには別の入出力面が必要。外部映像の取り込みと表示はこの試験に含めない。

hdrpool.d は同一形式・寸法・配置条件に限定した3枠のプール。DX12 は GetResourceAllocationInfo と CreatePlacedResource、Vulkan は画像のメモリ要件を取得して VkDeviceMemory の各オフセットにバインドする。読み戻し用バッファはプール外。完了待ち後に中央の1枚を破棄して再作成し、同一の割当とオフセットを再使用できること、満杯・二重返却・使用中の解放を拒否することを確認する。呼び出し元がフェンス完了を確認してから返却する。失敗時は検証プロセスを終了する。

### 結果

2026-12-29、1×1、257×131、1920×1080。両APIで各形式18枚、各構成12,643,608画素。16Fは明示丸めも別に実行し、計108枚を比較した。フルHDのデバイス画像用確保量は両APIで3枚分が16F 50.625 MiB、32F 101.25 MiB。3枚を個別に確保する場合の3回に対し、プールのデバイスメモリ確保は1回。リソース作成や読み戻しの割当は別。実行時間の改善は未測定。

verify_hdr.py の CPU 参照はパスごとの保存で再量子化する。32Fは二進で表せるテスト入力で差0。16Fの初回比較では最近接・偶数丸めと一致せず、この環境では両APIともゼロ方向への丸めと完全一致した。最大絶対差は32F比0.00244140625。有限で半精度範囲内の試験値に限り、シェーダーで最近接・偶数丸めを明示した別構成ではCPUの最近接参照に完全一致し、32F比0.001708984375。標準格納の丸めを他のGPUにも仮定しない。異なる挙動は比較失敗として検出する。16Fの演算自体はfloat32。

既存の test_async.py、run.py、run.py --layers も再試験済み。製品側の切替なし。

[一時画像の共有とパス別GPU時間](ALIAS_BENCHMARK.md)

[4K HDR 合成と非同期 Compute](ASYNC_HDR.md)

[Graphics と Compute の並行投入、フレーム間並列化、4K HDR 融合](MIXED_HDR.md)

[Render Graph からの色処理シェーダー自動融合](FUSION.md)

[動的パラメータとシェーダーキャッシュ](LIVE_SHADER.md)

[PSO 永続化、世代管理、定数リングとブレンド融合](RING_BLEND.md)

[複数テクスチャの4K HDR合成](LAYER_TEXTURES.md)

[動的レイヤーと差分描画](ANIMATION.md)

[100層のタイル差分合成と部分再コンパイル](TILES.md)

[GPU間接実行と三重バッファ](STREAM.md)

[4K素材100枚の常駐管理と描画方式の選択](ADAPTIVE.md)

[専用コピーキューと疎な4K画像](PAGED.md)

[GPUのページ要求とMipの予算管理](FEEDBACK.md)

[8K HDR・500枚の非同期フィードバックとスクラブ](SCRUB.md)

[専用コピーキューとスクラブ後の詳細復帰](PREDICT.md)

[転送と描画の並列化・世代付きページ管理](CONCURRENT.md)

[同一画質・毎フレーム同期の比較とGPUページ管理](PULSE.md)

## Release 版の 100 レイヤー再生

D バックエンドを有効にした Windows DX12 版で、リポジトリのルートから実行する。
出力ディレクトリは毎回新しい名前にする。

```powershell
python experiments/DTextGpuLab/product_playback.py V:/artifact-build/x64-Release-WideSloc/bin/Release/Artifact.exe output/d-gpu/window-run-01 --fps 60
```

1920×1080 のコンポジションで 32×32 の単色レイヤー 100 枚を動かし、約 8 秒間測る。
product-playback.json の observedFps はアプリが表示を確認したタイムラインフレーム数を経過秒で割った値。
atTargetFps は丸め前の平均で判定する。droppedFrames と併せて確認する。
nativePresents はプロセス全体の送信数で、モニターの表示回数やフレーム間隔の安定性は測定しない。
起動ごとにアプリログの [DWindow] created、resized、bindings で D 経路の使用を確認する。
旧版の 1 ms ポーリングと現行のイベント待ちは計測条件が異なるため別集計にする。

guiFramesPerSecond は GUI イベント処理から戻った時点で観測した差分を 1 秒ごとに集計する。
8 秒以降の端数はこの配列には含めない。everySecondAtTarget は 8 区間すべてが指定値以上で、
全体平均も指定値以上、かつ報告ドロップがゼロの場合だけ true になる。旧ログは null。
終了ログの processNativeQuadDraws はプロセス全体の D による DX12 直接描画回数で、準備・終了処理を含む。
単色矩形の直接描画はリソースを要求しないシェーダー専用。

### DX12 の線・三角形・太線

ARTIFACT_D_ASYNC_COMPUTE が有効な場合、ShaderManager は既存のシェーダーを渡し、
D が頂点用 b0 を持つルート署名とグラフィックス PSO を作る。対応するホスト PSO の非公開インターフェースとして保持し、
ホットリロード時も同じ手順で登録する。起動ログの [DPrimitive] pipeline 0、1、2 が順に細線、
三角形、太線。ready 1 が生成成功を示す。終了時の lines、triangles、strips は各バッチの
直接発行回数で、0 の種類はその実行では未検証となる。

対象は VS が単一の動的 TransformCB を使い、ルート引数 0 に CBV がある場合に限定する。
頂点の末尾と GPU 仮想アドレスから定数の配置を決め、頂点と同じ領域に 24 バイトを書き込む。
最大 255 バイトの隙間と 256 バイトの予約を確保し、アップロード領域を共通の寿命で扱う。
D の描画後にホストのルート署名と PSO に戻す。描画コマンドの記録先は共有コンテキストが提供する。
D の PSO を取得できない場合や配置条件を満たさない場合は従来の定数バッファと Draw を使う。
Vulkan のネイティブ描画経路はこの変更の対象外。

run_resident.py は製品の ThickLineShaders.ixx から VS と PS を取り出して DXC でコンパイルする。
displaycheck.d は 4 画素の RGBA16F 領域に赤い細線、緑の三角形、青い帯を描き、
読み戻し値を赤・緑・青・青と比較する。定数の非ゼロオフセット、境界違反、容量不足も検査する。

### ウィンドウのコマンド発行とアップロード

DX12 のメインウィンドウは D で 3 組の直接コマンドリスト、アロケータ、常時マップした
アップロード領域を用意する。1 組につき可変領域 2 MiB と矩形 512 個分の固定インデックス 12 KiB。
同じ即時キューへ送る画面外描画も共有し、GPU の完了値が当該ページの直前の通知値に達したら再利用する。
表示を伴わないときは次の表示まで保持する。未完了・容量不足・遅延記録はホスト経路を使う。
リサイズや終了時はキューの完了を確認する。

既知の PRESENT から RENDER_TARGET、COMMON から DEPTH_WRITE への遷移は
ホストの描画リストに D が記録する。最後の RENDER_TARGET から PRESENT への遷移は
D の直接リストで行い、ホストの描画をフラッシュした後、同じキューへ送る。
終了ログの [DFrames] はプロセス内のウィンドウ単位で数える。lists は表示前のリスト実行回数、
acquire と depthTransitions は描画開始側の遷移回数、uploads と quadUploads は
非インデックス描画と矩形のページ取得成功回数、spills は取得できなかった回数。

| ArtifactStartup.json | 環境変数 | 無効にした場合 |
|---|---|---|
| Render/DPrimitives | ARTIFACT_D_PRIMITIVES | 線・三角形・太線の発行に従来の Draw を使う |
| Render/DWindowFrames | ARTIFACT_D_WINDOW_FRAMES | 表示前後の遷移とアップロードにホスト経路を使う |
| Render/DInlineQuads | ARTIFACT_D_INLINE_QUADS | 連続する矩形でも従来のワーカー判定を使う |
| Diagnostics/AsyncBridge | ARTIFACT_ASYNC_BRIDGE | 診断ファイルを GUI スレッドで保存する |

既定は有効。環境変数は 0 または 1 で指定し、JSON の指定を優先する。
比較には product_compare.py に Release 実行ファイルと新しい出力先を渡す。
既定では DWindowFrames を切り替えて同一実行ファイルを 6 回起動する。
--compare-inline は DInlineQuads を比較する。--profile は診断付きで AsyncBridge を比較する。
同時指定なら診断付きで DInlineQuads を比較する。比較対象の設定を JSON に固定しないこと。
比較には起動時刻からのアプリログを使うので、別の Artifact プロセスを同時に計測しない。
通常再生と詳細ログ有効時の数値は別々に集計する。BridgeProfile は再生外の定期実行も含む。

### DX12 の四角形バッチとレイヤービュー

DWindowFrames 有効時、即時描画のリソースバインド不要な四角形バッチは
D の Bundle に記録し、現在の親リストで順番に実行する。親リストと PSO はホスト所有。
アップロードページごとに Bundle 4 本と専用 allocator 1 個を確保し、
ページの fence 完了後にだけ再利用する。超過分は親リストで直接描く。
DFrames の bundles はウォームアップと終了処理を含む。表示フレーム数とは別に扱う。

レイヤーのカラーと深度は D がリソースと CPU 用 RTV・DSV を保持する。
互換パスの import と SRV は残る。再生成後に古い import が提示された場合は
ネイティブリソースの一致を確認し、別の画像のビューを使わない。

再生時の GUI 描画予約は既存の FrameChanged と周期処理で同じ保留フラグを共有する。
この変更は DWindowFrames の比較両群に適用される。評価は起動直後の 1 秒を含む値と
それ以降を併記する。秒別件数は GUI 処理の完了ベースで、物理的な表示間隔は測らない。

### 動画混在の連続再生

通常の 8 秒テストに加え、product_playback.py に --fps 60 --video <ファイル> を渡すと、
1920×1080 の 99 矩形と Invert を追加した動画 1 層を 120 秒間再生する。
素材の作成例は次の通り。

```sh
ffmpeg -f lavfi -i testsrc2=size=640x360:rate=60 -t 122 -an -c:v libx264 -threads 3 -preset ultrafast -crf 20 -g 60 -pix_fmt yuv420p pattern-60.mp4
```

秒別の表示数、タイムライン位置、ネイティブ表示回数、動画の最終デコード状態を別々に確認する。
120 秒は実時間であり、再生が遅い場合には全素材を消化しない。測定成立と 60fps 合格は別判定。
エフェクトの挿入を確認するが、出力色の一致は別途検査が必要。
DFrames の parentClears は画面取得とクリアを記録した D 所有の DIRECT リスト数、
nativePSO は D で生成した四角形 PSO を使った Bundle の数。親リスト全体の移管率ではない。
