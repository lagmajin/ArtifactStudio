# phase188　曲線と gain/lift の融合費用

[CPU 曲線比較20条件の結果](CpuResults.md) と [GPU 評価計画](Plan.md)。

## GPU 実測 2026-12-15

RTX 4070 Ti、Diligent D3D12。共通ビルド 47f5f3aeb24a。4K は40標本、8K は20標本。各セルは中央値 / p95（ms）。末列は同一標本内の独立段−融合の中央値。

|表|解像度|基準|曲線融合|曲線独立|短縮 ms|
|---|---|---|---|---|---|
|256 RGBA32F|4K|1.287 / 1.780|1.337 / 1.891|1.891 / 2.348|0.549|
|256 RGBA32F|8K|5.360 / 6.291|5.826 / 6.548|8.319 / 8.978|2.423|
|512 R16_UNORM|4K|1.284 / 1.769|1.347 / 1.718|1.914 / 2.355|0.579|
|512 R16_UNORM|8K|5.311 / 5.714|5.658 / 6.355|8.109 / 8.607|2.429|

4条件とも曲線・grade は各形式内で融合と独立がビット一致し、α保持とCPU補間比較に合格。grade 融合の短縮は4Kで0.615〜0.617 ms、8Kで2.770〜2.860 ms。

曲線式に対する最大絶対差は256点で0.00053774、512点で0.00029693。RMS は4Kで1.3842e-5から7.5826e-6、8Kで1.4073e-5から7.6062e-6へ低下。テクセルのデータ量は12,288から3,072バイトへ減る。実割当は未測定。形式間は別実行で、速度優位は未確定。固定チャートでの数値結果に限り、実写・動画の目視評価は未実施。

出力は256点が measure-7fqk3nif、512点が measure-mppeya29。変更前の初回 measure-ax0z85w6 は上表から除外した。

リポジトリ直下で、既存の Diligent Debug ライブラリ、clang-cl、Vulkan SDK、Python 3.10 以降と NumPy を利用する。

```powershell
& ./experiments/ImageAlgebraLab/phase188/build.ps1
python -B experiments/ImageAlgebraLab/phase188/run.py
python -B experiments/ImageAlgebraLab/phase188/run.py --compact
```

各実行の output/ImageAlgebraLab/phase188/measure-*/ 配下に解像度別の probe.log、RGBA32F の画像、summary.json を残す。画像だけで約 3.7 GiB を要する。過去の計測は再利用しない。

- gpu_ms は各モードの時間。paired_ms の 7-6 は独立曲線段から融合曲線の時間を引いた値。正なら独立段が遅い。方向は2巡の中央値に基づき、統計的有意性を示さない。
- audit の n は RGB 成分数。0 の領域は未評価。α は差のある画素数。different_components は融合と独立段のビット差のある成分数。
- passed は追加演算の数値条件のみ。A.bin は GPU の既存3段出力なので、共通のブラーやグローの誤りは検出できない。数値条件に失敗した場合も記録を残し、終了コードを非ゼロにする。
