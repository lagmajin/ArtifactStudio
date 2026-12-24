# 自動露出（AE）測光の入力・方式契約 — 研究仕様 2026-12-24

**最終更新:** 2026-12-24

位置づけ: phase301_305 の CUDA 正本（`meter.cu`, `measure.py`, `reference.py`）、phase365_396 の D3D12/Diligent 実装・実測、phase373_376 の実写4点、phase389_396 の半透明/HDR と「mode304 二重 α」誤診の訂正、および 2026-12-24 のユーザー要求判断（**現状維持＋契約文書化**）に基づく研究側の仕様まとめ。`RULE_SELECTION.md`（矩形/全面の経路選択規則）と並ぶ ImageAlgebraLab 直下の研究 spec で、製品/子リポジトリ（Artifact / ArtifactCore / ArtifactWidgets / libs）のコードを変更・コミットするものではない。製品側への実装は別途明示指示が必要で、本書はその判断材料と契約の正を研究記録として残す。

## 1. 入力契約

- 画像は **直近（premultiplied）RGBA32F**、チャンネル順 R,G,B,A、画素あたり16 byte、行ピッチは `w*16`。`Texture2D<float4>` / `RWTexture2D<float4>` と CUDA `float4*` のいずれも同じレイアウト。
- premul では格納 RGB が被覆率 α を既に乗せた色 `(r·a, g·a, b·a)`。luma は格納 RGB からそのまま `Y = 0.2126 R + 0.7152 G + 0.0722 B` で計算する（`meter.cu:29-31`, `tilesum.hlsl` 冒頭, `phase369_372/reference.py:11` の `weights=[.2126,.7152,.0722]`）。
- 不透明判定と α の扱いは方式で分かれる（§3, §4）。301/302/303/305 は `p.w > 0.99` の不透明画素だけを数え、unpremul 色が必要なら `Y/p.w`、`p.rgb/p.w` で α を割る。304 は `p.w > 0` の全被覆画素を α 加重で使い、`p.w` が 0 の完全透明は count しない（`meter.cu:37-46`, `tilesum.hlsl:25-34`, `reduce.hlsl:23-33`）。
- α=0 の画素の RGB は premul では 0 が正しい。phase389 の alphaHole 素材は α=0 象限に非ゼロ RGB を残していたが、全方式とも α マスクで除外するためゲインには影響しなかった（契約上の衛生問題で、premul cutout は RGB=0, A=0 が正）。
- **straight（非 premul）入力はこの測光カーネルの契約外**。製品境界で入力が premul か straight かを確定し、straight なら premul への明示変換（または測光側での一貫した unpremul/加重定義）が必要。製品/子側の入力経路と所有権は未確認で、研究側では premul を前提とする（phase389_392 Plan の注意、phase393_396 報告）。
- HDR 値（>1、負値、63.73/363.52 のストライプ）と SDR 0..1 トーン域は別の扱い。Curves/LUT 効果は SDR 定義で `saturate`/`clip(0,1)` を使うが、AE 測光は HDR をそのまま統計に含める（§5）。

## 2. ゲイン・キー・クランプと α 不変

- 共通キー `key=0.18`、ゲイン範囲 `[gain_min=0.25, gain_max=4.0]`、ゼロ除算保護 `max(level, 0.001)`。
- 301/302/303/304 の最終ゲインは `k = clamp(0.18 / max(level, 0.001), 0.25, 4.0)` を R=G=B に、A=1 で出力する（`meter.cu:65-71`, `reduce.hlsl:27-33`, `measure.py:32`）。
- 305 Gray world だけは色成分ごとの balance `clamp(Y / max(0.001, channel_mean), 0.5, 2.0)` を R/G/B に適用し、luma スカラーゲインではない（`meter.cu:52-54,62-64`, `reduce.hlsl:9,24-26`）。
- 適用パスは RGB のみにゲインを乗じ α を不変に保つ: `dst.rgb = src.rgb * gain; dst.a = src.a`（`meter.cu:74-80` applyGain, `apply.hlsl:9-14`, phase365_368 以降一貫）。
- 有効な被覆/統計が無い場合（部分和の α または count が 0、`a.w==0`）はゲインを 1,1,1,1 とする（`meter.cu:61`, `reduce.hlsl:23`, `tilesum.hlsl`/`reduce.hlsl` の count 0 分岐）。

