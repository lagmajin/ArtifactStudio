# 静止画 2.5D パララックス制作 R&D

**最終更新:** 2026-11-19
**ステータス:** In Progress（P1-P3、P4診断、P5aの限定実写motion proxyまで実施。採用候補なし。model-based実写受入れと製品経路は未完了）
**マイルストン ID:** M-IMG-PARALLAX-RD-1

## 目的

静止画を、小さなカメラ移動で視差演出できる編集可能な 2.5D シーンへ変換する成立条件を調べる。中心課題は単眼深度・マットのモデル選定ではなく、既知または上流 R&D で得た深度・alpha を用いて、遮蔽境界の裂け、露出する未観測領域、色漏れをどう検出・制御するかである。

本 R&D は製品実装、既定値、UI、アルゴリズム採用の承認ではない。品質評価には [`../../experiments/ParallaxLab/EVALUATION_PLAN.md`](../../experiments/ParallaxLab/EVALUATION_PLAN.md) を適用する。

## 既存資産と境界

- 現行 `DepthMap::load` はmap画像を8-bit grayscaleへ変換して0–1 floatへ展開する。`DepthMeshGenerator` は既定64×64頂点のregular gridにmapを整数座標で最近傍sampleし、保存復元時のgrid上限は512×512。depth PNGの画素数だけではmesh上の細線・急境界保持を示せないため、将来のparity評価では入力map解像度とmesh密度を分ける。
- `ArtifactImageLayer` は深度マップ path、mesh enable、grid、size、depth scale、invert を保存・復元し、`DepthMeshGenerator` で規則格子 mesh を生成する。
- Composition renderer には image layer mesh を現在の texture と camera で描く経路がある。これを将来の統合候補とするが、本 R&D の offline proxy はその GPU 出力を再現しない。
- `MILESTONE_DEPTH_MAP_AI_RD_2026-11-16.md` と `experiments/DepthMapLab/` は深度モデルと正規化の品質を担当する。モデル比較や深度品質ゲートを本計画で重複実施しない。
- `MILESTONE_AI_MATTE_EXTRACTION_RD_2026-11-15.md` と `experiments/MatteLab/` は foreground alpha 推定を担当する。モデル比較を再実行せず、まず合成した既知 alpha を使う。
- 既存 mesh は 8-bit grayscale の相対深度と regular grid を使い、disocclusion の穴埋めや実写品質を保証しない。

## フェーズ

| Phase | 内容 | 状態 |
|---|---|---|
| P0 | 評価計画・synthetic scene provenance・指標を事前登録 | 完了 |
| P1 | 既知深度/alpha 4 scene × signed disparity の no-fill RGB-D baseline、oracle、画像証跡を取得 | 完了（`experiments/ParallaxLab/captures/rd4_8bit_contract_baseline/` と repeat。352枚のPNG hashと非時間 metrics が一致） |
| P2 | baseline の穴・境界破綻を scene/ROI/視差量別にレビューし、候補追加前に合否ゲートを固定 | 完了（36 ROI をレビューし、数値・視覚ゲートを候補前に固定） |
| P3 | no-fill、edge extension、局所 inpaint 等の bounded fill 候補を同一 fixture で比較。生成領域と推定内容を明示 | screening完了・採用なし（5候補は数値gateを通過したが、全て盲検視覚gate不合格） |
| P4 | depth discontinuity と alpha edge を考慮した前景/background surface 分離候補を評価 | source-only候補screen、oracle geometry/color診断完了、採用なし（union matte/depth候補5種は形状gate不合格。exact per-surface metadataはoracle入力であり実画像取得性は未検証） |
| P4.7 | source-only入力が保持するsurface identity/depth境界情報を監査 | 完了（合成 `stacked_shapes` 1 fixture のみ。製品候補評価・実写一般化ではない） |
| P5a | CC0夜景2枚に単純depth controlを適用し、視差motion proxyを確認 | 数値実行・63枚の視覚確認完了（うち62枚はキー開示前、P0026は開示後。盲検全件reviewは未達、model inference/ground truthなし） |
| P5b | 固定済みDepth Anything V2 Smallで同じCC0夜景2枚を推定し、P5a controlとmotion proxy比較 | 事前登録完了。重み取得とonnxruntime導入の明示許可待ち（既存出力mapなし。DL/推論未実施） |
| P5 | 権利と評価根拠を揃えた実写素材・独立ROI・人手GT/reviewでdepth/matte一般化を評価 | 未完了（P5a/bは2枚の視覚stress previewのみ。独立人手レビュー・実写depth GT/推定品質の厳密評価なし） |
| P6a | 現行DepthMeshGeneratorの整数sample latticeで細線depth featureが頂点へ届く範囲を測る | 完了（合成line diagnostic 1,600条件。頂点sample hitのみ。rasterizer/product parityではない） |
| P6b | depth meshのtopology/UVからmesh shaderまでのsource経路を監査する | 完了（read-only source audit。GPU出力/texture mappingの視覚確認ではない） |
| P6c | 現行triangle mesh上のdepth頂点値がlocal surface補間で保持される量を測る | 完了（source-formula CPU proxy 1,600条件、6 overlays。GPU rasterization/parityではない） |
| P6 | 製品統合提案が必要な場合に、save/reload、Undo、GPU/backend parity、preview/final parity、性能・memory の受入契約を別立てで定義 | 未着手 |

