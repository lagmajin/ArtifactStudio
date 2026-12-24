# Phase 393–396 計画：正しい premul 素材での mode304 α 重みの弁別 GPU 検証と記録訂正

**作成:** 2026-12-24

## 背景（開始前に確認した証拠）

phase389_392 は「mode304 は premul 入力で α を二重に掛ける（α² 重み）」と主張し、
「半透明・HDR 素材では方式301 を既定のままにできない」と結論づけた。しかし
2026-12-24 のソース精査で、この主張は実測前の段階で以下のように疑わしいことが
分かった（Insight.md 2026-12-24 参照。GPU 非クランプ実値は未確認のまま残す）。

1. **正本の定義は単一 α。** `phase301_305/meter.cu:38,66` と
   `phase301_305/measure.py:24-27`（CUDA）、`phase389_392/tilesum.hlsl:26` +
   `reduce.hlsl:28` と `phase369_372/reference.py:33-35`（D3D12）はすべて
   `y = Σ(premul luma) / Σα`（α>0）で一致する。premul では luma=α·straight なので
   これは α 加重平均を α 1回で計算する式であり、α² ではない。
2. **二重 α は phase389 の offline oracle だけ。** `phase389_392/evaluate.py:32` の
   既定（`weighted_once=False`）は `(luma*alpha).sum()/alpha.sum()` を使う。正本
   `phase369_372/reference.py:35` は `luma.sum()`。正しい単一版は同 evaluate.py:30 の
   代替枝にあるが、既定の合否比較（`:72,:86`）は二重側である。
3. **GPU-CPU 一致は弁別不能（vacuous）だった。** phase389 の mode304 は全素材で
   GPU/二重/単一のゲインが 0.25 のクランプ下にあり（report.json/statistics.json/
   results.json）、probe は最終ゲインしか出力せず非クランプ統計は dump されて
   いない（alphaRamp-304.log:7）。0.8855（二重）と 1.7989（単一）もゲインは
   どちらも 0.25 で、「15/15 一致」は式を検証していない。
4. **検証素材が premul 契約を壊していた。** 正本 chart（`phase369_372/reference.py:23`）
   は RGB=color*a, A=a を返す。`phase389_392/run.py:27-36` は RGB=color*a のまま
   α を `ones` で返し、alphaRamp（`:43-44`）は α を 0→1 ramp に上書きするだけで
   RGB を ramp α で再 premul しない。このため premul luma は ramp α と対応せず、
   非 premul luma 平均 27.385（statistics.json）や単一統計 1.7989 は分母アーティ
   ファクトである。alphaHole も α=0 象限に非ゼロ RGB を残す（run.py:41-42）が、
   全方式とも α マスクでその画素を除外するためゲインへの影響はない（契約上の衛生
   問題で、ゲイン異常の原因ではない）。

## 目的と対象

- **目的:** 出荷 shader（meter.cu 準拠、phase389_392 から verbatim コピー）の
  mode304 が単一式か二重式かを、最終ゲインがクランプで潰れない弁別可能な素材で
  GPU 実測して確定する。あわせて、正しい premul 半透明素材では mode301 と
  mode304 が（straight 色が α で変わらない限り）一致することを確認する。
- **対象:** D3D12（Diligent）+ 既存 probe ハーネス、mode 301/304、合成 premul 素材。
- **対象外:** clamp 範囲 0.25–4.0 / key 0.18 / 既定方式の変更（製品挙動と CUDA
  参照互換に関わり、ユーザー別途承認）。新効果追加、実写半透明/HDR、連続フレーム
  時間安定性、straight 入力契約、非クランプ partial の常時 dump（今回は最終ゲイン
  で弁別できるため probe/shader 改変はしない）。

## 評価素材（外部素材なし、run.py が決定論的に生成）

