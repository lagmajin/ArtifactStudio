# Shader Graph R2 — Runtime / Backend / Performance Parity

**最終更新:** 2026-12-04
**ステータス:** 契約テストの最新実行記録は2026-11-16時点の37件中25件成功・12件失敗。2026-12-03にSeparateColor RGB、Separate/Combine XYZ、2D Point Mapping、Emission mix、複数closureの枝別評価、Principledの追加factor入力、Diffuse/Glossy BSDF closure、active Material Output選択、数値socket default、ノード単位画像アセット参照、NodeGraph接続時の所有権／型／single-writer検査、JSON node/link canonical ordering、およびloader値域検査をsource実装したが、変更後のコンパイル・テスト・GPU captureは未実行

## 目的

`MILESTONE_SHADER_GRAPH_RND_2026-11-13.md` の R2（runtime/backend/性能評価）を、R0/R1 の静的監査から独立した作業単位として切り出す。R0/R1 の未検証項目を runtime 証拠に変えるのが目的。

## 未検証項目（R&D 文書より）

1. **D3D12 / Vulkan paired capture**: shader compile、Preview/final 画像、device loss/compile failure fallback、cache hit/miss。
2. **CPU compile 時間 / GPU 時間 / PSO 数・再生成 / VRAM / steady-state allocation**。
3. **render hot path に JSON parse / HLSL 再生成 / shader/PSO/resource 生成が入らないこと**の確認。
4. **compile failure 後の rollback**: `setMaterialGraphJson()` は JSON parse 失敗時に false を返し旧 graph を維持するが、`compileMaterialGraph()` が `ok=false` の場合は magenta fallback block を保存して PSO 再生成する。rollback 経路の実動作は未確認。
5. **PSO cache の実 hit/miss**: `makeMeshPipelineCacheName()` が atomic serial を含む名前を毎作成時に生成し、`hashHex` を名前へ渡していない。Diligent `IPipelineStateCache` の内部 compile key の挙動は未確認。

## 具体的なホットパス疑義（R&D 文書より）

`ArtifactIRenderer.cpp` が renderer 設定のたびに `static_cast<std::string>(material.materialGraphJson())` を渡す。`Material::materialGraphJson()` は `UniString` を値返却し、`UniString` copy constructor は `new Impl(other)` を行う。続く `UniString::operator std::string()` は `QString::toUtf8()` と `std::string` 構築を行う。同一 JSON の比較で早期 return しても、前段の値コピー・変換は残る。

**提案**: renderer へ値返却を避ける参照/view または revision 付き境界を設計し、同一 JSON の steady-state allocation をゼロ計測で確認する。graph 変更時は cold path として別計測。

### 確認済みソース証拠（2026-11-15、読解のみ）

- `Artifact/src/Render/ArtifactIRenderer.cpp` L2836: `renderer->setMaterialGraphJson(static_cast<std::string>(material.materialGraphJson()));`
- `ArtifactCore/src/Material/Material.cpp` L813-814: `UniString Material::materialGraphJson() const { return impl_->materialGraphJson_; }`（値返却）
- `ArtifactCore/src/Utils/UniString.cpp`: `UniString::UniString(const UniString& other) : impl_(new Impl(other))`（`new Impl` アロケーション）
- `ArtifactCore/src/Graphics/MeshRenderer.cpp` L6701-6703: `if (pImpl_->materialGraphJson_ == json) return ...;`（早期 return は compare 後）

つまり早期 return は `std::string` 生成後に行われるため、steady-state での allocation は残る。計測で確認するまで「疑義」扱い。

## 契約テストの状態

- `tests/ArtifactCore/CMakeLists.txt` に `ArtifactCoreShaderGraphContractTest` を登録済み（`ArtifactCoreMaterialContractTest` の隣、`if(ARTIFACT_BUILD_TESTS)` 内）。
- `tests/ArtifactCore/ShaderGraphContractTest.cpp` L353 の `toJson()` 呼び出しを宣言（`toJson(const std::vector<MaterialGraphLayout>&)`）に合わせて `toJson({})` へ修正。
- `out/build/x64-Debug-Agent`（preset `x64-Debug-Agent`、`ARTIFACT_BUILD_TESTS=ON`）で 37 case を実行。
  - 初回: **PASS 17 / FAIL 20**。
  - 失敗 20 件を分類し、テスト側の誤り 3 件を修正 → **PASS 20 / FAIL 17**。
  - その後、実際のバグ 4 件（matFloatLit / FailedLoad / SanitizedNodeIdentifiers / ColorRamp 2 件）を修正 → **PASS 25 / FAIL 12**（残り 12 件は既知ギャップの expected failure）。
