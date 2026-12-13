# 既存技術と実行系の設計 • 2026-12-13

> 2026-12-13 追記　[実験結果と未検証事項](Results.md) を参照。以下は初期設計・事前計画。

## 一次資料と差分

|資料|利用できる知見 / 本研究で追加検証する点|
|---|---|
|Elliott [Functional Images](https://www.academia.edu/2619459/Functional_images) と画像 DSL [Halide](https://halide-lang.org/docs/tutorial/lesson_21_auto_scheduler_generate.html)|関数としての画像、計算と schedule の分離、自動探索は既知。離散化と中間形式を記録したまま座標依存の重みを合流できるか|
|[MLIR Linalg](https://mlir.llvm.org/docs/Dialects/Linalg/)・[TVM TensorIR](https://tvm.apache.org/docs/deep_dive/tensor_ir/index.html)・[Polly](https://polly.llvm.org/)|構造化演算、ループ変換、アフィン依存解析。データ依存 warp を静的アフィン領域に押し込まず、実行時矩形を併用|
|NVIDIA CUDA [Fuser](https://github.com/NVIDIA/Fuser/blob/main/README.md)・[Triton fused softmax](https://triton-lang.org/main/getting-started/tutorials/02-fused-softmax.html)|融合コード生成とオンチップ再利用。RGBA の再標本化、テクスチャ cache と分離核を含む比較が必要|
|[ISPC](https://ispc.github.io/)・[Slang](https://shader-slang.org/docs/)・[Differentiable Halide](https://people.csail.mit.edu/tzumao/gradient_halide/)|SPMD による比較実装、微分可能なプログラム。点の導関数から領域全体の誤差上限は結論できない|
|[Equality Saturation](https://www.cs.cornell.edu/~ross/publications/eqsat/)・[egg](https://github.com/egraphs-good/egg)|同値式を保持し後で抽出。許容誤差つき置換は推移的な同値関係ではないため別管理|
|[Filament FrameGraph](https://google.github.io/filament/notes/framegraph.html)|資源依存と必要 pass の選別。演算内部の同値変形後に寿命を再計算する|
|ICS 2025 [Plasticine](https://hpcrl.github.io/ICS2025-webpage/program/Proceedings_ICS25/ics25-29.pdf)|複雑な stencil の適応融合自体に先行例あり。動く領域、境界、HDR 誤差予算を追加したときの選択精度を調べる|
|2026年4月 preprint [Nautilus](https://arxiv.org/abs/2604.14825)|高水準の式変形と GPU タイル探索の統合も既出。比較すべきは画像特有の契約で候補をどれだけ安全に残せるか|

選択的な文献調査。各処理系に機能が存在しないという証明ではない。特に補間核の合成や楕円再標本化そのものを新規性の根拠にしない。検証すべき独自仮説は、同じ逆向き要求集合から①境界別重複率、②局所振幅を使う誤差限界、③共有容量の判定を導くこと。固定融合、重複率のみ、全条件の三つを除去比較し、最速適格候補との時間差・誤採択率・計画時間を記録する。

## C++26 の段階設計

1. 冷経路で DAG を SSA 化。ノードは opcode、operand 範囲、定数 ID、extent、frame revision、色域・伝達・alpha、border、LOD、丸め位置、外部可視性を持つ。未知 plugin、副作用、feedback は切断。history は時刻別の入力に展開し循環を切る。
2. 定数は入力依存なし、加算は依存集合の和、積は片側独立時だけ線形性を伝播。bias は affine、min/max は非線形。近傍は和集合と写像の合成、時間 offset は加算、reduce は global。可換性は同じ拡張領域上のスカラー畳み込み、または AB=BA を証明できる行列等に限定。over は理想実数で結合可・交換不可。固定丸め時は再結合不可。未知は証明失敗。
3. 恒等写像や単位核を除去し、型・境界・段階が同じ式を hash-cons。厳密規則だけ e-graph に投入、例として4096ノード・6巡で打切り、原式保持。自動微分で Jacobian、区間微分で曲率候補を作り、非滑らか点を跨げば棄却。近似枝は ε_out ≤ ε_local + Σ L_i ε_i と量子化誤差を全経路で伝播。straight 化は α 下限未証明で停止。P は明示許可と視覚審査が必要。
4. 連続部分列ごとに分離、再計算、共有タイル、既存 pass の候補を生成。時間推定は launch + barrier + max(bytes/BW_eff, FLOP/P_eff, loads/R_eff) + spill。実効率は GPU・形式・レジスタ・共有量・局所性別に校正。未知の値をゼロとしない。
5. Planner.hpp は検証済み候補の分割のみ実装。D[j]=min(D[i]+cost(i,j))、O(nodes×edges)。累積誤差は呼出側で区間別予算を先に割当てる。契約違いは別状態。分岐 DAG は共有点で保守的に切り、将来は生存面集合を状態に加えて再計算と保存を比較。容量超過・解なしは既存経路。区間 p95 の和は全体 p95 ではないため最後は全体で再測定。
6. kernel 列を entry 名へ変換し、固定テンプレートの特殊化定数と binding 表を出力する設計。Original は元の pass、Separate は HorizontalCS → VerticalCS → WarpCS、Inline は InlineCS、Fold は FoldCS。TileCS は現状手動比較用。一般式からの HLSL emitter、e-graph、計測器は未実装。実行時 tuning は遊休時の有限候補だけ、GPU/driver/backend/形式/解像度/変形域/グラフ hash 別に保存。改善が測定揺れ以下なら切替えない。

## DiligentEngine 接続案

- [既存 controller](../../Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerGpuPasses.cpp) の applyPointwise 呼出し前で適格な部分グラフを識別する案。近傍取得を pointwise と偽らず独立 compute 列にする。前後の ping-pong 所有権と preview cache revision を引き継ぐ。製品変更なし。
- [ThresholdCS](../../ArtifactCore/src/ImageProcessing/DirectCompute/ThresholdCS.cpp) の PSO/SRB と DispatchCompute の流れを参照。初期化時に DXC で DXIL / SPIR-V を entry 別に生成する設計。Vulkan は t0/u0/b0 の binding 衝突を避ける割当てを reflection と照合。typed UAV は RGBA32F 対応を確認。Source SRV と Target UAV は別面、Params は uint width,height, float amplitude, uint frame の16 bytes。dispatch は ceil(W/8),ceil(H/8),1。
- 書込後は次の SRV 読取へ state transition と可視性を保証。同一 UAV の依存には UAV barrier 相当を入れる。queue を跨ぐ場合は fence と ownership を管理。PSO、SRB、texture、定数 ring、timestamp query は事前確保、枯渇時は既存経路、非同期回収と世代照合。毎フレームの生成、同期 readback、強制 flush は避ける。
- TileCS の宣言共有量は 256×16+16=4112 bytes/group、平行移動時に使う画素部分は2704 bytes。3同期と min/max atomic 4回/lane の負荷を含める。領域が256点超なら直接取得。対照実験は同一 q の固定入力でも行い、sin の backend 差を切り分ける。現コードは各 entry 内で q を生成するので固定入力版は別途必要。
