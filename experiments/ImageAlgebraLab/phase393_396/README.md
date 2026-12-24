# Phase 393–396 — 正しい premul 素材による mode304 α 重みの弁別 GPU 検証と phase389-392 の記録訂正

**最終更新:** 2026-12-24

[事前計画](Plan.md)

## 背景と問い

phase389_392（2026-12-17）は、自動露出 mode304 について「premul 入力では luma が
既に α 倍なので α を二重に掛ける（α² 重み）」と主張し、「半透明・HDR 素材では
方式301 を既定のままにできない」と結論づけた。一方、2026-12-24 のソース精査
（Insight.md 2026-12-24 参照）では、正本の定義と offline 検証 oracle が食い違い、
かつ GPU-CPU 一致検証がクランプで弁別不能になっていた。本 phase は、正しく
premultiplied された弁別素材で出荷 shader をそのまま GPU 実測し、mode304 の
重み付けが単一か二重かを確定して記録を訂正する。

## 方法

- `probe.cpp` / `tilesum.hlsl` / `reduce.hlsl` / `apply.hlsl` は phase389_392 から
  **verbatim コピー**。検証対象の出荷 shader と probe を改変しない（非クランプ
  partial の readback は追加せず、最終ゲインで弁別する）。
- 素材は外部画像を使わず、`run.py` が決定論的に生成する 4K RGBA32F premul の2種。

| 素材 | 定義 | 意図 |
|---|---|---|
| grayRamp | straight gray `C=0.5`、α=`x/(W-1)` の水平 ramp、格納 RGB=`0.5·α`、A=α | 正しい premul 半透明。単一式と誤った二重式が非クランプで異なる弁別ケース |
| grayHole | 不透明 gray 0.5、左上 1/4 は α=0 かつ RGB=0 の正しい cutout | phase389 alphaHole の premul 修正版。α=0 除外と 301/304 一致を確認 |

- mode 301/304、frames=10、D3D12 / Diligent / NVIDIA RTX 4070 Ti / DXC 1.10
  （`grayRamp-304.log`）。4K（3840×2160）。
- CPU 参照（`evaluate.py`）: 正本の単一式 `y=Σ premul luma / Σα`（α>0）と、
  phase389 が使った誤った二重式 `y2=Σ(premul luma·α)/Σα` を仮想 oracle として
  併記。mode301 は不透明画素（α>0.99）の unpremul luma 平均。
- 実行: `build.ps1`（dxc 3 pass + probe.exe）→ `run.py`（素材生成 + probe +
  results.json + graded bin 退避）→ `evaluate.py`（report.json、合否）。製品側
  CMake/CTest/フルビルドは実行していない（ユーザー許可は実験 harness のみ）。

## 結果（GPU 実測、`output/ImageAlgebraLab/phase393_396/report.json`）

| 条件 | GPU ゲイン | CPU 単一/301 | 二重 oracle | 差 | graded 検査 |
|---|---:|---:|---:|---|---|
| grayRamp-301 | 0.360000014 | k301 0.360000（y=0.5, n=84,240） | — | diff 1.4e-8 | rgbDiff 7.6e-9 / α bit 0 |
| grayRamp-304 | 0.360000014 | single 0.360000（y=0.5） | double 0.539930（y2=0.33338） | dSingle 1.4e-8 / **gapDouble 0.180** | rgbDiff 7.6e-9 / α bit 0 |
| grayHole-301 | 0.360000014 | k301 0.360000（n=6,220,800） | — | diff 1.4e-8 | rgbDiff 1.5e-10 / α bit 0 |
| grayHole-304 | 0.360000014 | single=double 0.360000（α が 0/1 のみ） | 0.360000 | diff 1.4e-8 | rgbDiff 1.5e-10 / α bit 0 |

301 vs 304 の GPU ゲインは grayRamp・grayHole とも 0.360000014 で一致
（`agree=true`）。graded 全画素で RGB 最大差 ≤7.6e-9、α bit 差 0、非有限値 0。
`ALL PASS`（evaluate.py exit 0）。

## 判定 396

1. **出荷 mode304 は単一 premul 加重であり、α² バグは出荷コードに無い。**
   grayRamp-304 の GPU ゲイン 0.360000014 は正本の単一式 0.36（diff 1.4e-8）に
   一致し、誤った二重式の 0.539930 とは 0.180 離れる。正本定義
   `Σ premul luma / Σα` は CUDA（`phase301_305/meter.cu:38,66`、
   `measure.py:24-27`）と D3D12（`tilesum.hlsl:26`、`reduce.hlsl:28`、
   `phase369_372/reference.py:33-35`）の4系統で一致する。premul 入力では
   luma=α·straight なので、この式は α 加重平均を α 1回で計算している。
