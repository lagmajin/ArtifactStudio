# phase401_404 計画：1D Curves LUT 参照効果の追加費用と数値検証

**作成:** 2026-12-24

## 目的と対象

研究の第1柱「効果の追加」。phase187（affine grade）と phase397_400（色相回転）で
費用機構「融合段末尾の per-pixel 演算は畳込みで ~0、独立第4段は全面読み書き」を
確認した枠組みで、次の境界として **テクスチャ読出しを伴う Curves/LUT 参照**を測る。

- 効果: 256 エントリの 1D カーブ `y = t + 0.06·t·(1−t)`（R=G=B、単調増加）を
  RGBA32F テクスチャとして1枚アップロードし、融合/独立 hlsl から
  `Texture2D.Load`（sampler 不要、nearest、1 tap）で参照する。
- 研究の問い: 追加されるのがレジスタ/ALU 演算ではなく **メモリ/テクスチャ読出し1tap**
  の場合、帯域律速の融合段（phase180 でピーク帯域 ~98%）でも畳込み費用は ~0 か、
  それとも対差に現れるか。独立段は全面 read+write に LUT tap が加わる費用を測る。
- 対象: D3D12/Diligent の単独 compute probe（製品レンダラ・子リポジトリ非接続）。
- 対象外: 3D LUT・ハードウェア補間・複雑な色調カーブの主観評価、HDR トーンマッピング、
  実写/半透明/時間安定、8K 新規測定、製品/子コード実装、コミット/プッシュ。

## LUT の定義と HDR/α の扱い（GPU 実行前に固定）

- Curves は SDR 0..1 トーン域のマッピングとして定義する。入力 rgb は `saturate`/
  `np.clip(0,1)` でテーブル端に clamp され、HDR（>1、チャートの 63.73 ストライプや
  glow 加算）と負値は上端/下端のカーブ値に張り付く。HDR トーンマッピングは本 phase の
  対象外で、通常の Curves ツールが SDR 域で持つ挙動に対応する。
- 適用規則は GPU/CPU で同一: `u=clamp(rgb,0,1)`、
  `idx=clamp(floor(u*255+0.5),0,255)`、`Lut[idx]`。α は pass-through（RGB のみ変換）。
- LUT テーブル値は probe.cpp（C++ float32）と reference.py（float64 生成→比較は float32
  dump 対 float64 参照）で同じ四則式から決定論生成し、外部バイナリ・乱数を使わない。

## 比較対象・素材・条件

phase187/397 と同一の3段構成（blur → glow+unsharp 融合）と同一合成チャート
（RGBA32F、premul、α=0/0.5/0.713/1、HDR 63.73 と負値を含む、外部画像なし・seed なし）。

| 経路 | mode | 内容 |
|---|---|---|
| baseline | 0 | 3段、LUT なし |
| 畳込み | 9 | 融合段末尾に LUT 参照を追加（dispatch 数・段数は増えない） |
| 独立段 | 8 | baseline 2 dispatch の後に LUT pass を1段追加（全面 read+write + LUT tap） |

- 解像度: **4K (3840×2160) のみ**。8K は phase187/397 の費用傾向と dump 上書き罠から
  新規測定せず、phase187 grade（畳込み +0.116ms/独立 +2.922ms）と phase397 hue を類推基準とする。
- 実行条件: Windows / D3D12 / Diligent、RTX 4070 Ti、DXC 1.10（Vulkan SDK Bin を PATH）、
  clang-cl SLoc、既存 `out/build/x64-Debug-Agent-Clang24SLOC` の libs/dxc。
  製品 CMake/CTest/フルビルド・子/製品リポジトリ編集・コミットは行わない。
- 測定: GPU timestamp、frames=20（予熱10は probe 側で破棄）、同一フレーム mode 0/8/9 の
  対差 p50/p95 を主指標、`summary.json` 保存。行をまたぐ絶対時間比較はしない。

## 数値検証と合否（baseline/実行前に固定、取得後に閾値を動かさない）

