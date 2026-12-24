# Image Algebra Engine • 研究ノート 2026-12-15

[引き継ぎ後の研究まとめ（2026-12-15）](SUMMARY_2026-12-15.md)

[経路選択規則の仕様](RULE_SELECTION.md)

## 研究の二本柱

[色調補正のGPU実測　露出・彩度・色相・ハイライト圧縮](ColorGrade/README.md)

1. 対応する画像エフェクトを広げる。線形フィルタ、非線形変換、輪郭・マット、局所統計、座標変換、複数段の合成を対象に、共通化できる演算と固有の境界・色・α条件を区別する。
2. 同じ出力条件で実行時間を最小化する。再利用、演算の融合、専用化、並列度、帯域を比較し、単純実装だけでなく高速な対照にも勝てる条件を調べる。平均・p95・初期化・追加メモリを記録する。近似は誤差予算を別に定め、厳密経路と区別する。

### 理論研究の方針

二本柱を支える共通の方法として、各最適化を「定義・仮定 → 命題 → 証明または反例 → 数値検証 → GPU実測」の順に調べる。未証明の予想は明記する。時間に加えて、ピーク生存バイト数、中間面の読み書き、同じ値の再計算回数を独立に最小化し、いずれかを犠牲にする場合は交換条件を示す。

[資源と誤差の理論ノート](ResourceTheory.md)に証明例、反例、次の検証課題をまとめる。

### 精度と速度の比較方針

厳密経路を最終出力の基準に残す。近似は効果ごとに損失の分母、対象領域、色とα、重大欠陥を先に決め、軽い近似から大幅な省略まで同じ入力で測る。試行する損失予算は10・20・50・80・90%。サンプル数、計算量、時間の削減率はそれぞれ別に報告する。画質の主観的な百分率には換算しない。近似を使うのはプレビュー候補の評価に限り、閾値を満たす最速の候補がなければ厳密経路を残す。

[実験120〜124　完成色・変化量・局所平均の復元比較](phase120_124/README.md)

[実験125〜129　AMD EASU・NVIDIA NIS の局所誤差と Intel XeSS の実機照会](phase125_129/README.md)

[実験130〜134　放射状光芒の全段GPU時間と細線保持](phase130_134/README.md)

[実験135〜137　複数出力での計算共有と中間面の下限](phase135_137/README.md)

[実験138〜142　再計算の最短経路と二出力の自動融合](phase138_142/README.md)

[実験143〜147　水平近傍のタイル共有とGPU測定による選択](phase143_147/README.md)

[実験148〜152　十字近傍の最適形状・Wave交換・三目的比較](phase148_152/README.md)

[固定テスト SimpleBench v1　実験153〜155 ブラー → グロー → アンシャープ](phase153_155/README.md)

[実験156〜160　部分融合の下限と半精度の丸め誤差](phase156_160/README.md)

[実験161〜165　明部のない領域でのグロー省略と境界の証明](phase161_165/README.md)

[実験166〜168　GPUタイル分類と間接ディスパッチの損益](phase166_168/README.md)

[実験169〜173　変更領域の伝播とGPU差分更新](phase169_173/README.md)

[実験174〜177　編集側矩形による差分更新](phase174/README.md)

[実験178〜181　被覆率による経路選択規則と8K検証](phase175/README.md)

[実験182〜185　出力タイル形状の上限と継承カーネルの数値監査](phase176/README.md)

[実験186〜189　共有メモリを減らしてタイルを広くする](phase177/README.md)

[実験190〜193　融合段の費用分解](phase178/README.md)

[実験194〜197　ブラー段の費用分解](phase179/README.md)

[実験198〜201　ブラー段のタイルを広くする](phase180/README.md)

[実験202〜205　ブラー段のメモリ下限](phase181/README.md)

[実験206〜209　経路選択の閾値境界](phase182/README.md)

[実験210〜213　経路選択の閾値は解像度で変わる](phase183/README.md)

[実験214〜217　選択規則の移植可能性](phase184/README.md)

[実験218〜221　4K 1msに届く近似とその誤差予算](phase185/README.md)

[実験218〜221　選択規則の較正設計](phase185/CalibrationResults.md)

[実験222〜225　共有メモリを使わないブラー変種（未完）](phase186/README.md)

[実験226〜229　第4段（per-channel affine grade）の追加費用](phase187/README.md)

[phase188　CPU 曲線比較20条件と GPU 融合・独立段の4K・8K実測](phase188/README.md)