2. **phase389 の「2.03× / 0.8855 vs 1.7989 / α²」は複合アーティファクトで、
   出荷コードの欠陥証拠ではない。** (a) 二重式 `Σ(luma·α)/Σα` は phase389
   `evaluate.py:32` の既定 oracle だけに存在し、正本には無い。正しい単一版は同
   `evaluate.py:30` の `weighted_once=True` 枝だったが、既定の合否比較
   （`:72,:86`）は二重側だった。(b) alphaRamp 素材は RGB が ramp α で再 premul
   されておらず（`phase389_392/run.py:36` が α=ones、`:43-44` が α 上書きのみ）、
   0.8855/1.7989/非 premul luma 27.4 は不整合素材と分母のアーティファクトである。
   (c) 全 mode304 ゲインが 0.25 にクランプされ、非クランプ統計も dump されて
   いなかったため、「15/15 一致」は二つの式を弁別できていなかった（vacuous）。
3. **正しく premul された半透明素材では 301=304。** grayRamp/grayHole で両方式とも
   0.360000 で一致し、phase389 の「半透明では 301 と 304 が一致せず 301 を既定に
   できない」は壊れた素材とクランプによる見かけ上のものだった。ただし、半透明領域の
   物体色が不透明部と異なる素材（色が α と相関する場合）では、不透明画素だけを
   見る 301 と全 α 加重の 304 は設計上異なりうる。それは欠陥ではなく統計対象の
   違いであり、phase389 の alphaRamp は premul 不整合なしにはその相関を作れて
   いなかった。
4. **clamp 0.25–4.0 と key 0.18 は CUDA 参照から継承した意図的な安全範囲。** 明るい
   合成チャート（平均 luma 0.90–0.95、HDR 63/363）で下限 0.25 に張り付くのは
   その設計どおりで、phase389-392 が新たに発見した D3D12 側の不具合ではない。
   実写4点（phase373_376、α=1）では方式301 が妥当な既定候補で、302/305 に実画像
   上の破綻があった。clamp/key/既定値の変更は製品挙動と CUDA 参照互換に関わる
   製品判断であり、不整合で極端な phase389 素材ではその必要性は確立されていない
   （本 phase では変更しない）。
5. **alphaHole の α=0/RGB≠0 は premul 契約上の衛生問題。** ただし全方式とも α
   マスクで当該画素を除外するためゲインへの影響は無かった。grayHole では正しく
   RGB=0,A=0 の cutout で y=0.5、ゲイン 0.36 を確認した。

## 実写実測による clamp/key の裏取り（phase373_376 の既存 GPU 測定値）

phase389_392 が「明るい素材では下限 0.25 に張り付き方式301 が効かない、clamp/key の
再設計が必要」としたのは、平均 luma 0.90–0.95・HDR ストライプ（63.73、×8 で 363）・
負値を含む極端な合成ストレスチャートでの話だった。実写4点（phase373_376、α=1、
sRGB 逆変換の線形 Rec.709、768×512 前後、D3D12 実測）の `report.json`
（`output/ImageAlgebraLab/phase373_376/report.json`、20方式 GPU-CPU 全合格・α bit 差 0・
非有限 0）では、分布と clamp の効き方が逆で、AE は暗い実写を持ち上げる方向で動いていた。
本表は同 report.json の 301/304 エントリから読んだ既存測定値の再集計で、新規の
ビルド・GPU 実行は行っていない（読み取り専用の横断分析）。

| 実写 | 平均 luma 前 | 301/304 GPU ゲイン | 0.18/y 目標 | クランプ | 平均 luma 後 | 1超 / 負値 |
|---|---:|---:|---:|---|---:|---|
| portrait | 0.133663 | 1.346666932 | 1.347 | なし | 0.180000 | 1.19% / 0 |
| forest | 0.122671 | 1.467342138 | 1.467 | なし | 0.180000 | 5.91% / 0 |
| neon | 0.072233 | 2.491934061 | 2.492 | なし（<4.0） | 0.180000 | 7.27% / 0 |
| night | 0.029749 | 4.000000000 | 6.050 | **上限 4.0** | 0.118995 | 1.80% / 0 |