P6b source監査では、quad順序とfan triangulationから各cellの対角線がtop-left→bottom-rightになること、DepthMeshGeneratorがUVを生成しないこと、欠落UVがmesh upload前に(0,0)へ初期化されることを確認した。またComposition controllerのdepth-image分岐はcurrent-frame SRVを`drawMesh`へ渡す唯一の呼び出し箇所だが、wrapperから呼ばれる実装側では`baseColorTextureView`を使用せず、default Materialの空base-color pathをMeshRendererへ設定する。MeshRendererの公開APIにはbase-color raw view setterがなくpath指定のみで、空path処理は白い1×1 fallbackを作るため、この分岐はsource上、意図した画像SRVがmesh textureへbindされない欠陥を示す。別のfile-backed `ArtifactImageLayer::draw`経路は画像pathをmaterialへ設定するものの、mesh UVは依然生成されない。実GPU描画結果は未取得で、修正先はArtifact子リポジトリなので製品コードは変更していない。

P6cのauthoritative CPU captureは`experiments/ParallaxLab/captures/rd19e_mesh_interpolation_retention/`。1536×1024 synthetic mapではdefault 64 gridのline contrast retention / midpoint IoU（5方向×8位相平均）が1/4/16px線で0.053/0.168/0.531、0.015/0.087/0.433。512 gridでは0.370/0.791/0.947、0.279/0.753/0.928。最悪angle/phaseは64 grid各幅と512 grid 1pxで0/0、512 grid 4pxで0.500/0.399、16pxで0.875/0.823。6つのoverlay hashと両CSVは既に視覚確認済みのrd19bと一致した。P6aとの1600条件joinでは1536×1024・64 grid・1px線は頂点hitあり47.5%に対し補間contrast/IoU 0.053/0.015、512 gridでは80.0%に対し0.370/0.279だった。これはsource sampleとTL→BR triangleのmesh-local affine補間だけを表し、カメラ投影・GPU raster・texture mapping・実写頻度を含まない。grid推奨・製品合否ではなく、P6bのSRV binding source defectも解決しない。

## R&D の初期比較契約

