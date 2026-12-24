# Phase 401–404 Curves LUT 参照効果の追加費用と数値検証

**最終更新:** 2026-12-24

[事前計画](Plan.md)

phase187（affine grade）・phase397_400（色相回転）で確認した費用機構を、テクスチャ読出しを
伴う **1D Curves LUT** で再確認した。研究の第一柱「効果の追加」の3つ目の実測で、
「融合段末尾の per-pixel 演算は畳込みで ~0、独立第4段は全面読み書き」が、ALU/レジスタ演算から
**テクスチャ tap を含む参照**まで拡張しても概ね成立するかを問う。

## phase397/phase187 からの派生と harness 名流用

phase401_404 は phase397_400 の harness（`probe.cpp`, `FusedGrade.hlsl`, `Grade.hlsl`,
`Rect.hlsl`, `generate.py`, `build.ps1`, `run.py`, `reference.py`）をコピーし、色相回転を
256 entry カーブの LUT 参照に置き換えた変種。dxil 名（`graded.dxil`, `grade.dxil`）、
エントリ（`PairCS`, `GradeCS`）、マクロ名（`GRADE`, `SKIP`）、`cbuffer Params{uint2 Size;}`、
mode 0/8/9 と frame 行・対差パースは phase187/397 と同一で、probe.cpp の dirty-rect/計測/dump
経路は無変更。phase397 からの追加は最小2箇所:

- probe.cpp が 256×1 RGBA32F の決定論カーブ `y=t+0.06·t·(1−t)`（R=G=B, A=1）を
  `TextureDesc`/`TextureSubResData` で1枚アップロード（`<vector>`/`<cmath>` は既存 include）。
- bind ループで `Lut` SRV を、LUT を宣言・使用する i=13（融合 `graded.dxil` PairCS）と
  i=14（独立 `grade.dxil` GradeCS）にだけ `GetDefaultView(SHADER_RESOURCE)` で bind。
  bind lambda は変数が無い pass で exit(3) するため、Lut を宣言しない他 pass には bind しない。

サンプラ（`SamplerState`/`SamplerDesc`）は ImageAlgebraLab の既存 hlsl に使用例がなく、
新規バインドを増やさず `Texture2D<float4>.Load(int3)` の nearest 参照にした。Curves は
SDR 0..1 トーン域のマッピングとして定義し、HDR（>1、チャートの 63.73 や glow 加算）と負値は
`saturate`/`clip(0,1)` でテーブル端に clamp する（HDR トーンマッピングは本 phase の対象外）。
GPU/CPU とも index 規則は `floor(x*255+0.5)`、α は pass-through。

dirty-rect / Rect / Flag / generate 連鎖（`phase169_173/generate.py` → runpy
`phase166_168/generate.py`、`phase187/generate.py`）と `phase93_98/Local.hlsl`,
`phase161_165/Cached.hlsl`, `phase169_173/Dirty.hlsl` は既存ソースを読み取り専用で参照し、
phase401_404 では変更していない。phase397_400 に続き build.ps1 は generate 連鎖込みで一発成功。

## 測定結果（4K 3840×2160, RTX 4070 Ti, D3D12/Diligent, DXC 1.10, frames20, 同一フレーム対差）

`output/ImageAlgebraLab/phase401_404/summary.json`。

| 経路 | mode | p50 ms | p95 ms | min ms | 対差 p50 | 対差 p95 |
|---|---:|---:|---:|---:|---:|---:|
| baseline（blur→glow+unsharp） | 0 | 1.942016 | 2.955827 | 1.201152 | — | — |
| LUT 融合末尾畳込み | 9 | 1.950208 | 3.037696 | 1.251328 | **+0.033792** | +0.523366 |
| LUT 独立第4段 | 8 | 3.190784 | 4.138752 | 1.829888 | **+0.963584** | +1.693440 |

比較: phase187 affine grade（畳込み −0.011 / 独立 +0.657 ms）、phase397 色相回転
（畳込み +0.010 / 独立 +0.595 ms）。

- **畳込み +0.034 ms は Plan の ±0.2 ms 合否内**で、測定ノイズ〜微少な LUT tap 影響。
  p95 対差 +0.523 と baseline p95 2.956 は、この実行が全体に高振れだった散発条件を示す
  （min は 1.201/1.251/1.830 ms で phase397 と同規模）。HANDOVER §4.1 の注意どおり
  散発条件では同一行の絶対時間で順位を決めず、対差 p50 と min で傾向を読む。
