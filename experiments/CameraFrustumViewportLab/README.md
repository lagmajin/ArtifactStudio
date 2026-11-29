# Camera Frustum Viewport Lab

**Last updated:** 2026-11-28

ArtifactStudio の Composition Viewport にカメラの視野形状を表示する案を確かめるラボです。レンズ／アパーチャ式を確認する独立 WebGL2 プロトタイプと、Artifact の実描画経路を評価する `ArtifactCameraFrustumViewer` を扱います。WebGL2 の 3D viewport には、カメラ本体、near / far gate、4本の側面、カメラ軸を描きます。焦点距離と水平／垂直アパーチャから各 gate の寸法を計算し、near / far clip の変更を表示へ反映します。

## 参照した振る舞い

Foundry の [Nuke Camera documentation](https://learn.foundry.com/nuke/Content/reference_guide/3dnew_nodes/camera.html) では、focal length と aperture が視野角を決め、near / far がクリップ面を決めます。Camera の表示形状は 3D Viewer 内だけに作用し、レンダー出力には作用しません。表示モードと camera representation の world scale も表示用の設定として説明されています。ラボではこの考え方からレンズ連動のワイヤーフレーム、near / far gate、および任意の透過面を試します。Nuke のUIや画像素材は複製していません。

## カメラモデル案

右パネルの `Representation` で3案を切り替えます。モデルを替えてもレンズ、アパーチャ、near / far から算出する frustum は変わりません。

| 案 | 形状 | 向いている場面 | 注意点 |
| --- | --- | --- | --- |
| Compact Guide | 小さな台形ボディと短いレンズ | 多数のカメラを置くシーン。画面を散らかしにくい | カメラ機器らしさは控えめ |
| Nuke-style Proxy | 面取りしたボディ、段付きレンズ、上方向を示すシアンのマーク | カメラの向きと frustum を見分けたい場合 | `Solid + Wireframe` でボディの面が見やすい |

新しい Nuke-style Proxy を手前から見るには、ラボの URL に `?model=nuke&display=solid-wire&yaw=2.1&pitch=0.48&distance=2.1&targetZ=0.1&far=1.5` を付けます。評価計画に掲載した比較キャプチャは改修前の形状です。
| Cinema Camera | 大きなボディ、レンズリング、EVF、トップハンドル、三脚プレート、マットボックス | 1台のカメラを見分けたいショット／リグ作業 | 密集シーンでは視覚ノイズが増える |

どの案もローカル `-Z` 方向に光軸を置きます。カメラ本体は表示用の proxy で、near / far gate と側面だけがレンズ値・clip 値に連動します。

## 起動

Python 3 がある環境では、リポジトリルートから次を実行し、ブラウザーで `http://localhost:8000` を開きます。

```powershell
py -m http.server 8000 --directory experiments/CameraFrustumViewportLab
```

WebGL2 対応ブラウザーが必要です。外部パッケージ、ビルド、アプリ本体は不要です。

## 操作

- 左ドラッグ: viewport orbit
- 中／右ドラッグ: pan
- ホイール: dolly
- 右パネル: focal length、aperture、near / far clip、geometry display mode
- `Representation`: Compact Guide / Nuke-style Proxy / Cinema Camera の切り替え
- `Reset View`: orbit / pan / dolly 状態を初期値へ戻す

再現用に `?model=cinema`、`?focal=18`、`?display=solid-wire`、`?apertureWidth=24.576`、`?apertureHeight=18.672`、`?near=0.1`、`?far=10`、`?yaw=0.62`、`?pitch=0.48`、`?distance=10.2`、`?targetX=0`、`?targetY=0`、`?targetZ=-5` をURLに指定できます。範囲外の数値は各コントロールの範囲へ丸めます。

## VP 表面の小さな規約

| 面 | このラボでの置き場所・表現 | 評価すること |
| --- | --- | --- |
| Viewport | 作業領域を広く取り、カメラ本体、near / far gate、側面を3D表示 | 投影、深度、ズーム時の読みやすさ |
| View操作 | 左ドラッグ orbit、中／右ドラッグ pan、wheel dolly | frustum を隠さず観察できること |
| Camera controls | viewport右側にレンズ／clip値と wireframe表示を集約 | 値変更がジオメトリへ即時反映すること |
| Timeline / Inspector / menu | 追加しない | この幾何表示ラボの対象外 |
| 状態表示 | viewport下端に WebGL2 と表示解像度だけを表示 | 評価時の描画条件を読み取れること |

## 実装境界

- `frustum-geometry.js` は固定容量の Float32Array を使い、レンズ値またはモデル案の変更時にだけ表示頂点を更新します。
- `viewport.js` は WebGL2 のみを担当します。Artifact のレンダラー、Diligent、Qt、アプリ状態へ接続しません。
- 連続描画ループは使わず、入力やリサイズ時にだけ1フレームを要求します。
- このラボは表示形状と操作感の試験です。Artifact の D3D12 / Vulkan 両経路や実アプリ性能の証明にはなりません。

## Artifact のネイティブ viewport 評価

既存の `ArtifactCameraFrustumViewer` を使い、Composition Viewport のカメラフラスタム描画を検証します。WebGL2 試作はレンズ／アパーチャ式の確認用であり、製品描画の合格証拠にはしません。

既存のテスト用共有ビルドツリーを使って viewer を生成します。

```powershell
cmake --preset x64-Debug-Tests -DARTIFACT_BUILD_CAMERA_FRUSTUM_VIEWER=ON
cmake --build --preset x64-Debug-Tests --target ArtifactCameraFrustumViewer --parallel 8
pwsh -File experiments/CameraFrustumViewportLab/run-native-viewport-eval.ps1
```

評価計画に定めた透視／正投影の幾何・画素チェックを実行し、斜め・側面・後方斜めのネイティブ画面を `captures/` に保存します。JSON レポートには fixture、GPU、判定、キャプチャ寸法を記録します。実行時は専用 viewer ウィンドウが表示されます。

## 現段階の限界と次の受入条件

3案を同じレンズ／clip 条件で切り替え、headless Edge + WebGL2/SwiftShader で wireframe と solid + wireframe を確認しました。比較画像と数値条件は [`EVALUATION_PLAN.md`](EVALUATION_PLAN.md) に記録しています。Cinema Camera は判別しやすい一方、Compact Guide より線が増えます。長い clip 範囲では本体が小さく見えるため、製品化するなら本体表示スケールを frustum と分ける案があります。

WebGL2 試作ではカメラ変換、複数カメラ、選択／非選択状態、Artifact の描画順・深度設定、clip 値の製品仕様への対応付けを扱いません。ネイティブ Artifact viewer は未実行であり、Diligent の描画品質や backend parity は未確認です。

製品統合の判断では、ユーザーが選ぶモデル案と現行 Artifact の Composition overlay、ArtifactCore のカメラガイド契約を照らし、未実装の振る舞いだけを対象にします。Nuke の focal length / aperture と Artifact の現在の FOV 契約が同じとは仮定しません。バックエンド間の描画一致も個別に確認します。
