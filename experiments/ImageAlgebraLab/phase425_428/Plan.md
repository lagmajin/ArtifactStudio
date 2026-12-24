# phase425_428 計画：セピア/チャンネルミキサー効果の追加費用と数値検証

**作成:** 2026-12-24

## 目的と対象

研究の第1柱「効果の追加」。phase397_400 色相、phase401_404/409_412 Curves LUT、
phase405_408 彩度、phase417_420 ビネット、phase421_424 ホワイトバランスで、融合段末尾の
per-pixel 演算は畳込みで ~0、独立第4段は全面読み書き、決定論 ALU/テーブル/行列効果は
GPU/CPU で epsilon〜LUT1セル級一致、を確認した。色調整の基本的な固定 3×3 色行列として
**セピア/チャンネルミキサー**を測る。

- 効果: 標準セピア係数
  `R'=0.393R+0.769G+0.189B`, `G'=0.349R+0.686G+0.168B`, `B'=0.272R+0.534G+0.131B`。
  テクスチャ・乱数・座標・sqrt・AMOUNT マクロを使わない乗算/加算 ALU のみ。α は pass-through、
  HDR は clamp せず乗算/加算保持（hue/sat/vignette/WB と同じ）。
- **AE 測光モードとの境界**: これは phase187 grade/correctColor 系のユーザー色効果パイプラインへの
  適用であり、phase301_305/365_396 の自動露出測光（meter.cu/reduce.hlsl の gain/clamp/304 統計、
  Gray-world balance）の再実測・clamp/key 再設計・304 既定変更ではない。AE 側の追加 GPU 実測は
  2026-12-24 の要求判断（現状維持＋契約文書化、別 build/run 明示まで再実測しない）に従い本 phase では行わない。
- 対象: D3D12/Diligent の単独 compute probe（製品レンダラ・子リポジトリ非接続）。
- 対象外: 他の行列/係数・チャンネルミキサーの主観評価、AE 測光への統合、HDR トーンマッピング、
  実写/半透明/時間安定、8K 新規 CPU 測定（8K 運用は phase413_416 で分離・傾向記録済み）、
  製品/子コード実装、コミット/プッシュ。

## 比較対象・素材・条件

phase187/397/405/417/421 と同一の3段構成（blur → glow+unsharp 融合）と同一合成チャート
（RGBA32F、premul、α=0/0.5/0.713/1、HDR 63.73 と負値を含む、外部画像なし・seed なし）。

| 経路 | mode | 内容 |
|---|---|---|
| baseline | 0 | 3段、セピアなし |
| 畳込み | 9 | 融合段末尾にセピア行列を追加（dispatch 数・段数は増えない） |
| 独立段 | 8 | baseline 2 dispatch の後にセピア pass を1段追加（全面 read+write） |

- 解像度: **4K (3840×2160) のみ**。8K は phase187/401/413 の費用・dump 分離運用と既知の
  上書き罠から新規 CPU 参照は行わない。
- 実行条件: Windows / D3D12 / Diligent、RTX 4070 Ti、DXC 1.10（Vulkan SDK Bin を PATH）、
  clang-cl SLoc、既存 `out/build/x64-Debug-Agent-Clang24SLOC` の libs/dxc。
  製品 CMake/CTest/フルビルド・子/製品リポジトリ編集・コミットは行わない。
- 測定: GPU timestamp、frames=20（予熱10は probe 側で破棄）、同一フレーム mode 0/8/9 の
  対差 p50/p95 を主指標、`summary.json` 保存。行をまたぐ絶対時間比較はしない（HANDOVER §4.1）。

## 数値検証と合否（baseline/実行前に固定、取得後に閾値を動かさない）

`graded.bin`（畳込み mode9）と `graded2.bin`（独立 mode8）を reference.py の CPU
glow+unsharp+sepia pipeline と比較する。乗算/加算のみでテーブル量子化・座標除算・sqrt がなく、
phase397 hue の Rodrigues 行列（max 2.69e-05）や WB/vignette/sat と同程度の一致を期待する。