[phase189〜208　色変換・透明合成・局所演算・差分更新の同値性と反例](phase189_208/README.md)

[CPU 系列209〜228　差分更新・境界処理・時間処理](cpu209_228/README.md)

[CPU 系列229〜264　画像演算32課題とフルHD更新方式の選択](cpu229_260/README.md)

[引き継ぎメモ（2026-12-15）](HANDOVER_2026-12-15.md)

[実験117〜119　グローの双線形・3次補間と縮小方法の比較](phase117_119/README.md)

[実験114〜116　多段グローの低解像度処理と原寸再合成](phase114_116/README.md)

[実験111〜113　90%・80%描画からのGPU拡大と操作中の時間予算](phase111_113/README.md)

[実験108〜110　方向・ズーム・回転接線ぼかしの損失予算](phase108_110/README.md)

[実験105〜107　ぼかし・マット・局所統計の複数出力](phase105_107/README.md)

[実験99〜104　方向・拡縮・回転接線・大半径Gaussian](phase99_104/README.md) ｜ [次の研究候補と棄却条件](phase99_104/Ideas.md)

[実験93〜98　6種の局所エフェクトとGPU実行方式](phase93_98/README.md)

[画像エフェクト合成理論 — 単一の分離核に還元できる必要十分条件と FoldCS の証明](CompositionTheory.md)

[画像エフェクト合成理論 02 — Detail と Over の条件付き分解、反例、入力範囲](DetailTheory.md)

[画像エフェクト合成理論 03 — 分岐と再合流の証明、Warm/Cool の単一核化](DagTheory.md)

[画像エフェクト合成理論 04〜06 — 同値判定、近似誤差上限、有理数コンパイラ](proof_compiler/README.md)

[画像エフェクト合成理論 07 — FP32 丸めを含む置換判定](proof_compiler/FP32.md)

[画像エフェクト合成理論 08 — FMA と中間保存の丸め位置](proof_compiler/Mixed.md)

[画像エフェクト合成理論 09 — Detail の非線形応答と近似誤差](proof_compiler/Nonlinear.md)

[画像エフェクト合成理論 10〜12 — 候補探索、HLSL 生成、GPU 照合](proof_compiler/SearchGpu.md)

[画像エフェクト合成理論 13 — Detail の近似表と HLSL 出力](proof_compiler/DetailEmit.md)

[画像エフェクト合成理論 14 — 補間の丸めと表参照数の同時制約](proof_compiler/Lookup.md)

[画像エフェクト合成理論 15〜17 — 指数による直接参照、誤差上限、HLSL 生成](proof_compiler/Direct.md)

[実験88〜92　色調補正の基底画像・自動微分・誤差による経路選択](phase88_92/README.md)

[実験85〜87　RGB差分・基準画像からの復元・移動境界の再計算](phase87/README.md)

[実験82〜84　長周期比較・整数差分・履歴の使用条件](phase84/README.md)

[実験81　時間差分の丸め誤差と再計算間隔](phase81/README.md)

[実験78〜80 色の時間差分と畳み込み](phase78/README.md)

[実験75〜77 確定フレームのシェーダー特殊化](phase75/README.md)

[実験71〜74 独立Compute Queueでの先読み](phase71/README.md)

[実験67〜70 フェンスを用いた非同期先読み](phase67/README.md)

[実験63〜66 投機の選択と早期停止](phase63/README.md)

[実験59〜62 DiligentEngine D3D12実行と投機の費用](phase59/README.md)

[実験58 DiligentEngine向けコマンド記録](phase58/README.md)

[実行計画ライブラリ試作版の導入と検証（2026-12-14）](library/README.md)

[実験52〜57 遮蔽判定のグループサイズと実行順](phase52_54/README.md)

[実験49〜51 固定ラスタマスクの遮蔽要約と再利用](phase49_51/README.md)

[実験46〜48 円形マスクのCPU分割とGPU判定](phase46_48/README.md)

[実験43〜45 動く前景の遮蔽と再露出](phase43_45/README.md)

[実験40〜42 遮蔽と時間差分の統合](phase40_42/README.md)

[実験30〜39 静止背景と移動レイヤーの時間方向再利用](phase30_33/README.md)

[実験27〜29 合成グラフからの遮蔽判定生成](phase27_29/README.md)

[実験24〜26 分岐グラフ・複数レイヤー・参照範囲の共有](phase24_26/README.md)