- GPU capture 用の source case（`ArtifactModel3DAndLightLayerImageTest` / Vulkan RT acceptance target）は未ビルド・未実行。

### 実行時の環境要件（再現用）

- link 時に `rc.exe` が必要: `C:\Program Files (x86)\Windows Kits\10\bin\10.0.26100.0\x64` を PATH へ追加しないと manifest 埋め込みで `RC Pass 1 ... failed (exit code 0)` になる。
- 実行時に vcpkg の debug DLL（`Qt6Cored.dll`, `tbb12_debug.dll`）が必要: `C:\vcpkg\installed\x64-windows\debug\bin` と `C:\vcpkg\installed\x64-windows\bin` を PATH へ追加しないと exit code `-1073741515`（DLL 未解決）で即終了する。
- `QT_QPA_PLATFORM=offscreen` を設定（GUI を開かない）。

## 契約テスト失敗の分類（初回 20 件）

分類は「テスト側の誤り（修正対象）」「実際のバグ（実装欠陥）」「現行実装の既知ギャップ（expected failure）」の 3 種。実装コードは一切変更していない。

| # | テスト | 分類 | 現行挙動 / 根拠 | 今回の扱い |
|---|---|---|---|---|
| 1 | `CanonicalSerializationIgnoresNodeAndLinkInsertionOrder` | **source 修正済み・再実行待ち** | unique ID の node をID順、linkを(from ID, output, to ID, input)順に並べて出力 | source修正（2026-12-03） |
| 2 | `CompileHashTracksHelperAndBlockSource` | テスト側の誤り | `matEmitProceduralHelpers()` は graph 内容に関係なく helper 全文を常に出力するため `helperHlsl` は一致する。hash は helper+block の両方を畳み込む | 修正（下記） |
| 3 | `ColorRampInterpolationUsesExplicitDomainAndEaseMath` | **実際のバグ → 修正済み** | `matFloatLit()` を整数値に `.0` を補うよう修正。ColorNode の直接 `{}`f も matFloatLit 経由に変更 | 修正済み |
| 4 | `ColorRampFixtureClampsStopPositionsBeforeInterpolation` | **実際のバグ → 修正済み** | 同上 | 修正済み |
| 5 | `AllLegacySocketConversionsHaveExplicitExpressions` | テスト側の誤り | `matConvert()` の Vector3/Vector4→Vector2 は `v + ".xy"`（すでに float2 式）で、`float2(...)` ラップは出力しない | 修正（下記） |
| 6 | `MultipleMaterialOutputsRequireExplicitSelection` | **source実装済み・再実行待ち** | 右クリックでactive出力を選択し、JSONへ保存。複数出力時は唯一のactiveをloweringに使い、未選択／複数activeを安定したerrorで拒否。既存契約ケースの再実行と選択保存の検証が残る | source修正（2026-12-03） |
| 7 | `FailedLoadPreservesExistingGraph` | **実際のバグ → 修正済み** | `kind` 不一致・`nodes` 欠落/非配列を拒否、skipped link 時は graph を置換しないよう fromJson を修正 | 修正済み |
| 8 | `TypeMismatchLinkDoesNotReportSuccessfulDocumentLoad` | **source 修正済み・再実行待ち** | `fromJson()` は型不一致 link を拒否し、staged graph のみを破棄して既存 graph を維持 | source確認のみ。契約テスト未再実行 |
| 9 | `DuplicateInputLinksAreRejectedWithoutReplacingExistingGraph` | **source 修正済み・再実行待ち** | `link()` は既存 input の second writer を拒否。`fromJson()` は追加されなかった link を検出して document 全体を拒否 | source修正（2026-12-03） |
| 10 | `FiniteJsonNumberOutsideFloatRangeIsDiagnosed` | **source 修正済み・再実行待ち** | Value／RGB／LegacyColor／ColorRamp stop／Mapping numeric parameterはfinite float rangeを確認してからcast | source修正（2026-12-03） |
| 11 | `OutOfRangeNodeEnumIsDiagnosed` | **source 修正済み・再実行待ち** | Math／MixRGB／ImageTexture／MapRange／ColorRamp enumを範囲と整数値で検証し、黙ってclampしない | source修正（2026-12-03） |
| 12 | `VoronoiFixtureConnectsCellColorAndDistance` | テスト側の誤り | `sqrt` は helper 内 `dist = sqrt(dist)` で実行され、block は `artMatGraph_voronoi(voronoi_p, voronoi_Distance, voronoi_cell)` として out 引数で渡すだけ | 修正（下記） |
| 13 | `OutOfRangeGraphBaseColorAlphaIsDiagnosed` | **source 修正済み・再実行待ち** | RGB／LegacyColor のalphaは[0,1]、ColorRamp stop alphaも[0,1]に制約 | source修正（2026-12-03） |
| 14 | `EmptyColorRampStopsAreNotSilentlyIgnored` | **source 修正済み・再実行待ち** | `stops:[]` をrejectし、既定stopsへ黙って戻さない | source修正（2026-12-03） |
| 15 | `ExcessColorRampStopsAreNotSilentlyTruncated` | **source 修正済み・再実行待ち** | ColorRampは1〜64 stopsに制約し、65件をtruncateせずreject | source修正（2026-12-03） |
| 16 | `LinkRejectsPinsOwnedByAnotherGraph` | **source 修正済み・再実行待ち** | `link()` は両 pin の owner が当該 graph の node であり、pin pointer が正しい input/output 配列に含まれることを検査 | source修正（2026-12-03） |
| 17 | `LinkRejectsIncompatiblePinTypes` | **source 修正済み・再実行待ち** | `link()` と `fromJson()` は型の異なる pin 接続を拒否。値変換は対応する graph lowering 上の明示的変換経路に限定 | source修正（2026-12-03） |
| 18 | `LinkRejectsMultipleWritersForOneInput` | **source 修正済み・再実行待ち** | input は single-writer。UI の再配線は既存どおり disconnect 後に接続し、Core API の重複／二重接続は既存 link を保持して拒否 | source修正（2026-12-03） |
| 19 | `SanitizedNodeIdentifiersDoNotCollide` | **実際のバグ → 修正済み** | `sanitizeShaderId` で非識別子文字（`-` 等）を `_XX` にエスケープし、`base-color` と `base_color` が衝突しないように修正 | 修正済み |
| 20 | `GraphTraversalHandlesDeepChainsWithoutStackFailure` | source traversal fix 実装・再実行待ち | material lowering の再帰DFSを明示スタックへ変更し、node/input-link索引を一度構築する。これでC++ call-stack依存とリンクの繰り返し全走査は避けるが、対応可能なnode数／link数／shader compile費用は未測定。`evaluation_manifest.json` の `supportedLimits` も全て `null` | 2026-12-03 source修正 |

