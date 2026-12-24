# ユーザー色効果フェーズ横断：融合畳込み費用・CPU 一致・運用の統合記録

**最終更新:** 2026-12-24
**位置づけ:** phase397_400〜phase425_428 で実装・4K GPU 実行・CPU 検証したユーザー色効果7種と、
8K 運用整理 phase413_416 の output 証跡を、新規 GPU/ビルド/ダウンロードなしに横断集計した二次分析。
生データは `output/ImageAlgebraLab/phase*/summary.json`・各 `*-0.log`・`graded*.bin`（Git 外・再生成可能）、
一次記録は各 `experiments/ImageAlgebraLab/phase*/README.md`・`Plan.md`・`reference.py`・実行出力。
AE 測光契約・mode304 誤診訂正・素材調達方針は `AE_METERING_CONTRACT.md` §4/§5/§8 と
phase393_396/README、phase389_392/README を参照。本書は製品/子リポジトリの変更・コミット・プッシュを行うものではない。

## 1. 4K 実測の横断表（RTX 4070 Ti, D3D12/Diligent, DXC 1.10, frames=20, mode 0/8/9 同一フレーム対差）

値は各 output `summary.json` の run.py 保存値（2026-12-24 この研究区間で GPU 実行）。
p50 は ms、diff p50 は mode0 と同一 frame の対差中央値。CPU 誤差は reference.py を既存 dump に再実行した
`components over 1e-3` / max abs diff / RMS（probe 再ビルド・再 run なし）。

| phase | 効果（effect 名） | 演算種別 | base p50 | 畳込み mode9 p50 / diff p50 | 独立 mode8 p50 / diff p50 | CPU max / RMS / over1e-3 |
|---|---|---|---:|---:|---:|---|
| 397_400 | hue-rotate-30deg | Rodrigues 行列・luma 保存 | 1.264640 | 1.268224 / **+0.009728** | 1.851904 / **+0.594944** | 2.69e-05 / — / 0 |
| 401_404 | curves-lut-256 | テーブル LUT 1tap・SDR clamp | 1.942016* | 1.950208 / **+0.033792** | 3.190784 / **+0.963584** | 0.004093 / — / 0（LUT 量子化1セル） |
| 405_408 | saturation-1.3 | ALU・luma 保存 | 1.258496 | 1.260032 / **+0.003584** | 1.884672 / **+0.621056** | 3.84e-05 / 2.15e-06 / 0 |
| 409_412 | channel-curves-rgb | RGB 別 LUT | 1.265152 | 1.310720 / **+0.048640** | 1.864192 / **+0.608768** | 0.004133 / 8.38e-05 / 0 |
| 417_420 | vignette-0.25 | 座標 ALU 乗算・luma 非保存 | 1.264128 | 1.491456 / **+0.028672** | 2.074624 / **+0.729600** | 2.96e-05 / 1.50e-06 / 0 |
| 421_424 | white-balance-r1.1-b0.9 | ALU チャンネルゲイン・非保存 | 1.260032 | 1.267200 / **+0.011776** | 1.883648 / **+0.617472** | 3.68e-05 / 2.01e-06 / 0 |
| 425_428 | sepia-mixer | ALU 3×3 行列・非保存 | 1.266176 | 1.273856 / **+0.013824** | 1.884672 / **+0.626688** | 1.33e-05 / 8.11e-07 / 0 |

\* phase401_404 の base p50 1.942 は他 phase の 1.26 前後から大きく外れる。p95 2.956・min 1.201 で min は
他と同じであり、HANDOVER §4.1 の散発・高負荷条件（同一行の絶対時間で順位を決めない、対差と min/傾向で読む）に
特に注意を要する回。paired diff は同一 frame の mode0 との差なので base 絶対値の高振れを一部緩和するが、
p95 対差（+1.69ms 級）は大きく、定常追加コストとは読まない。phase401 README・output log に生値あり。

## 2. 一貫して再現された費用機構