[実験21〜23 C++コード生成・非線形タイル融合・チェーン分割](phase21_23/README.md)

[実験18〜20 大半径・円形開口と色ずれ・数式からのHLSL生成](phase18_20/README.md)

[実験15〜17 複数半径・マスク形態演算・HDRブルーム](phase15_17/README.md)

[実験14 変位・局所分散・輪郭・浮き彫りの共通計算](phase14/README.md)

[実験13 局所色範囲と入力表現の選択](phase13/README.md)・[C++ライブラリ基盤](include/iae/StoragePlan.hpp)

[実験12 32ビット補助画像の速度と動画誤差](phase12/README.md)

[実験11 時刻間の重複読出し削減と入力再利用](phase11/README.md)

[実験10 生成画像の直接評価と16×16タイル](phase10/README.md)

[実験08・09 動画の精度選択と入力生成時の分類](phase89/README.md)

[実験07 時空間融合のタイル適応精度と動画誤差](phase7/README.md)

[実験06 精度を5段階に緩和した時空間融合と16F変換の損益分岐](phase6/README.md)

[実験05 時空間融合と履歴の再構築・シーク・2面化](phase5/README.md)

[実験04 多層合成の遮蔽・HDR の省略誤差と判定の無効化](phase4/README.md)

[実験03 砂状の密度場・マスク・擬似法線・照明と融合の損益分岐](phase3/README.md)

[実験02 グロー・流体変形の実測と60フレーム比較](phase2/README.md)

> 2026-12-13 追記　[実験結果と未検証事項](Results.md) を参照。以下は初期設計・事前計画。

[事前計画](Evaluation.md) / [比較用 HLSL](Warp.hlsl) / [C++26 分割器](Planner.hpp) / [先行研究・統合設計](Compiler.md)

研究仮説は「出力ごとに逆算した入力の重みを、途中の丸めや非線形性を越えられる範囲だけ合流させ、同じ表現からタイルの再利用率と省略誤差を求めれば、異種処理でも展開爆発を避けられる」。既存手法の組合せを含む候補であり、初出・特許性・高速化は未確認。初回 Vulkan 実測済み、製品採用保留。

## 表現