`graded.bin`（畳込み mode9）と `graded2.bin`（独立 mode8）を reference.py の CPU
LUT pipeline と比較する。hue の連続関数と違い LUT は離散テーブル参照で本質的に量子化・
丸め境界誤差を含むため、phase397 の 2e-3 ではなく LUT 特性に合わせた基準を事前固定する:

- **1e-2 を超える成分数が 0 / 8,294,400**。1e-3 超の成分は LUT 量子化と GPU/CPU の
  floor 境界（`x*255` の float32/float64 差で idx が1セルずれる）による少数画素に限定し、
  その max abs diff は **1 LUT セルのカーブ変化以内（傾き ~1.06 × 1/255 ≈ 0.0042、安全側 0.006）**。
  max/RMS/1e-3 超成分数と、ずれた画素があればその idx・値を記録し、原因を LUT 量子化/丸めと
  特定できること。アルゴリズム（テーブル式・clamp・index 規則）自体は GPU/CPU 同一とする。
- α ビット差 0、非有限値 0、GPU 出力が SDR 域 [0,1] に収まること（HDR は clamp）。
- 費用: 畳込み対差 p50 が ±0.2 ms 以内なら「テクスチャ1tap でも融合末尾畳込みは ~0」を支持。
  独立段は baseline より +0.4 ms 以上遅れ、全面 RW + LUT 読出し相当であること。
- 両 LUT 経路（畳込み/独立）が同じ CPU 参照に同程度の誤差で一致すること。
- 実測値・成否を phase401_404/README.md に記録。未達・未検証はそのまま明示し、製品統合完了とは表現しない。

## 手続きと再現

```powershell
$env:VULKAN_SDK="C:\VulkanSDK\1.4.341.1"
$env:PATH="C:\Users\lagma\AppData\Local\Programs\Python\Python314;C:\VulkanSDK\1.4.341.1\Bin;$env:PATH"
& ./experiments/ImageAlgebraLab/phase401_404/build.ps1
python ./experiments/ImageAlgebraLab/phase401_404/run.py
python ./experiments/ImageAlgebraLab/phase401_404/reference.py ./output/ImageAlgebraLab/phase401_404/graded.bin 3840 2160
python ./experiments/ImageAlgebraLab/phase401_404/reference.py ./output/ImageAlgebraLab/phase401_404/graded2.bin 3840 2160
```

生成物は `output/ImageAlgebraLab/phase401_404/`（Git 追跡外）。再現に要る原始は
`experiments/ImageAlgebraLab/phase401_404/`。

## 既知の罠・運用上の注意

- phase169_173/generate.py は CWD の probe.cpp/lit.hlsl を runpy(phase166_168) 生成後に
  splice 変形する自己書き換え型。phase187/397 実績では build.ps1 が `$lab/probe.cpp`
  （完成版）を generate 後に output へコピーし、clang-cl は `$lab/probe.cpp` をコンパイルする。
  dirty-rect/Rect/Flag/generate 連鎖と phase166_168/169_173/93_98/161_165/Dirty/Local/Cached
  は読み取り専用参照し、**変更しない**。phase397_400 でこの連鎖は一発ビルド成功済み。
- probe.cpp の全 pass は起動時に dxil を fopen ロードし、bind lambda は変数が無いと exit(3)。
  `Lut` 変数は LUT を宣言する i=13（graded/FusedGrade PairCS）と i=14（grade/GradeCS）にだけ
  bind し、Lut を宣言しない他 pass には bind しない。
- 8K dump は 4K を上書きする。本 phase は 4K のみ run。
- `printf` 書式不一致は clang-cl 警告→エラー。dxcompiler.dll は Vulkan SDK Bin を PATH に。
- 初回 PSO 作成失敗は同一バイナリ再実行で成功することがあり、run.py は probe を最大3回再試行。

## 未検証（完了扱いにしない）

- 3D LUT・ハードウェア線形/3次補間、複数カーブ・チャンネル別 LUT、主観画質。
- HDR のトーンマッピングとしての LUT 適用（本 phase は SDR clamp 定義）。
- 実写・半透明・時間安定、8K 新規測定、他の色効果との合成。
- 製品レンダラ・Artifact/ArtifactCore/ArtifactWidgets への統合、コミット/プッシュ。
