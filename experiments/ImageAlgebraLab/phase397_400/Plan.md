# phase397_400 計画：色相回転効果の追加費用と数値検証

**作成:** 2026-12-24

## 目的と対象

研究の第1柱「効果の追加」。phase187（位相226–229）で per-channel affine grade の
追加費用機構（融合段末尾に畳み込むと ~0、独立第4段は全面読み書き）を確定した枠組みに、
非自明な色変換として **Rec.709 luma 保存色相回転** を追加し、同じ2形態で測る。

- 対象: D3D12/Diligent の単独 compute probe（製品レンダラ・子リポジトリには接続しない）。
- 効果: RGB 色ベクトルを Rec.709 の白黒軸 `LUMA=(.2126,.7152,.0722)` 周りに 30°
  （`HUE_ANGLE=0.5235987756 rad`）回す Rodrigues 変換。luma `Y=LUMA·rgb` を保存する。
  HSV 色相環の角度とは定義が異なり、あくまで luma 軸周りの回転である点を明記する。
- 対象外: 製品統合、Artifact/ArtifactCore/ArtifactWidgets の編集、コミット/プッシュ、
  実写・半透明・HDR 写真での主観画質、連続フレーム時間安定性、他の色相角。

## 比較対象と仮説

phase187 と同一の3段構成（blur → glow+unsharp 融合段）と同一チャートを使う。

| 経路 | mode | 内容 |
|---|---|---|
| baseline | 0 | 3段構成、色相変換なし |
| 畳込み | 9 | 融合段の最終ステップに色相回転を追加（段数・dispatch 数は増えない） |
| 独立段 | 8 | baseline の2 dispatch の後に色相回転 pass を1段追加（全面 read+write） |

仮説:
1. 色相回転は cos/sin・外積・内積の per-pixel 演算で grade の gain/lift より演算は多いが、
   phase178/179/187 の「融合段はメモリ帯域律速で演算は全段の 3–13%、畳込み追加は測定ノイズ内」
   から、4K 対差 p50 は ±0.2 ms 以内（phase187 grade 畳込みは −0.011 ms）。
2. 独立段は全面読み書き分の費用（phase187 grade では 4K +0.657 ms、8K +2.922 ms）と同程度に遅い。
3. 両色相出力は CPU 倍精度参照と一致する（phase187 grade の max 3.12e-05 よりは、cos/sin と
   HDR 値 63.73 のため誤差が増えるが、1e-3 超成分は 0、max は 2e-3 以下）。

## 評価素材と画像条件

- phase187/reference.py と同じ合成チャート（RGBA32F、premultiplied、α = 0/0.5/0.713/1、
  HDR ストライプ 63.73 と負値を含む）。外部画像・乱数 seed なし、決定論的生成。
- 解像度: **4K (3840×2160) のみ**。8K は phase187 で独立段/畳込みの費用傾向が既知で、
  かつ 8K probe 実行は graded.bin/graded2.bin を 8K ダンプで上書きし 4K CPU 検証を
  不可能にする既知の罠があるため、新規測定は任意とし本 phase では行わない。
- 色空間・α: 入力は linear premultiplied RGBA32F。色相変換は RGB のみ、α は pass-through。
- 実行条件: Windows / D3D12 / Diligent、RTX 4070 Ti、DXC 1.10（Vulkan SDK 1.4.341.1 の Bin を
  PATH に追加）、clang-cl（SLoc）、既存ビルド `out/build/x64-Debug-Agent-Clang24SLOC` の
  Diligent libs と dxc を使用。製品 CMake/CTest/フルビルドは実行しない。
- 測定: probe の GPU timestamp、frames=20（予熱10フレームは probe 側で捨てる）、
  同一実行・同一フレーム内の mode 0/8/9 対差（paired difference）を主指標とし、
  `summary.json` に p50/p95/min と対差 p50/p95 を保存。行をまたぐ絶対時間比較はしない。

## 数値検証と合否（baseline 取得前に固定、取得後に閾値を動かさない）

- `graded.bin`（畳込み mode 9）と `graded2.bin`（独立段 mode 8）を、reference.py の
  CPU 倍精度 hue pipeline と比較:
  - **1e-3 を超える成分数が 0 / 8,294,400**、max abs diff と RMS を記録、許容 max ≤ 2e-3。
  - α ビット差 0、非有限値 0。
  - CPU 参照側で色相回転前後の luma ドリフト max を出力し、浮動点誤差程度（~1e-6 以下）で
    luma が保存されることを確認。
- 費用の合否:
  - 畳込み対差 p50 が ±0.2 ms 以内なら「融合末尾への畳込みは追加費用が測定ノイズ内」を支持。
  - 独立段が baseline より +0.4 ms 以上遅れ、全面読み書き相当であること。
- これらの実測値・成否を phase397_400/README.md に記録する。未達・未検証はそのまま明示し、
  画質達成や製品統合の完了とは表現しない（IMAGE_EFFECT_RND_EVALUATION_RULES §証跡と完了条件）。

## 手続きと再現

```powershell
$env:VULKAN_SDK="C:\VulkanSDK\1.4.341.1"
$env:PATH="C:\Users\lagma\AppData\Local\Programs\Python\Python314;C:\VulkanSDK\1.4.341.1\Bin;$env:PATH"
& ./experiments/ImageAlgebraLab/phase397_400/build.ps1
python ./experiments/ImageAlgebraLab/phase397_400/run.py
python ./experiments/ImageAlgebraLab/phase397_400/reference.py output/ImageAlgebraLab/phase397_400/graded.bin 3840 2160
python ./experiments/ImageAlgebraLab/phase397_400/reference.py output/ImageAlgebraLab/phase397_400/graded2.bin 3840 2160
```

生成物（raw 入力、log、dxil/exe、graded*.bin、summary.json）は
`output/ImageAlgebraLab/phase397_400/`（Git 追跡外）。再現に要る原始は
`experiments/ImageAlgebraLab/phase397_400/` に置く。

## 既知の罠・運用上の注意

- phase169_173/generate.py は CWD の `probe.cpp` / `lit.hlsl` を runpy(phase166_168) 生成後に
  splice/replace で変形する自己書き換え型だが、phase187 実績では build.ps1 が
  `$lab/probe.cpp`（完成版）を generate 後に output へコピーし、clang-cl は `$lab/probe.cpp`
  （phase397_400 では phase187 からコピーした完成 probe.cpp）をコンパイルする。
  dirty-rect/Rect/Flag 用の Rect.hlsl・generate.py・phase169_173/phase166_168/phase93_98/
  phase161_165/Dirty.hlsl/Local.hlsl/Cached.hlsl は読み取り専用で参照し、**変更しない**。
- 8K の dump は 4K の dump を上書きする。本 phase は 4K のみ run にして 4K dump を確実に検証する。
- `printf` の書式指定子数と引数数の不一致は clang-cl の警告をエラー扱いにして停止する。
- Diligent は PATH 上の `dxcompiler.dll`（Vulkan SDK Bin）で DXIL を検証する。
- シェーダ読込直後の初回起動は PSO 作成が失敗することがある（同一バイナリ再実行で成功）。
  run.py は probe を最大3回再試行する。

## 未検証（完了扱いにしない）

- 実写写真・半透明切り抜き・HDR 素材での色相回転の主観画質と α 境界。
- 連続フレームの時間安定性、他の色相角、HSV 色相環との厳密な対応差。
- 8K での色相版の新規費用測定（phase187 の grade 傾向からの類推にとどめる）。
- 製品レンダラ・Artifact/ArtifactCore/ArtifactWidgets への統合、コミット/プッシュ。
