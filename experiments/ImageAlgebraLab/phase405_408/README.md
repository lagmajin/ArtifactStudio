# Phase 405–408 彩度効果の追加費用と数値検証

**最終更新:** 2026-12-24

[事前計画](Plan.md)

phase187（affine grade）・phase397_400（色相回転）・phase401_404（Curves LUT）で確認した
費用機構を、cos/sin・外積・テーブル参照を含まない最単純な色変換の1つ、**Rec.709 luma 保存彩度**
で再確認した。研究の第一柱「効果の追加」の4つ目の実測で、ALU 色相・テクスチャ参照に続く
最小・確実な雛形として位置づける。

## phase397 からの派生と harness 名の流用

phase405_408 は phase397_400 の harness（`probe.cpp`, `FusedGrade.hlsl`, `Grade.hlsl`,
`Rect.hlsl`, `generate.py`, `build.ps1`, `run.py`, `reference.py`）をコピーし、Rodrigues
色相回転を標準彩度 `y + SAT·(v−y)`（`SATURATION=1.3`）に置き換えた変種。probe.cpp /
Rect.hlsl / generate.py は無改変で、dxil 名（`graded.dxil`, `grade.dxil`）、エントリ
（`PairCS`, `GradeCS`）、マクロ名（`GRADE`, `SKIP`）、`cbuffer Params{uint2 Size;}`、
mode 0/8/9 と frame 行・対差パースは phase187/397 と同一。`GRADE` 定義時の挙動が色相ではなく
彩度である点が phase397 からの唯一の効果差。dirty-rect / Rect / Flag / generate 連鎖
（`phase169_173/generate.py` → runpy `phase166_168/generate.py`、`phase187/generate.py`）と
`phase93_98/Local.hlsl`, `phase161_165/Cached.hlsl`, `phase169_173/Dirty.hlsl` は既存ソースを
読み取り専用で参照し、phase405_408 では変更していない。phase397/401 に続き build.ps1 は
generate 連鎖込みで一発成功。

彩度の定義: `LUMA=(.2126,.7152,.0722)`, `y=dot(rgb,LUMA3)`, `rgb'=y+1.3(rgb−y)`。
`LUMA·rgb' = y + 1.3(Y−y)` かつ `y=Y` なので、任意の SAT で luma `Y` は不変。

## 測定結果（4K 3840×2160, RTX 4070 Ti, D3D12/Diligent, DXC 1.10, frames20, 同一フレーム対差）

`output/ImageAlgebraLab/phase405_408/summary.json` の GPU タイムスタンプ中央値。

| 経路 | mode | p50 ms | p95 ms | min ms | 対差 p50 | 対差 p95 |
|---|---:|---:|---:|---:|---:|---:|
| baseline（blur→glow+unsharp） | 0 | 1.258496 | 2.195046 | 1.222656 | — | — |
| 彩度 融合末尾畳込み | 9 | 1.260032 | 1.934746 | 1.225728 | **+0.003584** | +0.335104 |
| 彩度 独立第4段 | 8 | 1.884672 | 3.775949 | 1.829888 | **+0.621056** | +1.580134 |

比較: phase187 grade（畳込み −0.011 / 独立 +0.657 ms）、phase397 色相（+0.010 / +0.595）、
phase401 LUT（+0.034 / +0.964）。

- **畳込み +0.004 ms は測定ノイズ内**（min も 1.226 vs 1.223 で差なし）。dot+FMA の最単純
  色変換でも、融合段がメモリ帯域律速であるため追加費用として現れない。p95 対差 +0.335 は
  phase187/HANDOVER §4.1 で記録された散発フレームの絶対時間のばらつきで、主指標は同一
  フレームの p50 対差と min。
- **独立段 +0.621 ms** は全面 read+write 相当で、grade +0.657 / hue +0.595 と同規模。
  min 1.829888 は独立 pass でフレーム振れによらず安定した値。

## 数値検証（reference.py, CPU 倍精度, 4K）

| dump | 経路 | 1e-3 超成分 | max abs diff | RMS | luma drift max |
|---|---|---:|---:|---:|---:|
| `graded.bin` | 畳込み mode9 | **0 / 8,294,400** | 3.8413e-05 | 2.152e-06 | 1.066e-14 |
| `graded2.bin` | 独立 mode8 | **0 / 8,294,400** | 3.8413e-05 | 2.152e-06 | 1.066e-14 |

- 両経路が同じ CPU 彩度 pipeline に同じ誤差で一致（phase397 hue 2.69e-05、phase187 grade
  3.12e-05 と同程度。cos/sin・外積がない分の系統差ではなく、float32 GPU 演算と float64
  参照の演算順序・FMA 差による）。folded と independent は glow/unsharp 後の同じ rgb に
  同じ彩度を適用するため等価。
- luma ドリフト 1.07e-14 は浮動点 epsilon 級で、彩度でも luma 保存を実証（hue 8.88e-15 と同様）。
- α は hlsl で pass-through（`float4(sa,c.a)` / `float4(g,c.a)`）。非有限値なし。
- Plan の合否（1e-3 超 0、max≤2e-3、畳込み ±0.2 ms、独立 +0.4 ms 以上、luma drift ~1e-6 以下）
  をすべて満たす。

## 判定

- phase187 の費用機構「**段の費用は PerPixel 演算量ではなく段の追加（全面読み書き）で決まり、
  融合末尾の畳込みは ~0**」が、最単純な線形 luma 保存色変換でも再現された。
- 彩度も融合段末尾に畳み込むのが既定で、独立段は段を独立に差し替える利点と引き換えに
  全面 RW 費用（+0.62 ms 級）を扱う。
- probe.cpp を改変せず、定数/ALU 効果は hlsl と CPU 参照の置換だけで追加できる最小雛形。

## 未検証

- 主観画質、他の SAT 値・部分適用、実写写真・半透明切り抜き・HDR 素材、連続フレーム時間安定性。
- 8K での彩度版の新規費用測定（phase187/397/401 の傾向からの類推。8K dump 上書き罠のため 4K のみ run）。
- 製品レンダラ・Artifact/ArtifactCore/ArtifactWidgets への統合、コミット/プッシュ。

## 再現

```powershell
$env:VULKAN_SDK="C:\VulkanSDK\1.4.341.1"
$env:PATH="C:\Users\lagma\AppData\Local\Programs\Python\Python314;C:\VulkanSDK\1.4.341.1\Bin;$env:PATH"
& ./experiments/ImageAlgebraLab/phase405_408/build.ps1
python ./experiments/ImageAlgebraLab/phase405_408/run.py
python ./experiments/ImageAlgebraLab/phase405_408/reference.py ./output/ImageAlgebraLab/phase405_408/graded.bin 3840 2160
python ./experiments/ImageAlgebraLab/phase405_408/reference.py ./output/ImageAlgebraLab/phase405_408/graded2.bin 3840 2160
```

生成物（raw/log/dxil/exe/graded*.bin/summary.json）は `output/ImageAlgebraLab/phase405_408/`
（Git 追跡外）。再現に要る原始は `experiments/ImageAlgebraLab/phase405_408/`。