- **独立段 +0.964 ms** は Plan の +0.4 ms 超を満たし、全面 read+write に LUT テクスチャ
  読出しが上乗せされた費用。phase187/397 の独立段（+0.6〜0.66 ms）よりやや大きく、
  p95 +1.69 の振れも寄与する。段を独立にすると全面 RW＋追加 tap で有意なコスト、
  融合末尾なら帯域/キャッシュに吸収されて小さい、という費用機構がテクスチャ参照でも概ね成立。

## 数値検証（reference.py, CPU 倍精度, 4K）

| dump | 経路 | 1e-3 超 | max abs diff | RMS | α max diff | GPU rgb range | LUT |
|---|---|---:|---:|---:|---:|---|---|
| `graded.bin` | 畳込み mode9 | 3760 / 8,294,400 | 0.0040932 | 8.415e-05 | 1.74e-07 | 0.0–1.0 | monotone, 0–1 |
| `graded2.bin` | 独立 mode8 | 3760 / 8,294,400 | 0.0040932 | 8.415e-05 | 1.74e-07 | 0.0–1.0 | monotone, 0–1 |

- 両 dump が同一の max/RMS/α/range を示し、融合畳込みと独立段が同じ glow/unsharp 中間値に
  同じ Curves を適用する等価な経路であることを確認（phase187/397 と同じ folded/independent 一致）。
- 3760 成分（0.045%）の 1e-3 超は、256 エントリのテーブル量子化と `floor(x*255+0.5)` の
  GPU float32 / CPU float64 丸め境界による1エントリずれに限定され、ずれは最大でも
  **1 LUT セルのカーブ変化（傾き ~1.06 × 1/255 ≈ 0.0041）以内**。**1e-2 超は 0**。
  系統的な色変換ミスではなく、離散テーブル参照で本質的な量子化・丸め誤差であり、
  Plan で GPU 実行前に固定した LUT 特性の許容基準（1e-2 超 0、max ≤ 0.006、1e-3 超は
  量子化/丸めの少数、α/非有限なし）に収まる。連続関数の hue（max 2.69e-05）より誤差が
  大きいのはテーブル量子化と丸め境界による予想どおりの差で、アルゴリズム（テーブル式・
  SDR clamp・index 規則）は GPU/CPU 同一。
- α max diff 1.74e-07 は float32 dump と CPU float64 の α 表現差（0.713 等の非2進数）で、
  hlsl は `float4(cu,c.a)` / `float4(g,c.a)` と α をそのまま pass-through している。
  非有限値はなく、GPU 出力は SDR の [0,1] に収まった（HDR/負値は clamp）。

## 判定

- テクスチャ1 tap の Curves 参照でも、融合段末尾への畳込み費用は p50 対差 +0.034 ms と
  測定ノイズ〜微少で、phase187/397 の費用機構が ALU 色変換からテクスチャ参照まで拡張して成立。
- 独立第4段は全面 read+write に LUT 読出しが乗って +0.964 ms。効果は融合末尾に畳み込むのが既定。
- Curves は SDR 0..1 定義で、HDR はテーブル端に clamp される。HDR トーンマッピングや
  3D/ハードウェア補間 LUT、主観画質は本 phase の範囲外。

## 未検証

- 3D LUT・ハードウェア線形/3次補間・チャンネル別カーブ・複数カーブ・主観画質。
- HDR のトーンマッピングとしての LUT 適用、実写・半透明切り抜き・時間安定。
- 8K での LUT 版新規測定（8K dump 上書き罠のため 4K のみ。phase187/397 の傾向からの類推）。
- 製品レンダラ・Artifact/ArtifactCore/ArtifactWidgets への統合、コミット/プッシュ。

## 再現

```powershell
$env:VULKAN_SDK="C:\VulkanSDK\1.4.341.1"
$env:PATH="C:\Users\lagma\AppData\Local\Programs\Python\Python314;C:\VulkanSDK\1.4.341.1\Bin;$env:PATH"
& ./experiments/ImageAlgebraLab/phase401_404/build.ps1
python ./experiments/ImageAlgebraLab/phase401_404/run.py
python ./experiments/ImageAlgebraLab/phase401_404/reference.py ./output/ImageAlgebraLab/phase401_404/graded.bin 3840 2160
python ./experiments/ImageAlgebraLab/phase401_404/reference.py ./output/ImageAlgebraLab/phase401_404/graded2.bin 3840 2160
```

生成物（raw/log/dxil/exe/graded*.bin/summary.json）は `output/ImageAlgebraLab/phase401_404/`
（Git 追跡外）。再現に要る原始は `experiments/ImageAlgebraLab/phase401_404/`。