## 3. 5測光方式の定義と実写での適性

CUDA 正本（`phase301_305/meter.cu`, `measure.py:18-32`）と D3D12 実装（`phase369_372/tilesum.hlsl`, `reduce.hlsl`, `reference.py`）は同一定義で、phase369_396 で CPU 倍精度と 4K/8K・実写・半透明/HDR の全条件が一致した（max は ~1e-5〜1e-6、α bit 差 0、非有限 0。phase373_376, phase389_396, phase393_396）。

| 方式 | 統計対象 | 定義（正本） | 実写4点・合成での挙動と適性 |
|---|---|---|---|
| 301 平均 | `p.w>.99` の不透明画素 | `Y=luma/p.w` の平均 → `0.18/mean` を clamp | 実写 CC0 4点（α=1, luma 0.030–0.134）で 304 と同一の妥当なゲイン（1.347/1.467/2.492/4.0）。既定候補。HDR/極端合成チャートでは 0.25 下限に張り付く例があったが素材側の極端値と継承 clamp の組合せ（§5） |
| 302 対数平均 | 不透明画素 | `exp(mean(log(max(.001,Y))))` → 同じ gain/clamp | 夜景・高輝度でゲインが上限 4.0 に張り付き、portrait/neon で 1 超画素 27.4%/12.3%、窓 highlight 白飛び。実写では除外（phase373_376）。phase389 合成 HDR でも破綻 |
| 303 RMS | 不透明画素 | `sqrt(mean(Y*Y))` → gain/clamp | 破綻（上限張り付き・白飛び）はないが全体が暗く出る（実写ゲイン 0.716–2.721、多くが 1 以下）。「意図的に暗くする」用途以外の既定には不向き（phase373_376） |
| 304 α 加重 | `p.w>0` の全被覆画素 | `level = Σ premul_luma / Σα`（§4）→ 301 と同じ gain/clamp | 半透明被覆・マットを統計に含める。不透明中心の 301 とは統計対象が異なり、色と α が相関する素材・広い半透明被覆で差が出る。正しい premul 定数色素材では 301=304=0.36 に一致した（phase393_396）。使い分けは §4 |
| 305 Gray world | 不透明画素 | 色成分平均に対する balance `clamp(.5,2, Y/channel_mean)` を R/G/B | 輝度を保ち色成分だけ動かす。neon/night で色ゲインが上限/下限に張り付き、夜景の空が緑紫に反転。実写では既定から除外（phase373_376, phase389_392） |

D3D12 では方式ごとの集計費用差は帯域律速で埋もれる（4K 集計 0.357–0.368ms、8K 1.28–1.38ms。phase369_372）。方式選択は費用ではなく画質の破綻・統計対象で決める。

## 4. 301 と 304 の使い分け、premul 契約、「α² 誤診」の記録

- **301（opaque-only mean）**: 背景合成済み・不透明レイヤー・α が 0/1 中心の素材。`p.w>.99` で count し、unpremul `Y=luma/p.w` を平均する。編集ソフトの通常レイヤー・最終合成画像に対応する既定。
- **304（α 加重）**: 半透明マット・被覆を含む素材で、α がその画素の被覆率を表す場合。`p.w>0` の全画素を使い、直近 premul 入力に対する正本の α 加重平均は

  ```
  level = Σ_i (premul_luma_i) / Σ_i α_i
  ```

  である（`meter.cu:37-38` が `acc += (luma(p), 0,0, p.w)`、`measure.py:24-27` が `mass=Σα; level=ΣRGB@weights / mass`、`tilesum.hlsl:25-26` が `float4(luma,0,0,p.w)`、`reduce.hlsl:28` が `a.x/a.w`、`phase369_372/reference.py:33-35` が同じ）。格納 premul_luma は α を1回含むが、これは「premul 色を α で重み付ける α 加重平均」の定義であって、**α を2回掛ける α² 二重重みバグではない**。