- **融合畳込み（mode9）の追加費用は全効果で対差 p50 ±0.05ms 以内。** ALU（hue/sat/WB/sepia）、
  座標演算（vignette）、テクスチャ LUT（共通/RGB 別）の演算種別で系統的な大差はなく、glow+unsharp
  融合段の帯域・キャッシュ支配で末尾の per-pixel 追加はほぼ吸収される。p95 対差は 0.29〜0.52ms と
  散発振れが大きく、絶対 p50/p95 のフレーム間ばらつき（熱・キャッシュ・PSO・他負荷）を HANDOVER §4.1 どおり
  同一フレーム対差と min/傾向で読む。
- **独立第4段（mode8）は全面 read+write の帯域費用が支配。** 対差 p50 は +0.595〜+0.730ms
  （LUT +0.964 が最大、vignette +0.730、それ以外は +0.595〜+0.627）。hue の Rodrigues 行列や WB の単純
  ゲインといった演算複雑さで独立 pass 費用は大きく変わらず、フルフレームの読み書きと効果 pass の dispatch が
  効果本体より支配的。phase187 8K では grade 畳込み +0.116ms・独立 +2.922ms、phase413_416 の 8K 分離
  手動 log でも独立 +2.5〜2.9ms 級・畳込み微少〜振れで、解像度で絶対費用は拡大するが傾向は 4K と一貫。
- **CPU 倍精度参照との一致**: テーブル量子化・座標除算・sqrt を含まない ALU/ゲイン/行列/座標効果
  （hue/sat/vignette/WB/sepia）は max 1.3e-05〜3.8e-05・RMS 8e-07〜2.15e-06・over1e-3=0/8,294,400。
  LUT 系（phase401 共通、phase409 RGB 別）は floor 丸め境界とテーブル量子化で max 0.004093/0.004133・
  RMS 8.4e-05 だが、それでも over1e-3=0 で1 LUT セル（傾き ~1.06/255≈0.0042、安全側 0.006）以内。
  両経路（畳込み mode9 / 独立 mode8）が同じ CPU 参照に同じ誤差で一致した。
- **α と luma**: hlsl は効果を rgb にだけ適用し `float4(rgb, c.a)` で α を pass。α bit 厳密検証は
  phase393 evaluate.py が入力 raw との bit 比較で ALL PASS（bit diff 0）。luma 保存は hue/sat のみで、
  LUT/Curves/vignette/WB/sepia は非保存。非保存効果に luma drift の全順序/厳密 assert を置かない。
  phase417 reference.py で新設した2検査は誤検出と判明し検査側を修正した（非正方形 3840×2160 の NDC 軸と
  ピクセル半径ソートの不整合、CPU conv1d が α を境界混合するのに生 chart α と厳密比較した誤り。
  GPU/CPU 色一致 2.96e-05・中心/範囲/d2-f 相関 -1.0・c.a pass 設計は実測・コード証拠で正常）。

## 3. 運用・証跡の共通注記

- **ビルド連鎖**: phase397/401/405/409/417/421/425 の build.ps1 は phase169_173/generate.py
  （runpy phase166_168）と phase187/generate.py（FlagDark/FlagLit/RectFlag）を CWD output で実行し、
  dirty-rect/Rect/Flag/generate 連鎖と phase166_168/169_173/93_98/161_165/Dirty/Local/Cached は
  読み取り専用・無改変流用で全て一発ビルド成功。clang-cl は `$lab/probe.cpp`（完成版）をコンパイル。
- **PATH/DLL**: 手動 powershell で probe.exe を直接起動すると WinPixEventRuntime/bin/x64 と
  Vulkan SDK/Bin が PATH に無く `0xC0000135 STATUS_DLL_NOT_FOUND`（phase389/393/413/417/421/425 で再確認、
  run.py/run_8k.py は両方を os.environ PATH に前置）。dxcompiler.dll も Vulkan Bin が必要。
- **リダイレクト形式**: 手動 PowerShell `*> log` は UTF-16 化し、frame 行の bytes パーサを壊す。
  再現・集計は run.py / phase413_416/run_8k.py の subprocess `stdout=wb` bytes ログと frame パーサを使う。
  phase413_416/8k-0.log は UTF-16 手動版として証跡残存（rc=0・frame20・coverage0 は読み取り確認）。
