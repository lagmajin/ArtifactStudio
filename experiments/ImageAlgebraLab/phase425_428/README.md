# Phase 425–428 — sepia / channel-mixer matrix folded into the glow+unsharp kernel

**最終更新:** 2026-12-24

## 位置づけ

研究の第1柱「効果の追加」。phase397_400 色相、phase401_404/409_412 Curves LUT、
phase405_408 彩度、phase417_420 ビネット、phase421_424 ホワイトバランスで確認した費用機構
（融合段末尾の per-pixel 演算は畳込みで ~0、独立第4段は全面読み書き、決定論 ALU/テーブル/行列効果は
GPU/CPU で epsilon〜LUT1セル級一致）を、固定 3×3 色行列の**セピア/チャンネルミキサー**で再確認した。

phase421_424 の LUT/座標/AMOUNT マクロなし ALU harness を雛形に、効果関数だけを置換している。
probe.cpp・Rect.hlsl・generate.py・dirty-rect/Rect/Flag 連鎖と phase166_168/169_173/
93_98/161_165/Dirty/Local/Cached は無改変流用。ファイル/dxil/マクロ名
（FusedGrade.hlsl, Grade.hlsl, graded.dxil, PairCS, GradeCS, GRADE, cbuffer Params{uint2 Size}）
は phase187/397/405/417/421 と同じで、build.ps1/run.py/probe は効果名・出力ディレクトリ以外そのまま動く。

**AE 測光モードとの境界**: これは phase187 grade/correctColor 系のユーザー色効果パイプラインへの
適用であり、phase301_305/365_396 の自動露出測光（meter.cu/reduce.hlsl の gain/clamp/304 統計、
Gray-world balance）の再実測・clamp/key 再設計・304 既定変更ではない。AE 側の追加 GPU 実測は
2026-12-24 の要求判断（現状維持＋契約文書化、別 build/run 明示まで再実測しない）に従い、本 phase では行っていない。

## 効果の定義（GPU/CPU 同一、Plan.md で実行前に固定）

標準セピア/チャンネルミキサーの固定 3×3 行列（乗算/加算 ALU のみ、テクスチャ・乱数・座標・sqrt・
AMOUNT マクロなし）:

```
R' = 0.393 R + 0.769 G + 0.189 B
G' = 0.349 R + 0.686 G + 0.168 B
B' = 0.272 R + 0.534 G + 0.131 B
```

α は pass-through、HDR は clamp せず乗算/加算保持（hue/sat/vignette/WB と同じ）。luma 非保存で
座標/単調 invariant を持たないため、phase417 で誤検出を出した全順序ソート単調 assert や、CPU conv1d
が境界混合する α を生 chart と厳密比較する assert は新設していない。α は hlsl の `float4(rgb, c.a)`
pass で phase405/417/421 と同一経路、α bit 厳密検証は phase393 evaluate.py の ALL PASS（bit 差 0）を
証跡として参照する。

## 4K 実測（RTX 4070 Ti, D3D12/Diligent, DXC 1.10, frames=20, mode 0/8/9 同一フレーム対差）

`output/ImageAlgebraLab/phase425_428/3840-0.log`, `summary.json`（Git 外・再生成可能）。
絶対 ms はフレーム/キャッシュ/熱でばらつくため HANDOVER §4.1 どおり同一行の絶対順位ではなく
対差 p50 と min/傾向で読む。

| 経路 | p50 ms | min ms | 対差 p50 | 対差 p95 |
|---|---:|---:|---:|---:|
| mode0 baseline 3段 | 1.266 | 1.224 | — | — |
| mode9 セピア畳込み | 1.274 | 1.227 | **+0.014 ms** | +0.288 ms（散発振れ） |
| mode8 セピア独立段 | 1.885 | 1.827 | **+0.627 ms** | +0.900 ms |

- 畳込み対差 p50 +0.014ms は ±0.2ms 以内で、固定色行列でも融合末尾畳込み費用は ~0 を支持。
  p95 の振れは phase401/405/409/417/421 と同じく絶対時間のばらつきで、定常追加コストとは読まない。
- 独立第4段は +0.627ms（min 1.827 vs baseline min 1.224）で、全面 read+write 相当。
  phase187 grade +0.657 / hue +0.595 / sat +0.621 / WB +0.617 / vignette +0.730 / LUT +0.964 と同規模。

## CPU 倍精度参照との一致（既存 dump に reference.py を再実行、probe 再ビルド/再 run なし）

`graded.bin`（畳込み mode9）と `graded2.bin`（独立 mode8）を glow+unsharp+sepia の
CPU pipeline（chart は phase187/397/405/417/421 と同一の premul 合成チャート、α 0/0.5/0.713/1、
HDR 63.73 と負値を含む、外部画像・乱数なし）と比較:

```
components over 1e-3: 0 of 8,294,400
max |diff|: 1.330e-05   rms: 8.107e-07   （両 dump 同一）
sepia matrix rows: [[0.393,0.769,0.189],[0.349,0.686,0.168],[0.272,0.534,0.131]]
```

閾値 2e-3 を大幅に下回り、phase397 hue 2.69e-05 / phase417 vignette 2.96e-05 /
phase421 WB 3.69e-05 / phase405 sat 3.84e-05 よりさらに小さい。固定行列の乗算/加算のみで
座標除算・sqrt・テーブル量子化がなく、HDR 63.73 への行列乗算でも誤差は ~1.3e-5 に収まった。
両経路が同じ CPU 参照に同じ誤差で一致。

## 再現手順

```powershell
$env:VULKAN_SDK="C:\VulkanSDK\1.4.341.1"
$env:PATH="C:\Users\lagma\AppData\Local\Programs\Python\Python314;C:\VulkanSDK\1.4.341.1\Bin;$env:PATH"
& ./experiments/ImageAlgebraLab/phase425_428/build.ps1
python ./experiments/ImageAlgebraLab/phase425_428/run.py
python ./experiments/ImageAlgebraLab/phase425_428/reference.py ./output/ImageAlgebraLab/phase425_428/graded.bin 3840 2160
python ./experiments/ImageAlgebraLab/phase425_428/reference.py ./output/ImageAlgebraLab/phase425_428/graded2.bin 3840 2160
```

生成物は `output/ImageAlgebraLab/phase425_428/`（Git 追跡外・再生成可能）。再現に要る原始は
`experiments/ImageAlgebraLab/phase425_428/`。WinPix/Vulkan の PATH 前置なしの手動 probe 起動は
`0xC0000135`（phase389/393/413 の既知 DLL 問題）。手動 `*>` リダイレクトは UTF-16 化するため
bytes log/frame パーサには run.py の subprocess `stdout=wb` を使う。

## 未実施（完了扱いにしない）

- 他の係数・チャンネルミキサー行列・主観画質。
- AE 測光 balance（phase305 Gray world）や clamp/key・304 既定の再 GPU 実測・再設計。
- 実写/半透明/時間安定、8K 新規 CPU 参照、他の色効果との合成。
- 製品レンダラ・Artifact/ArtifactCore/ArtifactWidgets への統合、コミット/ブランチ・親子 gitlink・プッシュ。