- `experiments/ParallaxLab/parallax_lab.py` が作る 384×256 の `flat_disc`、`thin_branches`、`soft_glass`、`stacked_shapes` を固定 seed で使う。
- 符号付き横視差 0、±2、±4、±8、±16 px を比較する。深度/alpha は既知の synthetic oracle。画像色は 8-bit sRGB、alpha は straight。
- Baseline は nearest-depth z-buffer 付き forward splat。Oracle は隠れ背景を含む各 source layer を独立に移動して合成する。
- 0 px は identity control。合成 ground truth は幾何・被覆の正解に限定し、自然な texture invention の正しさとは扱わない。
- 指標: uncovered/hole area と最大連結領域、oracle disocclusion overlap、可視画素 RGB MAE/p95/max、露出領域境界 error。全体値と scene/offset/ROI worst-case を分離する。
- No-fill baseline の全画像・1:1 crop を先に目視し、その後にのみ gate を固定して fill 候補へ進む。候補の出現を見て gate を後付け変更しない。

## 制約と未検証事項

評価計画との照合で初期スクリプトが正方向だけを走査する不一致が見つかり、候補比較前に符号付き視差へ修正した。正方向のみの初期証跡は監査参照用に残し、採点根拠にはしない。権威ある8-bit版 `rd4_8bit_contract_baseline/` と repeat は352枚のPNG hashおよび全非時間metricsが再現一致した。領域別RGB error、foreground mask/edge、boundary distance、thin-structure recall/component count、scene別5 warm-run median/p95を記録し、alpha errorはopaque compositeのため適用外、peak memoryは未計測とした。36件のランダム順・等倍ROIをレビューし、候補比較前に数値・視覚gateを固定した。±8/±16pxの穴率は1.44〜3.01%、stacked_shapesの穴recallは±8で0.842対0.591、±16で0.862対0.588と方向差がある。P3ではTelea/NSのradius 3/8とnearest-covered-pixelを比較。5候補全て数値gateは通過したが、inpaintは色にじみ・二重輪郭、nearest extensionは枝の点線化やガラス/重なり輪郭の筋・段差を生じ、36件の盲検視覚gateで全て不合格。nearest extension の穴内MAE平均は32.36 code値、32比較で42,162pxを合成（最大3.01%）、36フレーム合計実行時間0.159秒。これらはsynthetic Python/OpenCV proxyの記述値で、品質合格や製品性能を示さない。
評価計画との照合で初期スクリプトが正方向だけを走査する不一致が見つかり、候補比較前に符号付き視差へ修正した。正方向のみの初期証跡は監査参照用に残し、採点根拠にはしない。権威ある8-bit版 `rd4_8bit_contract_baseline/` と repeat は352枚のPNG hashおよび全非時間metricsが再現一致した。領域別RGB error、foreground mask/edge、boundary distance、thin-structure recall/component count、scene別5 warm-run median/p95を記録し、alpha errorはopaque compositeのため適用外、peak memoryは未計測とした。36件のランダム順・等倍ROIをレビューし、候補比較前に数値・視覚gateを固定した。±8/±16pxの穴率は1.44〜3.01%、stacked_shapesの穴recallは±8で0.842対0.591、±16で0.862対0.588と方向差がある。P3ではTelea/NSのradius 3/8とnearest-covered-pixelを比較。5候補全て数値gateは通過したが、inpaintは色にじみ・二重輪郭、nearest extensionは枝の点線化やガラス/重なり輪郭の筋・段差を生じ、36件の盲検視覚gateで全て不合格。nearest extension の穴内MAE平均は32.36 code値、32比較で42,162pxを合成（最大3.01%）、36フレーム合計実行時間0.159秒。P4初回はunion matte/depthを分離して背景plateをnearest/Telea/NSで再構成した5候補を180 frameで評価し、全方式がfull-frameとdisocclusion MAEを全32条件で改善したが、stacked_shapesの負方向 -4/-8/-16で形状/edge gate不合格、36件blind reviewではsoft_glassの交差状色破綻とstacked_shapesの縁漏れが見られ、採用なし。別のsource-observability監査では、target可視前景の完全未観測率はflat_disc/thin_branchesで0%、stacked_shapesは+16pxで1.86%（負方向では0%）、soft_glassは100%混合alphaだった。少ない未観測面積でも候補破綻が残るため、surface identityとalpha/depth associationを分けた評価を続ける。 P4.1 exact per-surface matte/depth診断ではhidden RGBをrendererへ渡さず、geometry IoU/edge precision/recallが全32条件で1.0、平均full/disocclusion MAEはnearest 0.1473/1.5727、Telea r16 0.1439/1.5469まで下がった。36件blind reviewではnearestのsoft_glassに交差状色が残り、Teleaでは低減した。ただし完全な遮蔽領域のmatte/depthはsource-only入力から保証できず、oracle metadataによる診断上限であって製品候補ではない。source-only per-surface推定、実写一般化、製品品質は未確認。synthetic proxyの結果であり製品品質・性能を示さない。