- **8K dump 罠**: probe は CWD に graded.bin/graded2.bin/A.bin/B.bin（8K で各 ~530MB 級）を上書きする。
  4K output を汚さないよう 8K は専用 `output/ImageAlgebraLab/phase413_416/` で分離実行した。
  4K CPU 一致は各 phase の reference.py が既存 4K dump に対し probe 再実行なしに検証済み。
- **PSO retry**: 初回 PSO/dxil 作成失敗は同一バイナリ再実行で成功することがあり、run.py は probe を最大3回 retry。

## 4. AE 契約・素材調達の確定事項（AE_METERING_CONTRACT.md §4/§5/§8 と相互参照）

- mode304「α² 二重重み・301 既定不可」は phase389_392 の誤診で、phase393_396 が正しい premul 素材・
  正本 oracle（`Σ premul_luma / Σα`、meter.cu:37-38 / measure.py:24-27 / tilesum.hlsl:25-26 /
  reduce.hlsl:28 / phase369 reference.py:33-35）・GPU 実測で訂正（grayRamp-304=0.360000014、
  誤二重 0.539930 と gap 0.180、301=304=0.36、diff≤7.6e-9、α bit 0、ALL PASS）。
- ユーザー要求判断 2026-12-24: AE は現行 301 + clamp/key [0.25,4.0]/0.18 を通常実写域で維持し契約文書化。
  clamp/key 再設計・半透明既定 304 変更・301/304 の追加 GPU 再実測は、追加の build/run 明示指示と
  製品/子リポジトリ側の入力契約・所有権・実装確認まで行わない。
- 外部 CC0 半透明/HDR 実写調達（A1）は Commons 単純 API 検索で α 透過実写 0件・HDRI/.hdr/.exr 不適合
  （CC0 は不透明 SDR 夜景 JPEG 1件のみ、他 CC BY-SA/CC BY）。半透明/HDR は研究の決定論ローカル生成
  （phase389/393 premul チャート、`CinematicLooksLab/assets/make_alpha_association_fixture.py` と
  `alpha-association-chart.json` manifest、SHA/色値/α byte 記録）が標準で、A2 方針を AE spec §8 に記録。
  外部 α/HDR 実写が将来必要なら、網羅 Commons カテゴリ/mime 探索・File ページ CC0/PD 確認・ダウンロード・
  SHA/出所/ライセンス SOURCES 記録・α premul/HDR linear 変換・CPU 参照・Plan を別 phase で要する。

## 5. 未実施・別明示/環境が要る境界（本統合は output 読み取り専用二次分析）

- AE clamp/key・304 既定・Gray-world balance の追加 GPU 再実測・再設計、色-α 相関の正しい premul 素材での
  301/304 差、実写半透明切り抜き/HDR/連続フレーム時間安定。
- 8K 効果別 CPU 参照と `summary_8k.json`/frame パーサによる正確な p50/p95 確定（phase413_416 は
  手動 UTF-16 log の目視範囲・phase187 既知傾向のみで、summary は未生成と明記）。
- DIRECTTAP/ブラー律速の Nsight Compute 直接計測・phase176 AV probe の深いホスト/D3D12 修理・
  barrier/固定費の製品側変更。外部ツール起動とシビアな低レベル介入は別許可。
- 製品 CMake/CTest/フルビルド、Artifact/ArtifactCore/ArtifactWidgets/libs の編集、git add/commit/push・
  ブランチ・親子 gitlink・GitLab バックアップ。コミット/プッシュ時は `.github/GIT_WORKFLOW_PARENT_CHILD.md`
  必読・child first・main force push 禁止・GitHub origin 通常/GitLab 低頻度バックアップの既存方針。
- 本書は新規 GPU 実行・ビルド・ダウンロード・製品/子/git 操作を一切行わず、output summary/log と
  experiments 記録の読み取りと文書化のみで作成した。数値の一次出典は各 output `summary.json` と
  `*-0.log`、CPU 誤差・基準・運用は各 phase README/Plan/reference.py と AE_METERING_CONTRACT.md、
  HANDOVER_2026-12-15.md / SUMMARY_2026-12-15.md / Insight.md の 2026-12-24 追補。