| 素材 | 定義 | 意図 |
|---|---|---|
| grayRamp | straight gray `C=0.5`、α=`x/(W-1)` の水平 ramp、格納 RGB=`0.5·α`、A=α | 正しい premul 半透明。単一と二重が非クランプで異なる唯一の弁別ケース |
| grayHole | 不透明 gray 0.5、左上 1/4 は α=0 かつ RGB=0 の正しい cutout | phase389 alphaHole の premul 修正版。α=0 除外と 301/304 一致を確認 |

出所・バージョン: 外部画像なし。numpy 決定論生成（seed/乱数なし）、RGBA32F raw、
4K（3840×2160）。生成式は run.py に固定し、再生成可能。

## 画像条件・実行条件

- 入力: 上記 raw、linear premultiplied RGBA32F、4K。設定は mode と frames=10 のみ。
- 環境: Windows、D3D12/Diligent、RTX 4070 Ti、DXC（Vulkan SDK 1.4.341.1 の Bin を
  PATH に追加、probe 実行時の dxcompiler.dll 検証用）、clang-cl は build.ps1 が使用。
- 手順: `build.ps1`（dxc 3 pass + probe.exe ビルド）→ `run.py`（素材生成 +
  probe 実行 + results.json + graded bin 退避）→ `evaluate.py`（CPU 参照と比較、
  report.json、合否）。製品側 CMake/CTest/フルビルドは実行しない（ユーザー許可は
  実験 harness の build.ps1/run.py/probe/evaluate のみ）。

## 評価項目と合否（実行前に固定）

1. **効果の正しさ（mode304 単一 vs 二重）:** grayRamp-304 の GPU ゲインが
   正本単一 CPU 参照 `k_single`（予測 ≈0.36）と最大差 `<1e-4` で一致し、誤った
   二重参照 `k_double`（予測 ≈0.54）との差が `>0.05` であること。これにより
   出荷 shader は単一 premul 加重であり α² ではないと確定する。
2. **301/304 の一致:** 正しい premul で straight 色が α によらない grayRamp と
   grayHole で、GPU の 301 と 304 のゲイン差が `<1e-4`。phase389 の「半透明では
   301 と 304 が一致しない / 301 を既定にできない」が壊れた素材と clamp の
   アーティファクトであり、正しい素材では同じ物体色を推定すると再確認する。
3. **全画素の適用検査:** probe が dump した graded.bin について、RGB が
   `src·gpu_gain` と最大差 `<1e-4`、α ビット差 0、非有限値 0。
4. **grayHole:** cutout 象限（α=0,RGB=0）を除外して y=0.5、ゲイン 0.36。単一/二重は
   α が 0/1 のみなので同値（弁別は grayRamp が担う）。

閾値は baseline 取得後に動かさない。予測 0.36/0.54 は定数 gray と ramp の積分比
（Σa²/Σa ≈ 2/3）による実行前の概算で、正確値は evaluate.py が配列から計算する。

## 未検証（この phase では扱わない）

- 非クランプ partial/y の GPU 直接 readback（最終ゲイン弁別で代替。probe/shader は
  変更しない）。実写の半透明切り抜き・HDR、連続フレーム時間安定性、半透明と色が
  相関する素材での 301 vs 304 の意図的な差（設計上の差であり欠陥ではない）。
- clamp 範囲・key・既定方式の変更可否（製品判断、CUDA 参照互換）。straight 入力を
  製品が mode304 に渡す契約かどうか（現状は premul 前提）。

## 生成物と証跡

素材 raw、`<key>.log`、`results.json`、`report.json`、`graded-*.bin`、dxil/exe は
`output/ImageAlgebraLab/phase393_396/`（Git 追跡外）。ソースは phase389_392 からの
verbatim コピー（probe.cpp/tilesum.hlsl/reduce.hlsl/apply.hlsl）と、この phase の
Plan.md/build.ps1/run.py/evaluate.py のみ。他 phase ディレクトリのコードと測定結果は
改変しない。記録訂正は GPU 実測完了後に phase393_396/README.md と living docs
（索引・HANDOVER/SUMMARY 追記）、phase389_392/README.md への証拠付き訂正ノート
（履歴の数値は消さない）で行う。
