# Phase 413–416 — 8K isolated output-directory run and operational notes

**最終更新:** 2026-12-24

## 位置づけ

新規の hlsl/probe/CPU 検証を伴う効果フェーズではない。phase401_404 / phase409_412 の
Curves LUT harness（probe.cpp・全 dxil・generate/Rect 連鎖を含む phase187/397/401/409 系）を
**8K (7680×4320) で流用した運用・dump 整理**の記録。4K での LUT 数値一致・費用機構は
phase401_404 / phase409_412 が検証済みで、本 phase は 8K の傾向確認と、既知の
「8K dump が 4K を上書きする罠」「手動起動の DLL PATH / リダイレクト形式」を実行ディレクトリ分離で
どう制御するかの証跡を主目的とする。

## 実行証跡（output、Git 外・再生成可能）

- 実行ディレクトリ: `output/ImageAlgebraLab/phase413_416/`
  （phase409_412 の `probe.exe` と全 `*.dxil` をコピーして CWD を分離）。
- コマンド（手動 PowerShell、CWD を output/phase413_416 にして）:
  `.\probe.exe 7680 4320 10 0 "0,8,9" *> 8k-0.log`
  WinPix/Vulkan の PATH 前置が必要（下記）。frames=10、fixture=0、MODES=0,8,9。
- 結果: **rc=0**、`changed 0 rects 0`、`coverage 0.000000 ... us 0.20 0.20`、
  mismatch/failure/diff 行なし、Diligent shutdown stats 正常。frame 行は repeat 0/1 × t0-9 の20行。
- 生 log: `output/ImageAlgebraLab/phase413_416/8k-0.log`。
  注意: 手動の `*>` リダイレクトは PowerShell が **UTF-16** で保存し、表示上 `f r a m e` のように
  文字間スペースが入る。値は読めるが、bytes の frame パーサや summary 集計には、
  `run_8k.py` の subprocess `stdout=wb` 経路（ASCII/UTF-8 bytes）を使うこと。

## 8K の測定範囲（生 log の frame 行から、p50 は未集計）

直接 probe 起動で `summary.json` パーサを通していないため、正確な中央値・対差 p50/p95 は未集計。
log の各 frame の ms[0]=mode0 / ms[8]=独立段 / ms[9]=畳込み の目視範囲のみを記録する（推測で中央値を捏造しない）:

| 経路 | 8K ms 範囲（目視） | phase187 8K 参考 |
|---|---|---|
| mode0 baseline 3段 | 約 5.0–5.46（min 4.997） | 5.410 |
| mode9 LUT 畳込み | 約 5.13–5.94（baseline 比 微少〜+0.5ms 級、散発振れ大） | 5.559（畳込み +0.116ms） |
| mode8 LUT 独立段 | 約 7.44–8.36（baseline 比 +2.5–2.9ms 級） | 8.230（独立 +2.922ms） |

傾向は phase187 grade / phase401 LUT の 4K・8K 結果と一貫: 融合末尾へのテーブル/ALU 追加は
帯域・キャッシュ支配で 8K でも絶対対差が小さく、独立第4段は全面 read+write で 8K の +2.5–2.9ms 級。
8K は絶対時間とフレーム間振れが大きく、同一行の絶対値で順位を決めない HANDOVER §4.1 の注意がそのまま当てはまる。
正確な p50/p95 対差と `summary_8k.json` は `run_8k.py` の bytes log + パーサ経由の再実行時に確定する（未実施）。

## dump 分離と PATH の運用

- **8K dump 罠**: probe は CWD に `graded.bin` / `graded2.bin`（8K では各 ~530MB、A.bin/B.bin も）を
  上書きする。4K output/phase409_412 を汚さないよう、8K は専用の `output/ImageAlgebraLab/phase413_416/`
  で実行した。4K の CPU 一致・量子化検証は phase401_404 / phase409_412 が `graded*.bin` と
  reference.py で実施・記録済みで、8K dump に対する CPU 8K 参照比較は本 phase では行っていない。
- **WinPix/Vulkan DLL PATH**: 手動 powershell で probe.exe を直接起動すると
  `0xC0000135 (STATUS_DLL_NOT_FOUND, -1073741515)` で即終了することがある。
  `out/build/x64-Debug-Agent-Clang24SLOC/WinPixEventRuntime/bin/x64` と
  `C:\VulkanSDK\1.4.341.1\Bin` を PATH 前置すると解消する（phase389/393 Insight の既知事項の再確認。
  run.py / run_8k.py は両方を os.environ['PATH'] に追加済みだが、手動起動では $pix 追加が漏れやすい）。

## 再現手順（任意・新規 GPU 実行）

`run_8k.py` は output/phase409_412 のビルド済み probe.exe/*.dxil を分離 output/phase413_416 に
コピーし（未配置の場合）、WinPix+Vulkan PATH を設定、`probe.exe 7680 4320 10 0 "0,8,9"` を
subprocess bytes ログ（UTF-16 リダイレクトを避ける）で最大3回 retry 実行、frame 行をパースして
`summary_8k.json` に per_mode p50/p95/min と mode0 対差を保存する。

```powershell
$env:VULKAN_SDK="C:\VulkanSDK\1.4.341.1"
$env:PATH="C:\Users\lagma\AppData\Local\Programs\Python\Python314;C:\VulkanSDK\1.4.341.1\Bin;$env:PATH"
python ./experiments/ImageAlgebraLab/phase413_416/run_8k.py
```

ビルド（dxc + 既存 Diligent libs/clang-cl、generate 連鎖）は phase401_404 / phase409_412 の
build.ps1 が実績済みで、本 phase では新規ビルド・hlsl/probe 変更・製品 CMake/CTest・子/製品編集・
コミット/プッシュは行わない。

## 未実施（完了扱いにしない）

- 8K `graded*.bin` の CPU 8K 参照比較、`summary_8k.json` による正確な p50/p95 対差の確定。
- hue/LUT/sat の効果別 8K 連続測定、8K の時間安定・実写/半透明/HDR 素材。
- ブラー律速の Nsight Compute 直接計測・phase176 AV probe 修理・barrier/固定費の製品側変更。
- Artifact / ArtifactCore / ArtifactWidgets への統合、コミット/ブランチ・親子 gitlink・プッシュ。