- **1e-3 を超える成分数が 0 / 8,294,400**、max abs diff は安全側 **2e-3** 以内。
  max/RMS/over1e-3 を記録する。
- セピアは luma 非保存で座標/単調 invariant を持たない。phase417 で誤検出を出した脆い
  全順序ソート単調 assert や、CPU conv1d が境界混合する α を生 chart と厳密比較する assert は
  新設しない。α は hlsl の `c.a` pass（phase405/417/421 と同一経路）で、α bit 厳密検証は
  phase393 evaluate.py の ALL PASS（bit 差 0）を証跡として参照する。
- 費用: 畳込み対差 p50 が ±0.2ms 以内なら「固定色行列でも融合末尾畳込みは ~0」を支持。
  独立段は baseline より +0.4ms 以上遅れ、全面 RW 相当であること。
- 両経路（畳込み/独立）が同じ CPU 参照に同程度の誤差で一致すること。
- 実測値・成否を phase425_428/README.md に記録。未達・未検証はそのまま明示し、製品統合完了とは表現しない。

## 手続きと再現

```powershell
$env:VULKAN_SDK="C:\VulkanSDK\1.4.341.1"
$env:PATH="C:\Users\lagma\AppData\Local\Programs\Python\Python314;C:\VulkanSDK\1.4.341.1\Bin;$env:PATH"
& ./experiments/ImageAlgebraLab/phase425_428/build.ps1
python ./experiments/ImageAlgebraLab/phase425_428/run.py
python ./experiments/ImageAlgebraLab/phase425_428/reference.py ./output/ImageAlgebraLab/phase425_428/graded.bin 3840 2160
python ./experiments/ImageAlgebraLab/phase425_428/reference.py ./output/ImageAlgebraLab/phase425_428/graded2.bin 3840 2160
```

生成物は `output/ImageAlgebraLab/phase425_428/`（Git 追跡外・再生成可能）。再現に要る原始は
`experiments/ImageAlgebraLab/phase425_428/`。

## 既知の罠・運用上の注意

- phase169_173/generate.py は CWD の probe.cpp/lit.hlsl を runpy(phase166_168) 生成後に
  splice 変形する自己書き換え型。build.ps1 は `$lab/probe.cpp`（完成版）を generate 後に
  output へコピーし、clang-cl は `$lab/probe.cpp` をコンパイルする。
  dirty-rect/Rect/Flag/generate 連鎖と phase166_168/169_173/93_98/161_165/Dirty/Local/Cached
  は読み取り専用参照し、**変更しない**。phase397/401/405/409/417/421 でこの連鎖は一発ビルド成功済み。
- probe.cpp の全 pass は起動時に dxil を fopen ロードし、bind lambda は変数が無いと exit(3)。
  セピアは新規 SRV/テクスチャ/座標/AMOUNT 変数を追加しない（Params/Background/Output と既存 id のみ）。
- 8K dump は 4K を上書きする。本 phase は 4K のみ run。手動 PowerShell `*>` リダイレクトは
  UTF-16 化するため bytes log/frame パーサには run.py の subprocess `stdout=wb` を使う。
- 手動 probe 起動で `0xC0000135` が出たら WinPixEventRuntime/bin/x64 と Vulkan SDK/Bin を PATH 前置。
- `printf` 書式不一致は clang-cl 警告→エラー。dxcompiler.dll は Vulkan SDK Bin を PATH に。
- 初回 PSO 作成失敗は同一バイナリ再実行で成功することがあり、run.py は probe を最大3回再試行。

## 未検証（完了扱いにしない）

- 他の係数・チャンネルミキサー行列・主観画質。
- AE 測光 balance（phase305 Gray world）や clamp/key・304 既定の再 GPU 実測・再設計。
- 実写/半透明/時間安定、8K 新規 CPU 参照、他の色効果との合成。
- 製品レンダラ・Artifact/ArtifactCore/ArtifactWidgets への統合、コミット/ブランチ・親子 gitlink・プッシュ。
