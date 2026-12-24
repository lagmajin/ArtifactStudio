# phase413_416 記録整理：8K 分離実行と dump/PATH 運用

**作成:** 2026-12-24（事後の証跡整理。新規効果・新規 GPU 検証の事前 Plan ではない）

## 位置づけ

phase401_404 / phase409_412 の Curves LUT harness を 8K で流用した運用測定を、output 実行ディレクトリと
HANDOVER/SUMMARY/AE_METERING_CONTRACT の 2026-12-24 追補から、再現可能な phase ディレクトリとして
`experiments/ImageAlgebraLab/phase413_416/` に整理する文書・ラッパ。新しい hlsl/probe 変更、
CPU 8K 参照一致検証、新規ビルド、製品/子リポジトリ編集、コミット/プッシュは本 phase に含めない。

IMAGE_EFFECT_RND_EVALUATION_RULES の厳密な事前評価計画は、新規効果と新規数値主張に対して適用される。
本 phase は既存効果（phase401/409 で 4K 検証済み）の解像度違いの運用確認で、評価基準・手順・罠は
phase187_191 / phase401_404 / phase409_412 の Plan と HANDOVER §4.1/§6.14/§7 に既に固定・記録されている。
8K の正確な p50 対差と CPU 8K 一致は未実施として残し、取得済みの生 log から読める範囲値だけを
`README.md` に記録して中央値を捏造しない。

## 実行済み証跡（output、Git 外・再生成可能）

- 分離 CWD: `output/ImageAlgebraLab/phase413_416/`（phase409_412 の probe.exe + 全 *.dxil をコピー）。
- 手動コマンド: `probe.exe 7680 4320 10 0 "0,8,9" *> 8k-0.log`（WinPix/Vulkan PATH 前置）。
- rc=0、frame repeat0/1 × t0-9 の20行、`changed 0 rects 0`、`coverage 0.000000`、
  mismatch/failure/diff 行なし、Diligent shutdown stats 正常。
- 生 log は PowerShell `*>` リダイレクトによる UTF-16。値は読めるが bytes パーサには
  `run_8k.py` の subprocess `stdout=wb` 経路（ASCII/UTF-8 bytes）が必要。
- 8K dump 罠: `graded.bin`/`graded2.bin`/`A.bin`/`B.bin`（各 ~530MB 級）が CWD に出る。
  専用 output/phase413_416 で分離し、4K output/phase409_412 を上書きしていない。
- 手動起動の DLL: WinPixEventRuntime/bin/x64 と Vulkan SDK/Bin を PATH 前置しないと
  `0xC0000135 STATUS_DLL_NOT_FOUND`。run_8k.py / phase409 run.py は両方を PATH 追加済み。

## 8K 傾向（生 log の目視範囲、p50 未集計）

mode0 baseline ≈ 5.0–5.46ms（min 4.997）、mode9 LUT 畳込み ≈ 5.13–5.94ms（微少〜散発振れ、
phase187 grade 畳込み +0.116ms と同様に帯域/キャッシュ支配で追加は小さい）、mode8 独立段 ≈ 7.44–8.36ms
（baseline 比 +2.5–2.9ms、phase187 8K 独立 +2.922ms / 8.230ms と再現）。8K は絶対時間と
フレーム間振れが大きく、同一行絶対値で順位を決めない HANDOVER §4.1 の注意が適用される。

## 再現手順（任意・新規 GPU 実行、ユーザー判断）

```powershell
$env:VULKAN_SDK="C:\VulkanSDK\1.4.341.1"
$env:PATH="C:\Users\lagma\AppData\Local\Programs\Python\Python314;C:\VulkanSDK\1.4.341.1\Bin;$env:PATH"
python ./experiments/ImageAlgebraLab/phase413_416/run_8k.py
```

新規ビルドは行わない。probe.exe/dxil は phase409_412 のビルド済み output からコピーする。
製品 CMake/CTest/フルビルド、Artifact/ArtifactCore/ArtifactWidgets/libs の編集、
git add/commit/push/サブモジュール更新は本 phase に含めない。

## 未実施（完了扱いにしない）

- 8K `graded*.bin` の CPU 8K 参照比較、`summary_8k.json` による正確な p50/p95 対差確定。
- hue/LUT/sat の効果別 8K 連続測定、8K の時間安定・実写/半透明/HDR 素材。
- ブラー律速の Nsight Compute 直接計測・phase176 AV probe 修理・barrier/固定費の製品側変更。
- コミット/ブランチ・親子 gitlink・プッシュ、製品/子リポジトリへの実装。