- **誤診と訂正（phase389_392 → phase393_396）**: phase389_392 は「mode304 が premul で α² 二重になる」「半透明/HDR では 301 を既定にできない」と報告した。しかし (a) `phase389_392/evaluate.py:32` の `(luma*alpha).sum()/...` は CUDA/D3D12/正本 CPU 参照のいずれにも無い独自の二重 oracle で、正本は `Σ premul_luma/Σα`（単一）だった。(b) alphaRamp 素材は RGB が ramp α で再 premul されておらず（`run.py` の chart は RGB=color·a_pattern、α チャンネルは ones、ramp は α だけ上書き）、premul 入力契約を満たしていなかった。(c) 全 mode304 ゲインが 0.25 下限にクランプされ、非クランプ統計も GPU dump されず、GPU-CPU 一致検証は二つの式を区別できない vacuous なものだった。phase393_396 で正しく premul した定数色素材（grayRamp: RGB=0.5·a, A=a、grayHole: cutout α=0/RGB=0）と正本 oracle・GPU 実測で再検証し、grayRamp-304 GPU ゲイン 0.360000014＝単一式 0.36（diff 1.4e-8）、誤った二重式 0.539930 とは gap 0.180、301=304=0.36 が grayRamp/grayHole で一致、graded RGB diff ≤7.6e-9・α bit 差 0・ALL PASS で「α² バグ・301 既定不可」を訂正・確定した。
- **301/304 の差が本当に出る条件（未検証）**: 色と α が相関する半透明被覆・広いマットでは、opaque-only の 301 と全被覆 α 加重の 304 は統計対象が異なりゲインが変わりうる。phase393 の定数色 premul 素材（α 0/0.5/0.713/1、premul 色が α に比例、opaque 画素が大半）では一致した。壊れた phase389 ramp ではなく、**正しく premul された色-α 相関素材**での追加 GPU 実測は、ユーザー要求判断により clamp/key・半透明既定変更の再設計と合わせて別明示指示まで行わない（2026-12-24 確定）。

## 5. clamp/key と HDR・半透明の既知制限、現状方針

- 現行 `key=0.18`, `[0.25,4.0]` は phase301_305 CUDA 正本から継承した安全範囲で、D3D12 新規不具合ではない。
- 実写 CC0 4点（phase373_376, α=1, linear Rec.709, sRGB inverse, 768×512 前後）では luma 0.02975–0.13366、301/304 ゲイン 1.347/1.467/2.492/4.0。**下限 0.25 は不発**で、上限 4.0 が張り付いたのは極暗 night（luma 0.030、目標 6.05）の1点のみ。301 は実写で破綻なく、302/305 が夜景・窓 highlight で破綻して除外された。
- phase389_392 の合成 HDR/半透明チャート（平均 luma 0.90–0.95、HDR ストライプ 63.73/363.52、負値、α 0/0.5/0.713/1 のみ）では 301/303/304 が 0.25 下限に張り付いた。これは極端で premul 不整合な素材と継承 clamp の組み合わせによるもので、通常の実写域での AE 不具合を意味しない。HDR を含む素材で key/clamp を再設計するか、半透明を含む既定を 304 に変えるかは、追加の premul 実写/半透明/HDR 実測と、製品/子リポジトリ側の入力契約・所有権確認・実装の別明示指示が必要（2026-12-24 ユーザー要求判断: **現状維持＋契約文書化**）。
- 自動露出の全画面統計は矩形通知だけでは正しく更新できない（変更矩形外の平均が動き、矩形だけ集計すると露出が飛ぶ。phase377_380）。正しい差分更新はタイル部分和を保持して変更タイルだけ再計算・書き戻す逐次更新で、4K 0.016ms / 8K 0.019ms 級（phase381_388、並列還元 phase385_388）。矩形/全面の経路選択と閾値・固定費・傾きの規則は `RULE_SELECTION.md`（phase174/175/182/183/184/206-217）を参照。

