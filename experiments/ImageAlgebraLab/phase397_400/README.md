# Phase 397–400 色相回転効果の追加費用と数値検証

**最終更新:** 2026-12-24

[事前計画](Plan.md)

phase187（位相226–229）で確定した grade の費用機構（融合段末尾に畳み込むと ~0、独立第4段は全面読み書き）を、非自明な per-pixel 色変換である **Rec.709 luma 保存色相回転**で再確認した。研究の第一柱「効果の追加」の、grade に続く2つ目の実測。

## phase187 からの派生と harness 名の流用

phase397_400 は phase187 の harness（`probe.cpp`, `FusedGrade.hlsl`, `Grade.hlsl`, `Rect.hlsl`, `generate.py`, `build.ps1`, `run.py`, `reference.py`）をコピーし、per-channel affine grade の演算を色相回転に置き換えた変種。probe.cpp / build.ps1 / run.py / dxil 名（`graded.dxil`, `grade.dxil`）/ エントリ（`PairCS`, `GradeCS`）/ マクロ名（`GRADE`, `SKIP`）/ `cbuffer Params {uint2 Size;}` は、phase187 との比較可能性と probe.cpp 無変更のためそのまま保つ。`GRADE` 定義時の挙動が gain/lift ではなく色相回転である点が phase187 からの唯一の効果差。dirty-rect / Rect / Flag / generate 連鎖（`phase169_173/generate.py` → runpy `phase166_168/generate.py`、`phase187/generate.py`）と `phase93_98/Local.hlsl`, `phase161_165/Cached.hlsl`, `phase169_173/Dirty.hlsl` は既存ソースを読み取り専用で参照し、phase397_400 では変更していない。

色相回転の定義: `LUMA=(.2126,.7152,.0722)` の白黒軸 `k=LUMA/|LUMA|` 周りに 30°（`HUE_ANGLE=0.5235987756 rad`）、Rodrigues 回転。軸方向成分を保つため `Y=LUMA·rgb` は不変。HSV 色相環の角度とは定義が異なる。

## 測定結果（4K 3840×2160, RTX 4070 Ti, D3D12/Diligent, DXC 1.10, frames20, 同一フレーム対差）

`output/ImageAlgebraLab/phase397_400/summary.json` の GPU タイムスタンプ中央値。

| 経路 | mode | p50 ms | 対差 p50 ms | 対差 p95 ms |
|---|---:|---:|---:|---:|
| baseline（blur→glow+unsharp） | 0 | 1.264640 | — | — |
| 色相 独立第4段 | 8 | 1.851904 | **+0.594944** | +0.908493 |
| 色相 融合末尾畳込み | 9 | 1.268224 | **+0.009728** | +0.315638 |

phase187 grade と同じ傾向:

- **畳込みは p50 対差 +0.010 ms で測定ノイズ内**（phase187 grade 畳込みは −0.011 ms）。cos/sin・外積・内積という grade より多い演算でも、融合段がメモリ帯域律速であるため追加費用として現れない。
- **独立段は +0.595 ms** で全面 read+write 相当（phase187 grade 独立 +0.657 ms と同規模）。
- p95 対差の振れ（畳込み +0.316 ms）は、phase187 と HANDOVER §4.1 でも記録された散発フレームの絶対時間のばらつき。主指標は同一フレームの p50 対差で、行をまたぐ絶対時間で順位を決めない既存の注意どおり。

## 数値検証（reference.py, CPU 倍精度, 4K）

| dump | 経路 | 1e-3 超成分 | max abs diff | RMS | luma drift max |
|---|---|---:|---:|---:|---:|
| `graded.bin` | 畳込み mode9 | **0 / 8,294,400** | 2.6896e-05 | 1.569e-06 | 8.88e-15 |
| `graded2.bin` | 独立 mode8 | **0 / 8,294,400** | 2.6896e-05 | 1.569e-06 | 8.88e-15 |

- 両経路が同じ CPU 色相 pipeline に同じ誤差で一致（phase187 affine grade の max 3.12e-05 と同程度）。folded と independent は glow/unsharp 後の同じ rgb に同じ hueRotate を適用するため等価。
- luma ドリフト 8.88e-15 は浮動点 epsilon 級で、luma 保存を実証。
- α は hlsl で pass-through（`float4(hu,c.a)` / `float4(g,c.a)`）。RGBA 全チャンネルの max diff に α 不一致は現れておらず、非有限値もない（max/rms と 1e-3 超 0 から）。
- Plan の合否（1e-3 超 0、max≤2e-3、畳込み ±0.2 ms、独立 +0.4 ms 以上）をすべて満たす。

## 判定

- phase187 の費用機構「**段の費用は PerPixel 演算量ではなく段の追加（全面読み書き）で決まり、融合末尾の畳込みは ~0**」が、gain/lift より演算の多い色相回転でも成立した。
- したがって色相回転も融合段末尾に畳み込むのが既定で、独立段は段を独立に差し替える利点と引き換えに全面 RW 費用を扱う形になる。
- luma 保存の色変換が GPU/CPU で浮動点誤差内一致し、luma を epsilon 級で保つ。

## 未検証

- 実写写真・半透明切り抜き・HDR 素材での主観画質と α 境界、連続フレームの時間安定性、他の色相角、HSV 色相環との厳密な対応差。
- 8K での色相版の新規費用測定（phase187 grade 傾向: 畳込み +0.116 ms、独立 +2.922 ms からの類推）。8K probe は graded*.bin を 8K ダンプで上書きするため、本 phase は 4K のみ run。
- 製品レンダラ・Artifact/ArtifactCore/ArtifactWidgets への統合、コミット/プッシュ。

## 再現

```powershell
$env:VULKAN_SDK="C:\VulkanSDK\1.4.341.1"
$env:PATH="C:\Users\lagma\AppData\Local\Programs\Python\Python314;C:\VulkanSDK\1.4.341.1\Bin;$env:PATH"
& ./experiments/ImageAlgebraLab/phase397_400/build.ps1
python ./experiments/ImageAlgebraLab/phase397_400/run.py
python ./experiments/ImageAlgebraLab/phase397_400/reference.py ./output/ImageAlgebraLab/phase397_400/graded.bin 3840 2160
python ./experiments/ImageAlgebraLab/phase397_400/reference.py ./output/ImageAlgebraLab/phase397_400/graded2.bin 3840 2160
```

生成物（raw/log/dxil/exe/graded*.bin/summary.json）は `output/ImageAlgebraLab/phase397_400/`（Git 追跡外）。
