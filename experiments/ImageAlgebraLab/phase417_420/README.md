# Phase 417–420 — coordinate vignette folded into the glow+unsharp kernel

**最終更新:** 2026-12-24

## 位置づけ

研究の第1柱「効果の追加」。phase397_400 色相、phase401_404/409_412 Curves LUT、
phase405_408 彩度で確認した費用機構（融合段末尾の per-pixel 演算は畳込みで ~0、
独立第4段は全面読み書き、luma 保存色変換は GPU/CPU で epsilon 級一致）を、
**座標と画面サイズに依存する決定論的 per-pixel 効果**であるビネットで再確認した。

phase405_408 の LUT なし・定数 ALU harness を雛形に、効果関数だけを置換している。
probe.cpp・Rect.hlsl・generate.py・dirty-rect/Rect/Flag 連鎖と phase166_168/169_173/
93_98/161_165/Dirty/Local/Cached は無改変流用。ファイル/dxil/マクロ名
（FusedGrade.hlsl, Grade.hlsl, graded.dxil, PairCS, GradeCS, GRADE, cbuffer Params{uint2 Size}）
は phase187/397/401/405 と同じで、build.ps1/run.py/probe は効果名以外そのまま動く。

## 効果の定義（GPU/CPU 同一、実行前に Plan.md で固定）

```
ndc = (id.xy / Size - 0.5) * 2
d2  = dot(ndc, ndc)              # 中心 0、隅で ~2
factor = 1 - VIGNETTE_AMOUNT*d2  # AMOUNT=0.25、中心 1、隅 ~0.5
rgb = rgb * factor               # α は pass-through、HDR は clamp しない
```

テクスチャ参照・乱数・外部リソース・sqrt/smoothstep を使わない多項式 ALU のみ。
色相/彩度と違い luma 非保存（乗算で周辺 Y が下がる）ため、drift 検査は適用せず
中心不変・factor 範囲・d2 との完全負相関・α 保持を性質検査とした。

## 4K 実測（RTX 4070 Ti, D3D12/Diligent, DXC 1.10, frames=20, mode 0/8/9 同一フレーム対差）

`output/ImageAlgebraLab/phase417_420/3840-0.log`, `summary.json`（Git 外・再生成可能）。
絶対 ms はフレーム/キャッシュ/熱でばらつくため HANDOVER §4.1 どおり同一行の絶対順位ではなく
対差 p50 と min/傾向で読む。

| 経路 | p50 ms | min ms | 対差 p50 | 対差 p95 |
|---|---:|---:|---:|---:|
| mode0 baseline 3段 | 1.264 | 1.223 | — | — |
| mode9 ビネット畳込み | 1.491 | 1.187 | **+0.029 ms** | +0.521 ms（散発振れ） |
| mode8 ビネット独立段 | 2.075 | 1.815 | **+0.730 ms** | +1.343 ms |

- 畳込み対差 p50 +0.029ms は ±0.2ms 以内で、座標 ALU でも融合末尾への畳込み費用は ~0 を支持。
  p95 の振れは phase401/405/409 と同じく 8K/4K の絶対時間ばらつきで、定常追加コストとは読まない。
- 独立第4段は +0.730ms（min 1.815 vs baseline min 1.223）で、全面 read+write 相当。
  phase187 grade +0.657 / hue +0.595 / sat +0.621 / LUT +0.964 と同規模。

## CPU 倍精度参照との一致（既存 dump に reference.py を再実行、probe 再実行なし）

`graded.bin`（畳込み mode9）と `graded2.bin`（独立 mode8）を glow+unsharp+vignette の
CPU pipeline（chart は phase187/397/405 と同一の premul 合成チャート、α 0/0.5/0.713/1、
HDR 63.73 と負値を含む、外部画像・乱数なし）と比較:

```
components over 1e-3: 0 of 8,294,400
max |diff|: 2.958e-05   rms: 1.503e-06   （両 dump 同一）
vignette centre factor: 1.0  range: 0.5 1.0  d2-f corr: -1.0
```

閾値 2e-3 を大幅に下回り、phase397 hue 2.69e-05 / phase405 sat 3.84e-05 / phase401 LUT
0.004093（量子化1セル）と同程度かそれ以下。両経路が同じ CPU 参照に同じ誤差で一致した。

### 検査側の誤検出を修正した記録

reference.py に初めて追加した2つの性質検査が False を出したが、GPU/CPU の色一致・ビネット式・
α パスの誤りではなく、検査コード側の不整合と切り分けた:

- **radial non-increasing: False** — ピクセル半径 `(x-cx)²+(y-cy)²` で全順序ソートして
  f の隣接増減を厳密 assert していた。ビネットの d2 は非正方形 3840×2160 で NDC を
  x/y 別々に正規化するためピクセル半径と完全単調対応せず、対称丸めも加わる。式
  `f=1-AMOUNT*d2` は d2 の減少関数で、GPU/CPU RGB 一致 3e-05・中心/範囲/d2-f 相関 -1.0 が
  定義を裏取りする。脆い全順序 assert は削除し、中心/範囲/相関の報告に置換した。
- **alpha preserved: False** — CPU の conv1d（blur/glow/unsharp）は α チャンネルも
  edge-pad 畳み込みするため、境界で α が混合され、`cpu α == 生 chart α` は成立しない。
  GPU hlsl は `float4(rgb, c.a)` で α を pass するだけで phase405 saturation と同一経路。
  α bit 厳密検証は phase393 evaluate.py が入力 raw との bit 比較で ALL PASS（bit 差 0）
  として既に確立済みで、phase417 reference.py の CPU post-conv α 比較は誤検出。比較を削除し、
  GPU c.a pass 設計と phase393 bit 検証帰属をコメントに記録した。

## 再現手順

```powershell
$env:VULKAN_SDK="C:\VulkanSDK\1.4.341.1"
$env:PATH="C:\Users\lagma\AppData\Local\Programs\Python\Python314;C:\VulkanSDK\1.4.341.1\Bin;$env:PATH"
& ./experiments/ImageAlgebraLab/phase417_420/build.ps1
python ./experiments/ImageAlgebraLab/phase417_420/run.py
python ./experiments/ImageAlgebraLab/phase417_420/reference.py ./output/ImageAlgebraLab/phase417_420/graded.bin 3840 2160
python ./experiments/ImageAlgebraLab/phase417_420/reference.py ./output/ImageAlgebraLab/phase417_420/graded2.bin 3840 2160
```

生成物は `output/ImageAlgebraLab/phase417_420/`（Git 追跡外・再生成可能）。再現に要る原始は
`experiments/ImageAlgebraLab/phase417_420/`。WinPix/Vulkan の PATH 前置なしの手動 probe 起動は
`0xC0000135`（phase389/393/413 の既知 DLL 問題）。手動 `*>` リダイレクトは UTF-16 化するため
bytes log/frame パーサには run.py の subprocess `stdout=wb` を使う。

## 未実施（完了扱いにしない）

- 他の AMOUNT・アスペクト補正・sqrt/smoothstep/楕円版ビネット、主観画質。
- 実写/半透明/時間安定、8K 新規 CPU 参照、他の色効果との合成。
- 製品レンダラ・Artifact/ArtifactCore/ArtifactWidgets への統合、コミット/ブランチ・親子 gitlink・プッシュ。
