# phase417_420 計画：座標依存ビネット効果の追加費用と数値検証

**作成:** 2026-12-24

## 目的と対象

研究の第1柱「効果の追加」。phase397_400 色相、phase401_404/409_412 Curves LUT、
phase405_408 彩度で、融合段末尾の per-pixel 演算は畳込みで ~0、独立第4段は全面読み書き、
luma 保存色変換は GPU/CPU で epsilon 級一致、を確認した。次に **座標と画面サイズに依存する
決定論的 per-pixel 効果**としてビネットを測る。

- 効果: NDC `ndc=(id.xy/Size - 0.5)*2`、`d2=dot(ndc,ndc)`、周辺減光
  `factor = 1 - VIGNETTE_AMOUNT*d2`（AMOUNT=0.25）を rgb に乗算。中心 factor=1、
  隅の d2≈2 で factor≈0.5。テクスチャ参照・乱数・外部リソースなし、sqrt/smoothstep なしの
  多項式 ALU のみ。α は pass-through。
- 色相/彩度と違い **luma 非保存**（乗算で周辺 Y が下がる）。drift 検査は適用せず、
  中心不変・factor 範囲 [1-2·AMOUNT, 1]・半径非増加・α 保持を CPU 参照の性質検査とする。
- HDR チャート（63.73 ストライプ・負値・glow 加算）にも clamp せず乗算する。これは
  hue/sat/grade が HDR を保持した扱いと同じで、SDR Curves LUT の saturate/clamp 定義とは異なる。
- 対象: D3D12/Diligent の単独 compute probe（製品レンダラ・子リポジトリ非接続）。
- 対象外: 他の AMOUNT/カーブ、アスペクト補正・sqrt/smoothstep 版、主観画質、実写/半透明/時間安定、
  8K 新規 CPU 測定（8K 運用は phase413_416 で分離・傾向記録済み）、製品/子コード実装、コミット/プッシュ。

## 比較対象・素材・条件

phase187/397/405 と同一の3段構成（blur → glow+unsharp 融合）と同一合成チャート
（RGBA32F、premul、α=0/0.5/0.713/1、HDR 63.73 と負値を含む、外部画像なし・seed なし）。

| 経路 | mode | 内容 |
|---|---|---|
| baseline | 0 | 3段、ビネットなし |
| 畳込み | 9 | 融合段末尾にビネット乗算を追加（dispatch 数・段数は増えない） |
| 独立段 | 8 | baseline 2 dispatch の後にビネット pass を1段追加（全面 read+write） |

- 解像度: **4K (3840×2160) のみ**。8K は phase187/401/413 の費用・dump 分離運用と既知の
  上書き罠から新規 CPU 参照は行わず、phase187/401/405 の傾向と phase413_416 の分離 log を参照。
- 実行条件: Windows / D3D12 / Diligent、RTX 4070 Ti、DXC 1.10（Vulkan SDK Bin を PATH）、
  clang-cl SLoc、既存 `out/build/x64-Debug-Agent-Clang24SLOC` の libs/dxc。
  製品 CMake/CTest/フルビルド・子/製品リポジトリ編集・コミットは行わない。
- 測定: GPU timestamp、frames=20（予熱10は probe 側で破棄）、同一フレーム mode 0/8/9 の
  対差 p50/p95 を主指標、`summary.json` 保存。行をまたぐ絶対時間比較はしない（HANDOVER §4.1）。

## 数値検証と合否（baseline/実行前に固定、取得後に閾値を動かさない）

`graded.bin`（畳込み mode9）と `graded2.bin`（独立 mode8）を reference.py の CPU
glow+unsharp+vignette pipeline と比較する。座標除算・乗算の float32/float64 差と HDR 値への
乗算を含むが、多項式のみでテーブル量子化はないため phase397/405 と同程度を期待する。

- **1e-3 を超える成分数が 0 / 8,294,400**、max abs diff は安全側 **2e-3** 以内。
  max/RMS/over1e-3 を記録し、ずれがあれば座標正規化の float32/float64 差と特定できること。
- α は hlsl の `c.a` pass-through で保持、非有限値 0。ビネットは HDR を clamp しないため
  SDR [0,1] 収まりは合否に使わない（LUT phase401 の固有基準）。
- CPU 性質検査: 中心 factor≈1、factor が [1−2·AMOUNT, 1]、半径非増加、α 保持。
- 費用: 畳込み対差 p50 が ±0.2ms 以内なら「座標 ALU でも融合末尾畳込みは ~0」を支持。
  独立段は baseline より +0.4ms 以上遅れ、全面 RW 相当であること。
- 両経路（畳込み/独立）が同じ CPU 参照に同程度の誤差で一致すること。
- 実測値・成否を phase417_420/README.md に記録。未達・未検証はそのまま明示し、製品統合完了とは表現しない。

## 手続きと再現

```powershell
$env:VULKAN_SDK="C:\VulkanSDK\1.4.341.1"
$env:PATH="C:\Users\lagma\AppData\Local\Programs\Python\Python314;C:\VulkanSDK\1.4.341.1\Bin;$env:PATH"
& ./experiments/ImageAlgebraLab/phase417_420/build.ps1
python ./experiments/ImageAlgebraLab/phase417_420/run.py
python ./experiments/ImageAlgebraLab/phase417_420/reference.py ./output/ImageAlgebraLab/phase417_420/graded.bin 3840 2160
python ./experiments/ImageAlgebraLab/phase417_420/reference.py ./output/ImageAlgebraLab/phase417_420/graded2.bin 3840 2160
```

生成物は `output/ImageAlgebraLab/phase417_420/`（Git 追跡外）。再現に要る原始は
`experiments/ImageAlgebraLab/phase417_420/`。

## 既知の罠・運用上の注意

- phase169_173/generate.py は CWD の probe.cpp/lit.hlsl を runpy(phase166_168) 生成後に
  splice 変形する自己書き換え型。build.ps1 は `$lab/probe.cpp`（完成版）を generate 後に
  output へコピーし、clang-cl は `$lab/probe.cpp` をコンパイルする。
  dirty-rect/Rect/Flag/generate 連鎖と phase166_168/169_173/93_98/161_165/Dirty/Local/Cached
  は読み取り専用参照し、**変更しない**。phase397/401/405/409 でこの連鎖は一発ビルド成功済み。
- probe.cpp の全 pass は起動時に dxil を fopen ロードし、bind lambda は変数が無いと exit(3)。
  ビネットは新規 SRV/テクスチャ変数を追加しない（Params/Background/Output/id/Size のみ）。
- 8K dump は 4K を上書きする。本 phase は 4K のみ run。手動 PowerShell `*>` リダイレクトは
  UTF-16 化するため、bytes log と frame パーサには run.py の subprocess `stdout=wb` を使う。
- 手動 probe 起動で `0xC0000135` が出たら WinPixEventRuntime/bin/x64 と Vulkan SDK/Bin を PATH 前置。
- `printf` 書式不一致は clang-cl 警告→エラー。dxcompiler.dll は Vulkan SDK Bin を PATH に。
- 初回 PSO 作成失敗は同一バイナリ再実行で成功することがあり、run.py は probe を最大3回再試行。

## 未検証（完了扱いにしない）

- 他の AMOUNT・アスペクト補正・sqrt/smoothstep/楕円版ビネット、主観画質。
- 実写・半透明・時間安定、8K 新規 CPU 測定、他の色効果との合成。
- 製品レンダラ・Artifact/ArtifactCore/ArtifactWidgets への統合、コミット/プッシュ。