## 6. 関連する性能目標の判断（2026-12-24 要求側承認）

厳密な全画面帯域目標 4K 1ms / 8K 4ms は、2段構成・32bit 中間・glow 半径4 の厳密経路では到達不能見込み（融合段が帯域ピーク ~98%、下限 ~1.09ms@4K。phase177-181, phase218-221）。演算削減・タイル拡張・読出し削減は効果が小さく、glow 半径 4→2 の近似は誤差が半精度中間面の 23–35 倍で phase185/218-221 の採用基準を超えた。操作応答 latency（矩形部分更新 4K 0.077ms 級 phase174、逐次 AE 更新 0.016–0.019ms phase377-388、解像度別固定費+傾きの経路選択規則 phase206-217 / `RULE_SELECTION.md`）を性能目標の主軸に切り替えることを要求側が承認した。経路選択規則の製品側実装・ブラー律速の Nsight/直接計測・近似予算の正式緩和は、いずれも別途明示指示があるまで製品/子リポジトリでは行わない（研究 harness の GPU 実験は包括許可範囲で output 配下に限り継続可能とする運用記録は HANDOVER/SUMMARY 2026-12-24 追補）。

## 7. 未検証・製品側への申し送り

- 製品境界での straight/non-premul 入力の有無・変換責務・所有権。研究側は premul と `Σ premul_luma/Σα`（304）、`p.w>.99` 不透明 count と `/p.w` unpremul（301-303,305）を正本とする。
- 正しく premul された色-α 相関・広い半透明被覆素材での 301/304 差、実写半透明切り抜き・HDR 写真・連続フレーム時間安定。
- HDR トーンマッピングと AE ゲインの関係、key/clamp の素材分布に応じた再設計、半透明既定 304 への変更。いずれも追加 GPU 実測と製品/子（Artifact / ArtifactCore / ArtifactWidgets）実装・コミット/ブランチ指示が別途必要。
- 本書は研究記録・契約仕様であり、製品コードの変更・コミット/プッシュ・サブモジュール更新を行うものではない。

## 参照（研究ディレクトリ相対）

- CUDA 正本: `phase301_305/meter.cu`, `phase301_305/measure.py`, `phase301_305/reference.py`
- D3D12 実装・CPU 参照: `phase369_372/tilesum.hlsl`, `phase369_372/reduce.hlsl`, `phase369_372/reference.py`（`phase365_368/`, `phase373_376/`, `phase377_388/` も関連）
- 誤診と訂正: `phase389_392/{run.py,evaluate.py,statistics.py,tilesum.hlsl,README.md}`, `phase393_396/{README.md,evaluate.py,report.json}`
- 実写比較: `phase373_376/README.md`
- 経路選択・性能: `RULE_SELECTION.md`, `HANDOVER_2026-12-15.md`, `SUMMARY_2026-12-15.md` の 2026-12-24 追補（phase393_396, phase397_400, phase401_404, phase405_408, phase409_412, phase413_416, 要求判断2件）

## 8. 半透明/HDR 素材の調達経路と証跡方針（2026-12-24 A1/A2 判断）

柱3の選択を受け、半透明/HDR の追加素材を外部 CC0 実写で調達するか（A1）、研究で実績のある決定論的ローカル生成資産で証跡・CPU 検証を整えるか（A2）を live 調査した。