2026-11-16実行時の集計: テスト側の誤り 3 件（#2 / #5 / #12、修正済み）、実際のバグ 4 件（#3 / #4 / #7 / #19、全て修正済み）、既知ギャップ 12 件（EF 登録）。契約テスト結果は37件中PASS 25 / FAIL 12。#3 / #4 はテスト期待の `1.0f` が正しく、実装が不正HLSLを出すためテストを変えずEFとした。

この集計と PASS/FAIL 数は2026-11-16の実行記録であり、2026-12-03のsource修正を反映した再実行結果ではない。特に #1 / #6 / #8〜11 / #13〜18 は現行sourceを静的確認した状態で、契約テストによる確認は未実施。

## NodeGraph接続制約（2026-12-03、sourceのみ）

`NodeGraph::link()` は source が当該graphに属する実output pin、targetが当該graphに属する実input pinであること、型が一致すること、target inputに既存linkがないことを確かめてから接続する。異なるgraphのpin、input/outputの向き違い、異なる型、複数writer、同じlinkの二重追加は何も変更せず拒否する。公開linkとJSON接続は同じ `PinType` のみに限定する。既存 `matConvert()` は lowering 内で明示的に呼ばれる変換経路に残り、型の違うpin接続を許可するものではない。Shader Graph UI は再配線前に既存input linkを外すため、UIの置換操作は維持される。