初期 proxy は orthographic な横移動・整数 pixel forward splat であり、製品の perspective camera、rasterization、interpolation、mesh topology、GPU、Composition View、Render Queue を表すものではない。synthetic fixture は実写質感、model estimation error、license、UI usability を評価しない。未知背景の fill は推測であり、回復した真値として提示しない。動き、rotation、HDR/OCIO、動画、実写一般化は後続の別 gate まで未検証とする。

P4.2のexact surface metadata下における色外挿診断（`rd10d_hidden_surface_color`）では、opaque constant-color層のMAEはmedian/affine 0、nearest 0.01 code値だった。soft_glassは不透明な純観測画素が無く、評価対象外。P4.3（`rd11d_textured_hidden_surface`）では既知の重なり形状に決定論patternを付与し、120件の盲検1:1を確認した。隠れ画素MAEはnearest 0.75、Telea r16 0.67、NS r16 14.61、median 124.17、affine-Huber 124.71 code値。全queryは純観測画素から8px以内で、短い露出縁の結果に限られる。median/affineは模様を失い、nearest/Teleaはこの狭い領域で近い局所模様を保持したが、広域の隠れtexture・半透明・実写への一般化は示さない。いずれもexact per-surface metadataを使う診断で、source-only推定や製品候補ではない。

P4.4ではdepthを0.05/0.50/1.0へ広げて±32pxまでstressし、`rd12_wide_hidden_surface` の90件を1:1レビューした。MAEは全体でmedian/affine 16.42、nearest 0.24、Telea r16 0.25、NS r16 0.22。+32px時にlocal 3方式の平均MAEは0.83〜0.91へ増え、−32pxではほぼ0となるfixture固有の方向差が出た。queryの99.66%はpure-known sampleから8px以内で、実質は局所延長テストに留まる。広い不可観測領域、source-only surface推定、実写品質を証明しない。

P4.5の±64px stress（`rd13_extreme_hidden_surface`、30件review）では8px超のhidden queryが3.96%まで増えた。全域MAEはnearest 1.15、Telea r16 1.00、NS r16 1.01だが、+64pxの8px超帯では24.97〜27.36へ悪化する。反対方向−64pxはfixture固有にほぼ0。極端なcamera offsetでもqueryの96.04%は既知sampleから8px以内であり、この形状のdisparity拡大は停止する。次段階では可視支持を細線または島状に制御したsynthetic fixtureが必要で、製品画質や実写一般化は未検証。

P4.6の広幅shutter fixture（`rd14_shutter_occlusion`）ではhidden query 44,556px中62.7%がpure-known rear sampleから8px超離れ、盲検40件を確認した。MAEはmedian/affine 16.50、nearest 18.40、Telea r16 17.02、NS r16 16.10で、いずれも有効な広域pattern復元とはならず、局所方式には位相ずれ・帯状artifact、median/affineにはtexture消失がある。従って前段階のsub-1 MAEは近接sampleによる局所延長に依存した値であり、広い単画像disocclusionの自然なtexture完成を示さない。この合成oracle条件での広幅gap検証は完了し、アルゴリズム採用なし。source-only surface推定、実写、透過alpha、製品renderer parityは別途未検証。