- 既存 CC0 実写5点（`CinematicLooksLab` portrait/forest、`GlowLab` neon/street-light、`ColorMatchLab/WikimediaCC0` Pexels）はすべて不透明 RGB の Wikimedia Commons File ページで CC0 1.0/PD 表示を確認し、元/作業 SHA-256・撮影者/アップローダ・確認日・評価役割を各 `SOURCES.md` に記録済み。phase373 の `prepare()` はこれを Pillow LANCZOS・sRGB inverse・linear Rec.709・α=1・premul 化する経路で、α 付き/HDR の CC0 実写を扱った実績はない。
- 2026-12-24 の Commons API 実検索（`generator=search`、File 名前空間、`prop=imageinfo` extmetadata）では、`transparent alpha PNG cutout` は 0件（`batchcomplete` のみ）、`HDRI high dynamic range environment` は意図した `.hdr`/`.exr`/HDRI 環境マップを返さず、CC0 適合は通常の不透明夜景 JPEG 1件（Chateau Frontenac, Wilfredor, CC0, 5855×3747, sha1 `33eeec7b58edbddcf174335d0d214a5b66f9bc02`）のみで、他は CC BY-SA 4.0 / CC BY 2.0 で証跡方針（CC0 1.0 確認）に合わなかった。自然写真の α 付き CC0 と制御 HDR 値の外部調達は、適合候補・α の premul/straight 状態・HDR linear 変換（Pillow は `.hdr`/`.exr` 非対応）・新規 SOURCES 証跡が未確認で、記憶 URL の推測ダウンロードは出所/404/ライセンス/外部実行リスクから行わない。網羅的な HDRI/HDR カテゴリ・mime 絞り込み・透過 PNG/TIFF 別クエリは単純検索の範囲外で、A1 続行時の別作業として残す。
- 研究の半透明/HDR は従来どおり外部実写ではなく決定論的ローカル生成が標準経路であることを、`CinematicLooksLab/assets/SOURCES.md` と `alpha-association-chart.json`/`.png`（glob で実在確認）、phase389_392 の hdr/alphaHole/alphaRamp 合成チャート、phase393_396 の正しい premul grayRamp/grayHole で確認した。α チャート manifest の値: 1280×768 RGBA、straight/unassociated RGB（PNG、sRGB byte・ICC なし）、記録 SHA-256 `7b3ec6cfda0414d68b4c059e44ea0718e0627820c16b578d40d0e3fc97630f21`、固定 α byte `[0,26,64,128,192,255]`・patch 幅72・ramp 開始 x=464・各行は水平 0..255 α ramp、8 定数色行（neutral 128 / skin 199,122,89 / red 220,32,28 / green 24,184,58 / blue 32,72,220 / teal 20,176,180 / amber 242,166,38 / dark 26）、生成器は JSON/SOURCES 記録の `experiments/CinematicLooksLab/make_alpha_association_fixture.py`（glob `make_alpha*` で実在確認済み）。

**A2 方針（ユーザー承認、2026-12-24）**: 外部の半透明/HDR CC0 実写は新規調達せず、これらの決定論的 premul α/HDR 生成資産を再利用・拡張して AE 301/304・premul/clamp 契約の CPU 検証と SHA/色値/manifest 証跡をローカルで整える。ネット新規調達・未確認ライセンス・新規外部 HDR/α 変換パイプラインを伴わない。premul 半透明契約の現行の検証済み基準は phase393_396 の GPU 実測・CPU 一致（grayRamp/grayHole, 301=304=0.36, diff≤7.6e-9, α bit 0, ALL PASS）と、phase389_392 の壊れた alphaRamp/二重 oracle の教訓で、§4/§5 と `phase393_396/README.md`・`phase389_392/README.md` に記録済み。clamp/key 再設計・半透明既定 304 変更・追加 GPU 再実測は要求判断どおり別 build/run 明示指示まで行わない。外部 α/HDR 実写が将来必要なら、A1 の網羅 Commons 探索と File ページ CC0/PD 確認・ダウンロード・SHA/出所/ライセンス SOURCES 記録・α premul/HDR linear 変換・CPU 参照・Plan を別 phase で要する。