`fromJson()` は `link()` が拒否した link を数え、いずれかが拒否された場合は staged graph を適用せず既存 graph を保つ。source diff の確認のみで、既存契約テスト・コンパイルは実行していない。link guard、canonical ordering、曖昧な複数Outputの拒否、float／enum／ColorRamp値域検査、active Output選択はsource実装済みだが再確認待ち。loweringの再帰DFSは除去したが、deep graphの対応上限とresource budgetは未解決。

## Iterative graph traversal and input index（2026-12-03、sourceのみ）

`compileMaterialGraph()` はMaterial Outputからの再帰DFSを、node状態表と明示的な `NamedVector` traversal stackによる反復DFSへ置き換えた。compile開始時にCore独自 `ArtifactHashMap` でnode所有権とinput→source pinを索引化し、リンクendpoint・方向・型・foreign pin・複数writerをlowering前に拒否する。resolverも同じinput indexを使うため、nodeごとに全linkを再走査しない。出力到達可能な依存だけをtopological orderへ追加する既存動作は維持し、未到達branchのcycleは引き続きlowering対象外。

これは構造上のstack safetyとlookup経路の変更であり、許容node/link数を決めたものではない。HLSL生成量、Diligent shader compile時間、driver stack、GPU費用、巨大documentのメモリ上限は未測定。`GraphTraversalHandlesDeepChainsWithoutStackFailure`、契約suite、コンパイル、save/reload、D3D12/Vulkan captureは未実行のため、source-only修正として扱う。

## Canonical JSON ordering（2026-12-03、sourceのみ）

`toJson()` は既知型でunique IDを持つnodeをID順、linkを `(from node ID, output pin name, to node ID, input pin name)` の辞書順で出力する。JSON schema version 3、node内容、接続内容、inline layout表現は変えない。保存時のnode/link挿入順差をなくし、同一内容のgraph JSON比較とプロジェクトdiffを安定させる。既存の契約ケースはあるが、このsource変更後のcompile/test/save-reloadは未実行。

## Material Output disambiguation（2026-12-03、sourceのみ）

Material Outputが1つなら従来どおりそこから到達グラフを評価し、2つ以上ならactive指定が1つだけの出力を選ぶ。複数activeまたは複数出力でactive指定なしの場合はmagenta fallbackと診断を返す。Shader Graphの右クリックメニューからactive出力を切り替えられ、状態はgraph JSONに保存される。既存graphは単一出力ならactiveキーなしでも互換。source実装のみでcompile/test/GPU確認は未実行。複数target別出力は未対応。

## Diffuse BSDF closure（2026-12-03、sourceのみ）

`Diffuse BSDF` node now exposes Color, Roughness, and Normal as typed sockets and can be mixed as an independent weighted closure alongside Principled and Emission. Artifact's shared raster evaluator uses a Lambert base response at zero roughness and its rough-diffuse/Oren-Nayar path for nonzero roughness, with metallic, specular, transmission, coat, sheen, and subsurface contributions disabled for this branch. The node is serialized through the existing typed socket graph and appears in the Shader Graph add menu. This is source implementation only; Core contract tests, HLSL compilation, save/reload, and D3D12/Vulkan rendering were not run. Nonzero-roughness image parity against Blender remains unverified.

## Glossy BSDF closure（2026-12-03、sourceのみ）

