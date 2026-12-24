# Phase 409–412 RGB チャンネル別 Curves LUT の追加費用と数値検証

**最終更新:** 2026-12-24

[事前計画](Plan.md)

phase401_404（共通 1D Curves LUT）の拡張。テーブルを R=G=B の共通カーブから
**RGB チャンネル別の単調カーブ**にした色調グレーディング別形で、テクスチャ読出しを
伴う Curves 参照の費用機構と GPU/CPU 一致を再確認した。研究の第一柱「効果の追加」の
phase401 LUT・phase405 彩度に続く実測。

## phase401 からの派生と harness 名流用

phase409_412 は phase401_404 の harness（`probe.cpp`, `FusedGrade.hlsl`, `Grade.hlsl`,
`Rect.hlsl`, `generate.py`, `build.ps1`, `run.py`, `reference.py`）をコピーし、共通 LUT を
チャンネル別カーブに置き換えた変種。dxil 名（`graded.dxil`, `grade.dxil`）、エントリ
（`PairCS`, `GradeCS`）、マクロ名（`GRADE`, `SKIP`）、`cbuffer Params{uint2 Size;}`、
mode 0/8/9 と frame 行・対差パース、probe の LUT テクスチャ/SRV bind（i=13/14）は
phase401 と同一で、GPU 側 `Lut.Load(...).r/.g/.b` もテクスチャの R/G/B を別々に読むため
変更不要。phase401 からの実変更は最小2箇所:

- probe.cpp の LUT 生成: 共通 `y=t+0.06t(1−t)`（R=G=B）を、warm 色調の R/G/B 別単調
  カーブ `q=t(1−t)`, `R=t+0.08q`, `G=t+0.03q`, `B=t−0.05q` に。いずれも導関数正で
  [0,1] 域・端点 0/1。
- reference.py の CPU LUT: `LUT_R/LUT_G/LUT_B` を同じ四則式（float64）で生成し、
  `idx[...,0/1/2]` で各チャンネルを別テーブルから引く。

サンプラは使わず `Texture2D<float4>.Load(int3)` の nearest、Curves は SDR 0..1 定義で
HDR/負値は `saturate`/`clip(0,1)` でテーブル端に clamp（HDR トーンマッピングは対象外）、
index 規則は GPU/CPU とも `floor(x*255+0.5)`、α は pass-through。dirty-rect / Rect /
Flag / generate 連鎖（`phase169_173` → runpy `phase166_168`、`phase187/generate.py`）と
`phase93_98/Local.hlsl`, `phase161_165/Cached.hlsl`, `phase169_173/Dirty.hlsl` は既存
ソースを読み取り専用で参照し、phase409_412 では変更していない。phase397/401/405 に続き
build.ps1 は generate 連鎖込みで一発成功。

## 測定結果（4K 3840×2160, RTX 4070 Ti, D3D12/Diligent, DXC 1.10, frames20, 同一フレーム対差）

`output/ImageAlgebraLab/phase409_412/summary.json`。

| 経路 | mode | p50 ms | p95 ms | min ms | 対差 p50 | 対差 p95 |
|---|---:|---:|---:|---:|---:|---:|
| baseline（blur→glow+unsharp） | 0 | 1.265152 | 1.464576 | 1.216512 | — | — |
| Curves 融合末尾畳込み | 9 | 1.310720 | 1.701888 | 1.209344 | **+0.048640** | +0.423987 |
| Curves 独立第4段 | 8 | 1.864192 | 2.335334 | 1.825792 | **+0.608768** | +1.038797 |

比較: phase187 grade（畳込み −0.011 / 独立 +0.657）、phase397 hue（+0.010 / +0.595）、
phase401 共通 LUT（+0.034 / +0.964）、phase405 彩度（+0.004 / +0.621）。

- **畳込み +0.049 ms は Plan の ±0.2 ms 合否内**。LUT テクスチャ tap が ALU のみの
  hue/sat よりわずかに乗る傾向は phase401 共通 LUT（+0.034）と一貫するが、融合段の
  帯域/キャッシュ支配のもとでは測定ノイズ〜微少。p95 対差 +0.424 と baseline p95 1.46 は
  散発フレームの絶対時間のばらつきで、HANDOVER §4.1 の注意どおり対差 p50 と min で傾向を読む。
