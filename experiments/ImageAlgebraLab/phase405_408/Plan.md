# phase405_408 計画：彩度効果の追加費用と数値検証

**作成:** 2026-12-24

## 目的と対象

研究の第1柱「効果の追加」。phase187（affine grade）・phase397_400（色相回転）・
phase401_404（Curves LUT）で確認した費用機構を、最も単純な色変換の1つである
**Rec.709 luma 保存彩度**で再確認する。phase401_404 の Curves がテクスチャ読出しを
含んだのに対し、本 phase は cos/sin・外積・テーブル参照を含まない dot+FMA のみの
per-pixel 演算で、融合畳込み費用の下限に近い例として位置づける。

- 効果: `y = dot(rgb, LUMA3)`, `rgb' = y + SAT·(rgb − y)`（`LUMA3=(.2126,.7152,.0722)`,
  `SATURATION=1.3` を hlsl コンパイル時定数と CPU 参照で共有）。
- luma 保存: `LUMA·rgb' = y + SAT·(Y − y)` かつ `y=Y` なので、任意の SAT で `Y'=Y`。
  phase397 の色相回転と同じく CPU 参照で luma drift を epsilon 級として検証できる。
- 対象: D3D12/Diligent の単独 compute probe（製品レンダラ・子リポジトリ非接続）。
- 対象外: 製品/子コード実装、コミット/プッシュ、主観画質、他 SAT 値、8K、実写/半透明、
  時間安定、3D/高度な色空間変換。

## 比較対象と仮説

phase187/397/401 と同一の3段構成（blur → glow+unsharp 融合）と同一合成チャートを使う。

| 経路 | mode | 内容 |
|---|---|---|
| baseline | 0 | 3段、彩度変換なし |
| 畳込み | 9 | 融合段末尾に彩度演算を追加（段数・dispatch 数は増えない） |
| 独立段 | 8 | baseline 2 dispatch の後に彩度 pass を1段追加（全面 read+write） |

仮説:
1. 彩度は dot・減算・FMA のみで hue の Rodrigues（cos/sin/外積/内積）より単純。
   phase178/179/187/397/401 の「融合段は帯域律速で per-pixel 演算は追加費用として
   現れにくい」から、4K 対差 p50 は ±0.2 ms 以内（phase397 hue +0.010、phase401 LUT +0.034）。
2. 独立段は全面 read+write 分の費用（phase187 grade +0.657、hue +0.595、LUT +0.964 ms）
   と同程度に遅く、+0.4 ms 以上。
3. 両彩度出力は CPU 倍精度参照と一致する。演算が単純でテーブル量子化がないため、
   誤差は hue の 2.69e-05 と同程度以下、1e-3 超成分は 0、max は 2e-3 以下、
   luma drift は浮動点 epsilon 級（~1e-14）を期待。

## 評価素材と画像条件

phase187/397/401 と同じ合成チャート（RGBA32F、premul、α=0/0.5/0.713/1、HDR 63.73 と
負値を含む、外部画像・乱数 seed なし決定論）。解像度は **4K (3840×2160) のみ**。
8K は phase187/397/401 で費用傾向と dump 上書き罠が既知で、本 phase では新規測定しない。
色空間・α: linear premultiplied RGBA32F、彩度は RGB のみ、α は pass-through。
実行条件: Windows / D3D12 / Diligent、RTX 4070 Ti、DXC 1.10（Vulkan SDK Bin を PATH）、
clang-cl SLoc、既存 `out/build/x64-Debug-Agent-Clang24SLOC` の libs/dxc。製品
CMake/CTest/フルビルド・子/製品リポジトリ編集・コミットは行わない。
測定: GPU timestamp、frames=20（予熱10は probe 側で破棄）、同一フレーム mode 0/8/9 の
対差 p50/p95 を主指標、`summary.json` 保存。行をまたぐ絶対時間比較はしない
（HANDOVER §4.1 の散発フレーム注意、対差 p50 と min で傾向を読む）。

## 数値検証と合否（実行前に固定、取得後に閾値を動かさない）

`graded.bin`（畳込み mode9）と `graded2.bin`（独立 mode8）を reference.py の CPU 倍精度
彩度 pipeline と比較:

- **1e-3 超成分が 0 / 8,294,400**、max abs diff と RMS を記録、許容 max ≤ 2e-3。
- α ビット差 0、非有限値 0。
- CPU 参照で彩度前後の luma ドリフト max を出力し、~1e-6 以下（期待 ~1e-14）で
  luma が保存されること。
- 費用: 畳込み対差 p50 が ±0.2 ms 以内なら「融合末尾畳込みは追加費用が測定ノイズ内」を支持。
  独立段が baseline より +0.4 ms 以上遅れ、全面読み書き相当であること。
- 実測値・成否を phase405_408/README.md に記録。未達・未検証はそのまま明示し、
  製品統合完了とは表現しない（IMAGE_EFFECT_RND_EVALUATION_RULES §証跡と完了条件）。

## 手続きと再現

```powershell
$env:VULKAN_SDK="C:\VulkanSDK\1.4.341.1"
$env:PATH="C:\Users\lagma\AppData\Local\Programs\Python\Python314;C:\VulkanSDK\1.4.341.1\Bin;$env:PATH"
& ./experiments/ImageAlgebraLab/phase405_408/build.ps1
python ./experiments/ImageAlgebraLab/phase405_408/run.py
python ./experiments/ImageAlgebraLab/phase405_408/reference.py ./output/ImageAlgebraLab/phase405_408/graded.bin 3840 2160
python ./experiments/ImageAlgebraLab/phase405_408/reference.py ./output/ImageAlgebraLab/phase405_408/graded2.bin 3840 2160
```

生成物は `output/ImageAlgebraLab/phase405_408/`（Git 追跡外）。再現に要る原始は
`experiments/ImageAlgebraLab/phase405_408/`。

## 既知の罠・運用上の注意

- phase169_173/generate.py は CWD の probe.cpp/lit.hlsl を runpy(phase166_168) 生成後に
  splice 変形する自己書き換え型。phase187/397/401 実績では build.ps1 が
  `$lab/probe.cpp`（完成版）を generate 後に output へコピーし、clang-cl は
  `$lab/probe.cpp` をコンパイルする。dirty-rect/Rect/Flag/generate 連鎖と
  phase166_168/169_173/93_98/161_165/Dirty/Local/Cached は読み取り専用参照し、**変更しない**。
  phase397_400/phase401_404 でこの連鎖は一発ビルド成功済み。
- 8K dump は 4K を上書きする。本 phase は 4K のみ run。
- `printf` 書式不一致は clang-cl 警告→エラー。dxcompiler.dll は Vulkan SDK Bin を PATH に。
- 初回 PSO 作成失敗は同一バイナリ再実行で成功することがあり、run.py は probe を最大3回再試行。

## 未検証（完了扱いにしない）

- 主観画質、他の SAT 値・部分適用、実写/半透明/HDR、連続フレーム時間安定性。
- 8K 新規測定（phase187/397/401 の傾向からの類推）。
- 製品レンダラ・Artifact/ArtifactCore/ArtifactWidgets への統合、コミット/プッシュ。