`Glossy BSDF` exposes Color, Roughness, Anisotropy, Rotation, and Normal sockets and can be mixed as an independently weighted closure. Artifact routes it through the existing metallic GGX path, maps the color to reflected energy, bypasses the renderer-wide anisotropy texture, and converts the wrapped rotation cycle to radians. The current renderer imposes a 0.04 roughness floor, derives its tangent from mesh data/UVs, and consumes the graph Normal through the legacy encoded-normal path. Blender image parity and the behavior of these limits are unverified. This source change has not been compiled, contract-tested, saved/reloaded, or rendered on D3D12/Vulkan. Reference: [Blender Glossy BSDF manual](https://docs.blender.org/manual/en/5.3/render/shader_nodes/shader/glossy.html).

## Separate XYZ（2026-12-03、sourceのみ）

`Separate XYZ` accepts a typed Vector3 and exposes Float X/Y/Z outputs. The node reads explicit lanes from the input expression, preserving pin types through scalar graph links. This source change has not been compiled, contract-tested, or saved/reloaded in the application.

## Combine XYZ（2026-12-03、sourceのみ）

`Combine XYZ` accepts Float X/Y/Z expressions and constructs a typed Vector3 output. Unconnected inputs default to zero. Pairing it with Separate XYZ supports explicit vector decomposition and composition without implicit type conversion. This source change has not been compiled, contract-tested, or saved/reloaded in the application.

## JSON numeric and ColorRamp limits（2026-12-03、sourceのみ）

`fromJson()` はfloatへcastされるValue／RGB／LegacyColor／Mapping／ColorRamp stop数値をbinary32の有限範囲で検査し、Math／MixRGB／ImageTexture／MapRange／ColorRamp enumの整数範囲外値をrejectする。RGB／LegacyColorとColorRamp stopのalphaは[0,1]に制限する。ColorRampの明示的なstop配列は1〜64件とし、空・超過・非object stopを拒否する。失敗時はstaged graphだけを破棄し、既存graphを維持する。現状はsource実装のみで契約test／compile未実行。

### テスト側の誤り（修正済み 3 件）

1. `CompileHashTracksHelperAndBlockSource`: `helperHlsl` が graph ごとに変わると仮定していた。helper は常に全文出力なので、`EXPECT_FALSE(helperHlsl.empty())` と `EXPECT_EQ(procedural.helperHlsl, constant.helperHlsl)` に置換し、hash 不一致の検証は維持。
2. `AllLegacySocketConversionsHaveExplicitExpressions`: Vector→Vector2 の narrowed 変換に `float2(...)` ラップを要求していた。実出力 `geometry_Position.xy` / `color_Color.xy` に合わせ、他 8 断片の検証は維持。
3. `VoronoiFixtureConnectsCellColorAndDistance`: `sqrt` が block 内に出ると仮定していた。実際は helper 内 `dist = sqrt(dist)` で、block は `artMatGraph_voronoi(voronoi_p, voronoi_Distance, voronoi_cell)` として out 引数で渡す。block の呼び出し検証 + `helperHlsl` の `dist = sqrt(dist)` 検証に置換。

## 修正済み: `matFloatLit()` が不正な integral literal を出力する（2026-11-15 修正）

`ArtifactCore/src/ShaderNode/ArtifactShaderNode.cpp` L527-533:

```cpp
std::string matFloatLit(float v) { ... return std::format("{}f", v); }
```

`std::format("{}", 1.0f)` は最短表現 `"1"` を返すため `"1f"` になる。`0.1f` のような小数は `"0.1f"` で問題ないが、整数値（`0.0f` / `1.0f`）は小数点が落ちる。

**実測（Windows SDK 10.0.26100.0）**:

```hlsl
float4 ramp_ramp = float4(0.1f,0.2f,0.3f,1f);
float t = saturate((0.5f - 0f) / 1f);
```

- `dxc.exe -T ps_6_0 -E PSMain` → `error: invalid digit 'f' in decimal constant` / `in octal constant`（exit -2147467259）
- `fxc.exe /T ps_5_0 /E PSMain` → `error X3000: syntax error: unexpected token 'f'`（exit 1）

**影響範囲**: `matFloatLit()` は Value node（`matFloatLit(n->value)`）、RGB node の `matFloat4Lit()`（alpha 既定 `1.0f`）、ColorRamp の stop 位置/色、span（`max(p1.p - p0.p, 1e-5f)`）で使われる。既定の RGB node は `a = 1.0f` なので、**RGB/Value を含む material graph の block はほぼ常に `1f`/`0f` を含む**。同様の `"{}f"` 出力が L76（legacy node の `generateHLSL()`）にもある。

**実行証拠の状態**: ソース上は `matFloatLit()` の修正がArtifactCore `main`へ入っている。上記のDXC/FXC failureは修正前の文字列に対する結果であり、現在のmaterial graphで同じ失敗が起きるとは推定しない。修正後sourceを製品PSO生成まで通したGPU/runtime証拠はまだ無い。

**修正状況（2026-11-16）**: ArtifactCore `main` の `c34524e3 fix_ArtifactCore_shader_node_emission` で、指数表記を含め小数点のない最短表現へ `.0` を加えてから `f` を付ける修正が入った。legacy `ColorNode::generateHLSL()` も同じ literal helper を使う。#3/#4 の契約テスト実行記録はこの修正後のもの。今回追加したGPU capture sourceはRampではなく UV→Multiply→Add→Roughness の経路を対象にしており、この修正のPSO適用確認にはならない。

## Vulkan capture source（2026-11-16、未実行）

親repoの `tests/ArtifactCore/RayTracingAcceptanceTest.cpp` にある `VulkanMeshRendererAcceptanceTest` へ、既存のheadless Vulkan/RGBA32F harnessを再利用した capture case を追加した。従来のRamp比較に加えて、legacy `TexCoord.UV → Math(Multiply) → Math(Add) → Principled.Roughness` fixtureを `setMaterialGraphJson()` で評価し、同じmesh UV上でR&D typed projectionのHLSL bodyを `setMaterialGraphBlock()` へ注入した候補と赤channelを比較する。五つのUV0.x sample、入力fixture/candidate hash、生RGBA32F capture hashをreportへ記録する。さらに同じcaseへBaseColor Vector4 Add / Subtract / Multiply / positive-floor Divideを追加し、legacy fixtureのMath opを切り替えたCore graphとtyped HLSL候補をRGBA32Fの全4 lane・5 sampleで比較するreport sourceを加えた。

BaseColor数値比較の絶対許容差は `1e-5` linear RGBA32F channel unitsとcapture前に固定し、manifest・test source・capture reportで同じ値を記録する。根拠は同一Vulkan draw/readback route上でのoperation-specific binary32 goldenとの数値回帰確認であり、画像品質や別backend間の許容差には流用しない。analyzerは各比較の閾値超過数を出すが合否判断はせず、C++ source assertionがそのnumeric gateを担う。global image-noise tolerance protocolとVisual/backend acceptanceは別途未実施である。

この経路は現行Core legacy loweringとR&D候補の選択値をGPU上で並べるための試験sourceであり、製品UI・ArtifactIRenderer adapter・project save/reloadを通らない。RoughnessではBaseColor AOVの赤channelへscalar値を載せるためroughness値の応答だけを検査し、BRDF見た目、roughness clampの出力、D3D12 parity、compile failure recovery、性能は評価しない。BaseColor arithmeticはcandidate goldenおよびlegacy captureとの一致をsource上で検査するが、実測値はまだない。C++ sourceは未ビルド・未実行で、capture recordsも未生成。実行には明示許可が必要。

`tools/shader_graph_rd/analyze_shader_graph_rgba32f.py --capture-report <report>` は、BaseColor capture recordsがあればrawファイルのhashを検査し、sample座標からRGBAを再読込してreport内の数値と照合したうえで、golden/legacy/projection間のlane別絶対誤差と事前固定許容差の超過数を再計算する。これはreportの内部整合性確認であり、Core採用判定はしない。新しい解析sourceも未実行。

## Legacy Math projection拡張（2026-11-16、compiler-only）

Selected BaseColor Vector4 and Roughness Float adapters now map unclamped Add/Subtract/Multiply/Divide to typed operations. Divide preserves Core's positive epsilon denominator floor. BaseColor Subtract/Multiply/Divide each compile through DXC/HLSL and glslang/GLSL for Vulkan 1.2, with exact four-lane binary32 output matches. Roughness Subtract and negative-denominator Divide match the scalar oracle at six UV samples in both frontends (24 outputs). The expanded compiler summary reports 10/10 cases passed and the manifest validator passes.

これはoffline compiler evidenceで、GPU capture、Core loader、production adapter、Diligent binding、project save/reloadは未検証。次のruntime gateは前節のVulkan capture sourceであり、Divideのフルruntime挙動を網羅するものではない。

## 非対象

- backend-neutral Core IRへの昇格およびRaster shader適用境界の再設計
- GPU capture（D3D12/Vulkan）の paired run
- hot-path allocation の steady-state 計測

## 次の作業

1. SeparateColorのsource change後、`planned/separate_color_packed_mr.json`を含む既存契約/C++ compilation pathを許可後に確認し、RGB component loweringとsave/reloadを記録。
2. 追加した Vulkan capture source を許可後にビルド・実行し、Coreとtyped projectionの5 sample値およびraw capture reportを確認。
3. 2026-12-03のcanonical serialization、NodeGraph link guard、multiple-output rejection、loader値域検査、iterative deep traversalを、明示許可後に既存契約suiteで再確認する。deep graphのnode/link/byte/compile-time上限は測定して `supportedLimits` へ記録する。
4. production layer smokeを経て、D3D12/Vulkan paired runとsave/reload評価へ進む。
5. hot-path allocation の steady-state 計測。
6. graph version 3 の個別画像アセットを、二画像・sRGB/Linear・missing asset・8-resource limitでVulkan/D3D12 captureし、save/reloadと色・alpha応答を評価。

## Node-scoped Image Texture resource source (2026-12-03)

Image Texture nodes now carry stable project asset IDs and a per-node sRGB/Linear flag. Core lowering emits stable shader register slots and returns a fixed-capacity binding list; MeshRenderer resolves IDs through AssetDatabase only when the graph JSON changes, creates SRVs through the existing image importer, and binds them on the next prepare. Same asset plus interpretation shares a GPU resource. This keeps file decoding and allocation on the graph-change path and leaves identical-JSON calls on the existing compare-only path.

This remains source-only. AssetDatabase now serializes registry reads/writes and returns a copied path before image decoding; source-file replacement/relink with the same graph payload still does not invalidate the renderer automatically, and concurrent file replacement during decode is not evaluated. Diligent shader compilation, descriptor creation, GPU lifetime, Vulkan/D3D12 parity, image color/alpha behavior, save/reload, and performance have not been exercised. Do not treat this as accepted resource recovery or runtime parity; the paired capture listed above remains required.

## Normal Map coordinate spaces (2026-12-03)

The `NormalMap` node now supports Tangent, Object, and World input spaces plus OpenGL/DirectX green-channel convention. Tangent-space Color uses the UV-derived world tangent frame; Object-space Color is transformed by the instance inverse-transpose normal matrix; World-space Color is decoded directly. Tangent strength scales encoded XY, while Object/World strength blends the decoded direction with the geometric normal. A private tangent-encoded local remains for the direct tangent BSDF adapter so a BSDF `Normal UV` can override the node UV. All node outputs are world-space, so downstream `Separate XYZ`, `Combine XYZ`, and `Bump.Normal` consumers keep their coordinate-space meaning. The graph editor exposes the mode controls and preserves Tangent/OpenGL defaults for older graph JSON. This is source-only; no compile, contract suite, save/reload, or D3D12/Vulkan image capture was run.

## Typed spatial meaning schema (2026-12-04, source only)

The typed material program advances to schema 2 and records semantic kind, coordinate space, and normalization policy on value sockets. Geometry outputs identify World Position, World Normal, and World Direction; Texture Coordinate UV/UV1 identify their UV spaces; Normal Map and Bump outputs identify World Normal. Fresnel, Bump, and BSDF Normal inputs require World Normal and declare normalization at the consumer. Generic Vector3 inputs remain usable under an explicit interpret-in-target-space policy; known conflicting meanings are rejected during graph compilation and typed-program decoding. Schema-1 payloads remain decodable as unqualified legacy data. The production raster adapter still derives tangent-space overrides from the legacy NodeGraph and its paired Normal UV input; typed IR is not yet its source of truth. This metadata change does not alter generated HLSL for accepted links, but it changes compile diagnostics for known semantic conflicts. The planned normal-image matrix remains the acceptance route for Geometry, Normal Map, Bump, UV selection, mapped UV, and tilted geometry; no image or performance evidence is claimed.

## Versioned value and surface operation registries (2026-12-04, source only)

The schema-4 material-program envelope contains the schema-3 value subprogram and schema-4 surface subprogram. Both record backend-neutral semantic IDs and independent operation schema versions. The Core decoder resolves exact versions from static registries and verifies that surface operation IDs match their closure kinds; concrete sockets and parameters are still checked against Core node definitions. Schema-1/2 payloads remain readable as version-1 contracts, while schema-3 payloads retain versioned value operations and migrate surface kinds as version 1. The registries are not dynamic extension mechanisms, and the typed program still has no evaluator or renderer consumer. This source-only change does not alter production HLSL; no build, contract test, shader compile, save/reload, or GPU capture was run.

## 関連

- `docs/planned/MILESTONE_SHADER_GRAPH_RND_2026-11-13.md`
- `docs/planned/MILESTONE_EFFECT_PRODUCT_CAPTURE_PARITY_HARNESS_2026-11-15.md`
- `Artifact/src/Render/ArtifactIRenderer.cpp`（`setMaterialGraphJson` 接続）
- `ArtifactCore/include/Material/Material.ixx`
- `ArtifactCore/include/ShaderNode/ArtifactShaderNode.ixx`