P4.7のsource-only入力監査（`rd15i_surface_representation`）では、`stacked_shapes` の隣接surface identity遷移908箇所のうち898箇所は少なくとも片側のcoverageが0.5未満で、その全てが同じ保存depth codeを持った。両側のcoverageが0.5以上の10箇所ではdepth codeは全て異なり、clear opaque境界でdepth順序が欠落した根拠にはならなかった。mixed-alpha pixelsでは34.88%がいずれかのexact surface depth codeに一致した（推定精度ではなく記述値）。fully hidden opaque supportはrear面で4,936/5,104px。rear-depth-swap counterfactualはRGB/alphaは同一だったがsaved depth mapが変わり、登録した入力完全一致条件を満たさず不成立・不採点とした。これは単一の合成fixtureの表現監査であり、source-only推定一般の不可能性や実写頻度は示さず、候補も選定しない。

P5aのCC0実写motion proxy（`experiments/ParallaxLab/captures/rd16d_cc0_photo_motion/`）では、2枚の夜景にconstant/luma/verticalの3つの簡易depth controlを与え、native解像度で±0.5/1/2%幅の横forward splatを記録した。最大±2%でluma controlの穴率はネオン街景16.46/16.41%、街灯写真6.40/6.41%（符号順）で、collision targetはそれぞれ258,803/257,887 pixel、43,345/40,168 pixel。ランダム順カード63枚すべてをassistantが目視したが、P0001–P0025とP0027–P0063の62枚はキー開示前、P0026だけは開示後の確認であり、事前登録した全件盲検reviewは未達。確認したカードではネオン街景の道路標示・建物縁、街灯写真の灯具・柱・電線・足場にluma由来の波状tearを観察した。独立人手レビューも未実施。constant/verticalは約1.04%の画面端穴でcollisionなし、画像全体を剛体移動した。深度/マットGTもmodel inferenceもないため、実写一般化や製品品質の証拠ではなく、方式採用もしない。

P5bは同じ権利記録済み2枚に固定済みDA2 Small int8を適用する事前登録で、固定controlと合計84枚のランダム盲検ROI比較を予定する。入力/model契約検証、raw/normalized map保存、manifest記録を行うrunnerも用意した。既存DepthMapLab出力にはこの2画像の予測mapがなく、ローカルweight cacheも空、`onnxruntime`も未導入だった。実行は27.3 MBのhash固定モデル取得とoptional CPU runtime導入を要するため、評価計画・runner・再現コマンドは準備済みだが、重み取得・依存導入の明示許可まで未実行とする。実写GTなしのmotion proxyなのでモデル精度・製品採用は判定しない。

P6aのsampling-only capture（`experiments/ParallaxLab/captures/rd17_mesh_sample_retention/`）では、現行整数lookupに従う合成line featureを1,600条件測定した。1536×1024 map・既定64×64 gridでは1px線のvertex-hit phase率は5方向平均47%、最悪方向12%、16px線でも平均93%、最悪62%。512×512 gridでは1px線が平均80%/最悪38%、4px以上はテストした全方向・位相でhitした。6つの1:1 overlayを確認した。これは生成頂点のsource sample hit診断であり、triangle interpolation、rasterization、GPU出力、実写頻度、製品合否を示さない。

## 完了条件

- 決定論 fixture/oracle と run provenance が保存され、再実行時に timing 以外の値が一致する。
- No-fill baseline の画像 review が完了し、失敗箇所と適用範囲を記録する。
- 候補比較前に、数値・視覚 gate と重大欠陥基準が固定されている。
- 全候補で穴・境界・alpha・色漏れと、fill が推測した領域の割合を併記する。
- 採用/不採用理由、実写適用範囲、製品統合に必要な追加受入試験が文書化される。
- ビルド、runtime、GPU parity、save/reload を未実施のまま製品品質として主張しない。