出力要求 q=(位置 x,時刻 t,再構成 footprint Ω,チャンネル,色/α契約)。画像は I(q) で、連続点の値を規定する補間も演算の一部。ノードを次の式に下げる。

    z_j(q) = Σ_(source,p,τ,Ω') W_j(q;source,p,τ,Ω' | F,S) I_source(p,τ,Ω')
    Y(q) = Φ_q(z_1,…,z_m,F(q),S)
    S = reduce_region ψ(I),   F = (距離,速度,密度,マスク,…)

W は符号付き行列値の離散測度。連続モデルでは積分し、実行時は元の離散化を保持。色行列は同一点の行列、座標変換は写像先の点質量、畳み込みは平行移動した測度、空間変動は q 依存の係数。F が入力依存なら条件付き線形であり、F の生成依存を消さない。Φ は非線形の評価順を固定する。逆伝播は逆関数を必要としないので折り返す warp でも使える。

合成は W_BA(q,p)=Σ_r W_B(q,r)W_A(r,p)。同一キー（source revision,時刻,境界解決後の整数点,LOD,形式,変換段階）で加算。バイアスは同次座標で扱う。全展開前に tile T の要求集合 U=∪support(W(q)), q∈T を求め、密な矩形は共有メモリ、疎なら直接 gather、未知なら分割も残す。近似で係数 ΔW を落とすと入力成分上限 M に対し各出力行の誤差 ≤ MΣ|ΔW|。総和を保存する置換なら定数 c を引けるため M を局所 max|I-c| に縮められる。範囲取得費も課金する。

## 候補と導出

E は実数上で元の離散式と同値。中間丸めを含む Exact は別途証明が必要。B は Bounded Approximation、P は Perceptual Approximation の審査対象。負荷は出力一点当たり、N は画素数、k は奇数幅、K はタップ数。優先度 A→C。難度と削減対象を併記する。

|優先・難度|対象と導出|実行・制限・画質|
|---|---|---|
|A 低 01|Gaussian → 非線形 warp。q=b+f とし Σ_d λ_d(f) Σ_i g_i I[b+d+i] の添字を n=d+i に変え h_n=(1-f)g_n+fg_(n-1)。xy 独立に適用|E 1 pass。4k²→(k+1)²。clamp を連続座標に先に適用。逆順には使えない|
|A 低 02|blur B → unsharp U=B+a(B-G*B) → Sobel D。D*U=[D*((1+a)δ-aG)*Bkernel]*I。x,y 係数を一組で蓄積し最後に長さを取る|E 内部1 pass、合成幅は各幅の和−2。端は元の各段 clamp を展開。大半径は分割、途中 saturate 不可|
|A 中 03|glow → grade → tone。A(I+βG*bright(I))+b=AI+b+βΣg A bright(I)。bright を halo で一度評価し行列は蓄積後に一回、tone は最後|E 1 tile pass、T×T に対し bright は (T+k−1)² 回。HDR 閾値を移動しない。大きい halo は分割|
|B 中 04|displacement 済み画像の motion blur。軌跡点 r_s の補間格子 j ごとに変位 D_j を引き、入力 p に Σ_s,j a_s λ_j(r_s)λ_p(j+D_j) を散布して集約|E 1 gather pass、S 時点で最大16S色読出しをユニーク数へ。時刻違いは別キー。疎なら集約費が負ける|
|B 中 05|レンズ積分と色収差。共通開口点 s の各色座標 q_cs に対し格子 p へ diag_c(a_s λ_p(q_cs)) を作る|E 1 pass、色ごと4K の和を和集合へ。遮蔽・正規化は色別、α座標は契約固定。収差大で利得消失|
|A 低 06|bilateral denoise D=N/Z と元画像の高域 I−D を足す。D+a(I−D)=aI+(1−a)N/Z|E 1 pass、K+中心、重み再使用。Z=0 は元の分岐維持。D 自体を再 blur する sharpen には不可|
|B 中 07|異種 blur 列。G*H の係数を事前計算し低ランク近似 Σ_l σ_l u_l v_lᵀ、残差 R。Cauchy–Schwarz で誤差 ≤ ‖R‖F ‖patch‖F|B、rank r で幅 w の 2rw、共有領域に横結果を置ければ1 pass。端は逐次、打切りで輪郭変化。連続 Gaussian 分散加算は有限核では非厳密|
|B 高 08|流体 warp 後の方向 blur。線上の変位場を区間長 h の弦で代用。方向二階微分ノルム ≤ H なら位置誤差 ≤ Hh²/8、画像 Lipschitz L で色差 ≤ L Hh² Σ|a|/8|B 1 pass、場の評価を節点だけに削減。連続 warp 定義限定。離散補間の折れ目で分割し証明不能なら04|
|A 中 09|砂密度 ρ、mask m、擬似法線、照明。高さ h=mρ の中心差分は Δh=mean(m)Δρ+mean(ρ)Δm（両端平均）。xy の積を共有し normalize(−dx,−dy,1) 後に照明|E 1 pass、中心＋4近傍の2場、積を直接差分する候補も比較。mask 境界項を落とすと縁が消える|
|B 中 10|前からの premult over は Σ_i T_i C_i, T_i=Π_(j<i)(1−α_j)。残り合成の各成分上限 M_tail なら T_i M_tail 以下で打切り|T=0 かつ有限なら E、他は B。tile 全域で成立時だけ下層 FX を省略、最悪全層。加算発光や backdrop 依存は別扱い|
|B 高 11|時空間 filter W(t,p)。時間行列の同じ空間行を辞書化し W=UV、Σ_l Σ_t U_tl (V_l*I_t)。固定 V の結果を履歴 ring に保持|E 正確な分解時。rank r、時間長 S、空間 K で新規 rK+rS、履歴 rS 面。seek・場更新で破棄、容量超過なら分割|
|C 高 12|同一フレーム histogram 後の affine 補正 A_S I+b_S と局所線形 G。G*(A_S I+b_S)=A_S(G*I)+b_S Σg|E histogram と G を並行蓄積し、全域 reduce 後に補正、または histogram→reduce→局所融合。一般に複数 pass。前フレーム統計代用は P、カットで破綻|
|C 高 13|連続変形後に blur。φ(x+d)≈φ(x)+Jd から共分散 JΣJᵀ。曲率上限 H があれば元の各 tap をアフィン写像する誤差 ≤ LHΣ|g_d|‖d‖²/2|B なら写像評価を減らす。さらに楕円の少数点に再標本化する案は P、縮退軸・細線・ちらつきを審査|

## 01 の実験設計と理論値

試作は Gaussian 近似の二項核 [1,4,6,4,1]/16。真の標本化 Gaussian は exp(−i²/2σ²) を有限区間で正規化して全方式同じ係数に置換する。整数中心、Warp.hlsl の sin 変位、同一サイズ、正の寸法。端で f=0 なら外側の補間枝の重みはゼロ。途中 FP16 保存や hardware linear 補間の分数精度は再現しない。例えば I=[0,1,0] の半画素シフトを二度線形補間すると中心は0.5、まとめて1画素ずらすと0。座標合成だけでは不十分。

|entry 順|pass|中間論理面|Load/画素|Store/画素|RGBA32F 論理 GB/frame 4K / 8K|
|---|---:|---:|---:|---:|---:|
|BlurCS → WarpCS|2|1|29|2|4.114 / 16.456|
|HorizontalCS → VerticalCS → WarpCS|3|2|14|3|2.256 / 9.024|
|InlineCS|1|0|100|1|13.404 / 53.615|
|FoldCS|1|0|36|1|4.910 / 19.641|

算式 N×16×(Load+Store)/10⁹、CSE 前、座標定数を除外。横縦版中間は寿命により出力と再利用可能。1面 132.7104 / 530.8416 MB。RGBA16F は半分。Fold は行積和36＋縦6の float4 積和と重み生成、Inline は100＋4、横縦は10＋4。全方式明示的 groupshared 0。DRAM 実量は cache、coalescing、spill に依存。中間を一度書き一度読むだけでも論理上 265.4208 / 1061.6832 MB、削減できる実転送量は未確定。

次の対抗案は 8×8 出力で b の各軸 span=max−min を計算し (spanX+6)(spanY+6) 個の入力を共同読出し。平行移動なら13²×16=2704 bytes、約2.64 loads/画素（halo 重複込み）。展開後の値域が固定容量を超える group は一様分岐で Fold へ。部分 group の無効 lane も barrier に参加。比較対象には横縦の共有タイル版も追加する。変形振幅・周波数を独立に振り、span と実時間の相関が弱い場合は span 単独での選択を棄却する。

[Phase 261–300 — 40 grading experiments and D3D12 measurements](phase261_300/README.md)

[Phase 301–305 — CUDA exposure and white balance reductions](phase301_305/README.md)

[Phase 365–368 — D3D12 auto exposure and the rectangle notification path](phase365_368/README.md)

[Phase 369–372 — D3D12 auto exposure, five modes, compared with the CUDA version](phase369_372/README.md)

[Phase 373–376 — the five exposure modes on four photographic plates](phase373_376/README.md)

[Phase 377–380 — rectangle notification combined with auto exposure](phase377_380/README.md)

[Phase 381–384 — the real cost of the incremental update at 4K and 8K](phase381_384/README.md)

[Phase 385–388 — the parallel reduction of the exposure sums](phase385_388/README.md)

[Phase 389–392 — the five exposure modes on translucent and HDR material](phase389_392/README.md)

[自動露出の測光・premultiplied alpha 契約](AE_METERING_CONTRACT.md)

[Phase 393–396 — valid premultiplied materials refute the mode304 double-alpha diagnosis on GPU](phase393_396/README.md)

[Phase 397–400 — fold a luma-preserving hue rotation into the glow+unsharp kernel; cost and CPU match](phase397_400/README.md)

[Phase 401–404 — sample a curves LUT in the glow+unsharp kernel; folded vs independent cost and CPU match](phase401_404/README.md)

[Phase 405–408 — luma-preserving saturation folded into the glow+unsharp kernel; cost and CPU match](phase405_408/README.md)

[Phase 409–412 — per-channel RGB Curves LUT in the glow+unsharp kernel; folded vs independent cost and CPU match](phase409_412/README.md)

[Phase 413–416 — 8K isolated output-directory run and dump/PATH notes for the Curves LUT harness](phase413_416/README.md)

[Phase 417–420 — coordinate vignette folded into the glow+unsharp kernel; cost and CPU match](phase417_420/README.md)

[Phase 421–424 — white-balance / colour-temperature R/B gains folded into the glow+unsharp kernel; cost and CPU match](phase421_424/README.md)

[Phase 425–428 — sepia / channel-mixer matrix folded into the glow+unsharp kernel; cost and CPU match](phase425_428/README.md)

[Phase 397–428 — user color effect cost summary and 8K run notes](EFFECT_COST_SUMMARY_2026-12-24.md)

[第五段（3D LUT）数値研究・GPU計画（元 phase365–374）](phase365_374_fifth_stage_lut/README.md)