- **独立段 +0.609 ms** は Plan の +0.4 ms 超を満たし、全面 read+write に LUT 読出しが
  乗る費用。grade/hue/sat の独立段（+0.595〜0.657）と同規模で、phase401 共通 LUT の
  +0.964 は高振れ回の可能性がある。min 1.825792 は独立 pass でフレーム振れによらず安定。

## 数値検証（reference.py, CPU 倍精度, 4K）

| dump | 経路 | 1e-3 超 | max abs diff | RMS | α max diff | GPU rgb range | LUT |
|---|---|---:|---:|---:|---:|---|---|
| `graded.bin` | 畳込み mode9 | 3760 / 8,294,400 | 0.0041332 | 8.382e-05 | 1.74e-07 | 0.0–1.0 | R/G/B monotone, endpoints 0/1 |
| `graded2.bin` | 独立 mode8 | 3760 / 8,294,400 | 0.0041332 | 8.382e-05 | 1.74e-07 | 0.0–1.0 | R/G/B monotone, endpoints 0/1 |

- 両 dump が同一の max/RMS/α/range を示し、融合畳込みと独立段が同じ glow/unsharp 中間値に
  同じチャンネル別 Curves を適用する等価な経路であることを確認（phase187/397/401/405 と
  同じ folded/independent 一致）。
- 3760 成分（0.045%）の 1e-3 超は、256 エントリのテーブル量子化と `floor(x*255+0.5)` の
  GPU float32 / CPU float64 丸め境界による1エントリずれに限定され、ずれは最大でも
  **1 LUT セルのカーブ変化（傾き ~1.06 × 1/255 ≈ 0.0041）以内**。**1e-2 超は 0**。
  phase401 共通 LUT と同数・同 max 級で、系統的な色変換ミスではなく離散テーブル参照の
  予想誤差。Plan で GPU 実行前に固定した LUT 量子化許容基準（1e-2 超 0、max ≤ 0.006、
  1e-3 超は量子化/丸めの少数、α/非有限なし）に収まる。
- α max diff 1.74e-07 は float32 dump と CPU float64 の α 表現差（0.713 等の非2進数）で、
  hlsl は `float4(cu,c.a)` / `float4(g,c.a)` と α をそのまま pass-through。非有限なし、
  GPU 出力は SDR [0,1]（HDR/負値は clamp）。R/G/B 全カーブが単調増加で端点 0/1。

## 判定

- テクスチャ1 tap の Curves 参照が共通 LUT（phase401）からチャンネル別グレーディングに
  拡張されても、融合段末尾への畳込み費用は p50 対差 +0.049 ms と測定ノイズ〜微少で、
  phase187 の費用機構が ALU 色変換からテクスチャ参照・チャンネル別カーブまで一貫して成立。
- 独立第4段は全面 read+write に LUT 読出しが乗って +0.609 ms 級。効果は融合末尾に畳み込むのが既定。
- Curves は SDR 0..1 定義で、HDR はテーブル端に clamp。HDR トーンマッピング・3D/ハード
  ウェア補間 LUT・主観画質は本 phase の範囲外。

## 未検証

- 3D LUT・ハードウェア線形/3次補間・複雑な色調カーブ・主観画質。
- HDR のトーンマッピングとしての LUT 適用、実写・半透明切り抜き・時間安定。
- 8K での LUT 版新規測定（8K dump 上書き罠のため 4K のみ。phase187/397/401 の傾向からの類推）。
- 製品レンダラ・Artifact/ArtifactCore/ArtifactWidgets への統合、コミット/プッシュ。

## 再現

```powershell
$env:VULKAN_SDK="C:\VulkanSDK\1.4.341.1"
$env:PATH="C:\Users\lagma\AppData\Local\Programs\Python\Python314;C:\VulkanSDK\1.4.341.1\Bin;$env:PATH"
& ./experiments/ImageAlgebraLab/phase409_412/build.ps1
python ./experiments/ImageAlgebraLab/phase409_412/run.py
python ./experiments/ImageAlgebraLab/phase409_412/reference.py ./output/ImageAlgebraLab/phase409_412/graded.bin 3840 2160
python ./experiments/ImageAlgebraLab/phase409_412/reference.py ./output/ImageAlgebraLab/phase409_412/graded2.bin 3840 2160
```

生成物（raw/log/dxil/exe/graded*.bin/summary.json）は `output/ImageAlgebraLab/phase409_412/`
（Git 追跡外）。再現に要る原始は `experiments/ImageAlgebraLab/phase409_412/`。
