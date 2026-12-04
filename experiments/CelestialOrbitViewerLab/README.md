# Aster System のオフスクリーン描画検証

入力は examples/celestial-orbit/aster-system-3d.artifact.json。プロジェクトを同期読み込みし、既存の Composition View レイヤー描画関数を Diligent のヘッドレスレンダラーで実行する。Qt は offscreen プラットフォームを使う。

## 評価計画

- 1280 × 720、30 fps。固定透視投影とプロジェクトの背景色でフレーム 0、90、240、480 を取得し、最後に 0 を再描画する。PNG は既存のカラー読み戻し経路から書き出す。
- 8レイヤーそれぞれについて、4フレームのいずれかで、そのレイヤーだけ描画から除くとピクセルが変化することを求める。Pelagos → Tethys → Skiff の親子階層と Nix の逆行設定は読み込み後の実データで照合する。
- フレーム90で Skiff と Nix のモデル原点を、独立にケプラー方程式を二分法で解いて親子合成した3D座標と比較する。許容差はユークリッド距離 0.02 px。
- 各撮影時刻でフレーム0から画像が変化し、時刻を戻したフレーム0は初回と画素単位で一致することを求める。
- 評価対象はレイヤー描画関数とヘッドレス GPU 出力。Composition Render Controller の表示処理、画面提示、UI、ソフトウェア書き出しは評価範囲外。

## 実行

構成済みの x64-Debug-Agent で既存の ArtifactRenderQueueLayerImageIntegrationTest ターゲットを使用する。QT_QPA_PLATFORM=offscreen、ARTIFACT_RENDER_BACKEND=vulkan、ARTIFACT_ASTER_VIEWER_PROJECT に入力ファイルの絶対パス、ARTIFACT_ASTER_VIEWER_CAPTURE_DIR に出力先の絶対パスを指定し、--gtest_filter=CelestialOrbitViewerLab.AsterSystemHeadlessFrames で起動する。

実行時の環境変数は同ディレクトリのランナーでも設定できる。出力先には新規ディレクトリを指定する。入力と取得画像の SHA-256、フレーム番号、終了コードを manifest.json に記録する。

```text
python experiments/CelestialOrbitViewerLab/run.py <test-executable> captures/aster-viewer/vulkan --backend vulkan
```

## 2026-12-02 の検証状況

Lab のテストソースは MSVC Debug でコンパイル済み。実行ファイルのリンクは Artifact.Application.Manager のアクセサー8件の未解決シンボル（LNK1120）で停止した。対象は activeContextService、brushTool、compositionManager、layerSelectionManager、motionSketchTool、projectService、puppetTool、toolManager。宣言側で使われる型と各型の所有モジュールの対応を確認する必要がある。Vulkan の画像取得と画素判定は未実施。

MSVC のオブジェクトを dumpbin で確認したところ、brushTool と projectService の定義はモジュール修飾なしの戻り値型を持ち、呼び出し側では各型の所有モジュールで修飾したシンボルを参照していた。Artifact の eb38b290 で導入されたグローバルモジュールフラグメントの前方宣言を、所有モジュールと整合する宣言に戻したうえで、同じターゲットで検証を再開する。

所有モジュールの import を復元した後、同じ MSVC Debug ターゲットでリンクに成功した。Vulkan のテストは1件合格。フレーム 0、90、240、480 の PNG と SHA-256 は captures/aster-viewer/vulkan/manifest.json に記録した。8天体の画素寄与とフレーム0へ戻った際の画素一致を確認した。

## D3D12 と Vulkan の比較

D3D12 でも同じテストが合格した。入力と各 PNG の SHA-256 を照合し、1280 × 720 の同一フレームを比較した。背景との差が RGB のいずれかのチャンネルで 12 を超える画素を前景とした場合、4フレームすべてで前景マスクが一致した。

| フレーム | RGBA が異なる画素数 | 最大チャンネル差（8 bit） |
| ---: | ---: | ---: |
| 0 | 160 | 13 |
| 90 | 143 | 18 |
| 240 | 168 | 10 |
| 480 | 158 | 13 |

出力は captures/aster-viewer/d3d12/manifest.json、差分の範囲は captures/aster-viewer/backend-comparison.json。この比較はGPUバックエンド間の画像を対象とする。

## 制作用の回帰検証

CPU メッシュ描画を実際のコンポジション fps と親子込みの3D変換へ切り替え、投影済みのサーフェスにレイヤー変換を二重適用しないようにした。AsterSystemSoftwareExportTiming は Render Queue で30 fpsと60 fpsの0秒・3秒を書き出し、両方で前景が動くこと、3秒時点のCPU出力が画素単位で一致することを確認した。固定メッシュの平坦なCPUシェーディングとGPU出力の直接比較は未実施。

Vulkan の AsterSystemHeadlessFrames では、元と複製のレイヤー ID が異なり、親参照が複製先へ向くことと、全8レイヤーの3秒時点の位置が 0.02 px 以内で再現されることを確認した。

## CPU と GPU の書き出し比較

AsterSystemSoftwareExportTiming に ARTIFACT_ASTER_EXPORT_PARITY_DIR を指定すると、同一カメラ・30 fps の比較用 PNG を書き出す。ARTIFACT_ASTER_EXPORT_GPU_FRAME に 0 と 90 を指定し、フレームごとに別プロセスで実行する。幾何の比較では FXAA を無効にする。compare_exports.py で、背景からの RGB 差が 12 を超える画素の重なり、境界、重心、色差、取得画像の SHA-256 を記録する。幾何の合格基準は前景 IoU 0.90 以上かつ重心距離 2 px 以下。CPU の平坦なシェーディングと GPU の色差は測定値として扱う。

カメラレイヤーのチェッカーを CPU 合成から除外した後、フレーム0と90の IoU はそれぞれ 0.902 と 0.910、重心距離は約 0.55 px と 0.67 px。比較画像は captures/aster-viewer/export-parity-camera にある。同じ実行の後段では 60 fps のジョブが Pending のままタイムアウトしたため、テスト全体は未合格。GPU の既定 FXAA 経路では dispatch 失敗も観測した。FXAA を無効にした比較画像には赤と青が逆に見える色差が残る。

GPU の RGBA 読み戻しとテスト側の開始要求待ちを修正した後、フレーム0・90を別プロセスで実行し、両方のテストと幾何の比較基準が合格した。恒星中心の RGB はフレーム0で (65, 137, 179) から (179, 137, 65) に修正された。最終比較データは captures/aster-viewer/export-parity-final/comparison.json。既定 FXAA 経路は今回の合格範囲外。

FXAA 単独の書き出し時も RenderPipeline の一時ターゲットとシェーダを準備するように修正した。ARTIFACT_ASTER_EXPORT_FXAA=1 を指定した Vulkan のフレーム0テストが合格し、captures/aster-viewer/export-fxaa/gpu-000.png に出力された。恒星中心の RGB は FXAA 無効時と同一。フレーム全体で 6,064 ピクセルの RGB が変化した。この検証は Vulkan のフレーム0での正常終了と色順を対象とする。

## 軌道のドラッグ編集

選択した3D軌道レイヤーの Motion Path で近日点マーカーを軌道中心との方向にドラッグすると長半径が変わる。Shift を押して上下にドラッグすると傾斜が変わる。変更はマウスを離したときに1件の Undo 操作として確定する。キャンセル時は変更を破棄する。キーフレーム、式、または別経路による値の上書きがある項目は対象外。