- 実写の線形 luma 平均は 0.030–0.134 で、必要ゲインは 1.35–6.05。**下限 0.25（最大4倍の
  減光）が bind した実写は 0/4**。上限 4.0 が bind したのは極端な暗部 night（平均 0.030、
  目標 6.05）の1件だけで、暗部ノイズの増幅を抑える意図的な安全上限である。それでも
  0.030→0.119 に持ち上がり、1超 1.80%・負値 0・α bit 差 0 で、phase373_376 の目視審査は
  301/304 を「顔・窓・枝葉の detail を保ち全体を持ち上げ、破綻なし」と記録した（302 の
  窓 highlight 白飛び 27.4%/12.3%、305 の夜景空の緑紫反転と対照的）。
- 301 と 304 は α=1 の実写ではゲイン配列が完全に同一（report.json の全4点で
  1.346666932 / 1.467342138 / 2.491934061 / 4.0）。phase373 README:75-77 の
  「α が 0/0.5/0.713/1 の4値」という親記述は合成 chart からの混入で、実写は α=1
  （同 README:14 と report.json の α bit 差 0 が裏取り）。301≡304 の測定結果には影響しない。
- したがって継承 clamp [0.25, 4.0] と key 0.18 は、検証済み実写域（ゲイン 1.35–4.0）
  に対しては意図どおりの安全範囲であり、phase389 の極端 HDR チャートだけを根拠に
  「301 既定不可 / clamp 再設計が必要」とするのは過剰一般化だった。mode304 の単一 premul
  加重確認（phase393_396）と合わせ、自動露出の既定 301 と継承 clamp は通常の実写域では
  そのままでよい実測証拠が得られた。
- 残るのは不具合ではなく製品/契約の新機能判断: (1) HDR・highlight 支配的コンテンツでの
  highlight-aware 測光・より柔らかい床・tone mapping（CUDA 参照互換を含む）、(2) 大半が
  透明なレイヤーでの 301（不透明画素のみ）と 304（α 加重）の設計上の差と製品意図、
  (3) 製品が mode304 に straight 非 premul を渡すかの入力契約（meter は他方式を `/p.w`
  で unpremul する premul 前提）。いずれも phase389 の壊れた ramp では解けず、正しい
  premul 半透明素材・実写切り抜き・製品側の意図が必要で、ユーザー判断と追加 GPU 実験の許可が要る。

## 未検証

- 旧 alphaRamp 素材の非クランプ partial/y の GPU 直接 readback（最終ゲインでの
  弁別と正本ソースの一致により代替。probe/shader は変更していない）。
- 実写の半透明切り抜き・HDR 写真、連続フレームの時間安定性、色-α 相関素材での
  301/304 の意図的な差の実測。
- clamp 範囲・key・既定方式の再設計と製品への適用（ユーザーの製品判断待ち、CUDA
  参照互換）。製品入力が premul か straight かの契約（meter は他方式が `/p.w` で
  unpremul する premul 前提）。

## 再現

```powershell
$env:VULKAN_SDK="C:\VulkanSDK\1.4.341.1"
$env:PATH="C:\Users\lagma\AppData\Local\Programs\Python\Python314;C:\VulkanSDK\1.4.341.1\Bin;$env:PATH"
& ./experiments/ImageAlgebraLab/phase393_396/build.ps1
python experiments/ImageAlgebraLab/phase393_396/run.py
python experiments/ImageAlgebraLab/phase393_396/evaluate.py
```

素材 raw、`<key>.log`、`results.json`、`report.json`、`graded-*.bin`、dxil/exe は
`output/ImageAlgebraLab/phase393_396/`（Git 追跡外）。環境は Windows / D3D12 /
RTX 4070 Ti / DXC 1.10 / Python 3.14 + numpy。

## 記録訂正の反映先

- 本 README と `report.json`（新規 phase393_396）。
- 根 `experiments/ImageAlgebraLab/README.md` の索引に phase389-392 と phase393-396 を追加。
- `phase389_392/README.md` 末尾に訂正ノートを追加（元の測定値と 2026-12-17 の記述は履歴として保存し、消さない）。
- `HANDOVER_2026-12-15.md` / `SUMMARY_2026-12-15.md` に 2026-12-24 追補。
- `phase389_392/Plan.md` の「二重 α の疑点」は測定前の仮説記録なので変更しない（phase393_396 で実測検証され棄却されたことを本 README と訂正ノートに記録）。
