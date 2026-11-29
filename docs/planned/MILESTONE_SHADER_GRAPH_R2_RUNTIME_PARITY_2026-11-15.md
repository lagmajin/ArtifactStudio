# Shader Graph R2 — Runtime / Backend / Performance Parity

**最終更新:** 2026-11-25
**ステータス:** In Progress — 39-case CPU contractは39 PASS / 0 FAIL。対象Vulkan captureはPASSし、duplicate-stop tieのLegacy差、D3D12 parity、runtime recovery、performance計測が残る。

## 目的

`MILESTONE_SHADER_GRAPH_RND_2026-11-13.md` の R2（runtime/backend/性能評価）を、R0/R1 の静的監査から独立した作業単位として切り出す。R0/R1 の未検証項目を runtime 証拠に変えるのが目的。

## 未検証項目（R&D 文書より）

1. **D3D12 / Vulkan paired capture**: shader compile、Preview/final 画像、device loss/compile failure fallback、cache hit/miss。
2. **CPU compile 時間 / GPU 時間 / PSO 数・再生成 / VRAM / steady-state allocation**。
3. **render hot path に JSON parse / HLSL 再生成 / shader/PSO/resource 生成が入らないこと**の確認。
4. **compile failure 後の rollback**: `setMaterialGraphJson()` は JSON parse 失敗時に false を返し旧 graph を維持するが、`compileMaterialGraph()` が `ok=false` の場合は magenta fallback block を保存して PSO 再生成する。rollback 経路の実動作は未確認。
5. **PSO cache の実 hit/miss**: `makeMeshPipelineCacheName()` が atomic serial を含む名前を毎作成時に生成し、`hashHex` を名前へ渡していない。Diligent `IPipelineStateCache` の内部 compile key の挙動は未確認。

性能計測の再現条件は `evaluation_manifest.json` の `imageConditions.requiredEvaluationMatrix.performance.measurementProtocol` に記録した。baseline/candidate を同一 build・scene・backend・device・driverで対にし、各条件30 warmup frame後に200 steady-state frameを最低5 run測定する。steady-stateのCPU setup/GPU frameは計1000 frameからp50/p95/p99を報告し、cold compileは独立runごとのcache状態を明記して中央値と範囲を報告する（5標本からtail percentileは出さない）。present、cache/resource数、VRAM、CPU allocationも別phaseで記録する。baseline反復からノイズを出した後、candidate値を見る前に単位付き許容値を固定する。生サンプルをmanifestのperformance recordへ正規化する `tools/shader_graph_rd/analyze_shader_graph_performance.py` を追加した。計測器とruntime記録はまだなく、計画のみである。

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
  - その後、実際のバグ 4 件（matFloatLit / FailedLoad / SanitizedNodeIdentifiers / ColorRamp 2 件）を修正 → historical 37-case **PASS 25 / FAIL 12**。
- GPU capture 用の source case（`ArtifactModel3DAndLightLayerImageTest` / Vulkan RT acceptance target）は未ビルド・未実行。

この37-case集計後、`WrongDocumentKindRejectsLoadWithoutMutatingGraph` が `3002b27aa690b111286fc846698a1786281bcf5d`（2026-11-16 11:49 JST）で追加された。2026-11-25に38 casesを実行し、このcaseはPASS、全体はPASS 26 / FAIL 12。12 failuresは現manifestのexpected-failure候補と同じcaseで、全case logは `temp/shader-graph-r2/contract.log`（SHA-256 `605D9F9D648229D7B775AB3F3E9E08C846216894E3E1F1BB50830311F5EEFDC0`）。DLL未解決の初回起動後、vcpkg `debug/bin` と `bin` をPATHへ加えて実行した。

### 実行時の環境要件（再現用）

- link 時に `rc.exe` が必要: `C:\Program Files (x86)\Windows Kits\10\bin\10.0.26100.0\x64` を PATH へ追加しないと manifest 埋め込みで `RC Pass 1 ... failed (exit code 0)` になる。
- 実行時に vcpkg の debug DLL（`Qt6Cored.dll`, `tbb12_debug.dll`）が必要: `C:\vcpkg\installed\x64-windows\debug\bin` と `C:\vcpkg\installed\x64-windows\bin` を PATH へ追加しないと exit code `-1073741515`（DLL 未解決）で即終了する。
- `QT_QPA_PLATFORM=offscreen` を設定（GUI を開かない）。

### 初回CPU契約・Vulkan capture実行（2026-11-25、履歴）

以下は変換境界を修正する前の初回実行記録。最終の39-case CPU runと成功したVulkan captureは後掲の「CPU contract + Vulkan capture 実行更新」を参照。

- 既存 `out/build/x64-Debug-Agent` を再利用。source directory / Ninja / Debug / `ARTIFACT_BUILD_TESTS=ON` / `ARTIFACT_ENABLE_RAY_TRACING_TEST=ON` を確認し、再configureなしで両targetをbuildした。
- `ArtifactCoreShaderGraphContractTest`: 38 cases、PASS 26 / FAIL 12。新規の `WrongDocumentKindRejectsLoadWithoutMutatingGraph` はPASS。失敗12件は `CanonicalSerializationIgnoresNodeAndLinkInsertionOrder`, `MultipleMaterialOutputsRequireExplicitSelection`, `DuplicateInputLinksAreRejectedWithoutReplacingExistingGraph`, `FiniteJsonNumberOutsideFloatRangeIsDiagnosed`, `OutOfRangeNodeEnumIsDiagnosed`, `OutOfRangeGraphBaseColorAlphaIsDiagnosed`, `EmptyColorRampStopsAreNotSilentlyIgnored`, `ExcessColorRampStopsAreNotSilentlyTruncated`, `LinkRejectsPinsOwnedByAnotherGraph`, `LinkRejectsIncompatiblePinTypes`, `LinkRejectsMultipleWritersForOneInput`, `GraphTraversalHandlesDeepChainsWithoutStackFailure`。個別結果は前掲logに保存。
- `ArtifactCoreRayTracingAcceptanceTest` の `VulkanMeshRendererAcceptanceTest.CapturesLegacyAndDynamicRampAndRoughnessMathCandidatesOnVulkanMeshRenderer` だけをNVIDIA GeForce RTX 4070 Ti / Vulkan 1.4.341 / driver 98.352.0で実行。test targetはbuild成功し、Vulkan device初期化も成功したが、`renderer.setMaterialGraphJson(dynamic_ramp_legacy_uv.json)` がfalseを返し、最初の描画前に失敗。output directoryにcapture/reportは生成されなかった。
- 原因: fixtureの `TexCoord.UV` は Vector2、`ColorRamp.Fac` は Float。`NodeGraph::fromJson()` はPin typeの完全一致を要求し、不一致linkをskipした後 `loaded.ok=false` を返す。一方loweringの `matConvert()` はVector2→Floatを `.x` へ投影できる。このloader/lowering境界の不一致はArtifactCore submodule内であり、本作業では変更していない。fixtureも変更していない。
- Vulkan実行log: `temp/shader-graph-r2/vulkan-capture.log`, SHA-256 `0F622B95A8554A5602E60BE86534B6265227535C02DB6B3DA2335754632A3158`。capture出力先 `temp/shader-graph-r2/vulkan-capture/` は空。
- この時点では型変換境界の修正許可待ちで、captureは失敗として扱った。後続の最小修正と成功runをもってこのruntime gateは前進済み。

## 契約テスト失敗の分類（初回 20 件）

初回分類では「テスト側の誤り（修正対象）」「実際のバグ（実装欠陥）」「現行実装の既知ギャップ（expected failure）」の 3 種に分けた。表は分類の履歴を保持し、後続修正は各行と下記集計へ反映している。初回分類後に #3/#4/#7/#8/#19 の実装欠陥を修正済みと記録し、現在の未解決候補は12件。

| # | テスト | 分類 | 現行挙動 / 根拠 | 今回の扱い |
|---|---|---|---|---|
| 1 | `CanonicalSerializationIgnoresNodeAndLinkInsertionOrder` | 既知ギャップ | `toJson()` は `nodes`/`links` を格納順に出力。挿入順が違う等価 graph で JSON が一致しない | EF 登録 |
| 2 | `CompileHashTracksHelperAndBlockSource` | テスト側の誤り | `matEmitProceduralHelpers()` は graph 内容に関係なく helper 全文を常に出力するため `helperHlsl` は一致する。hash は helper+block の両方を畳み込む | 修正（下記） |
| 3 | `ColorRampInterpolationUsesExplicitDomainAndEaseMath` | **実際のバグ → 修正済み** | `matFloatLit()` を整数値に `.0` を補うよう修正。ColorNode の直接 `{}`f も matFloatLit 経由に変更 | 修正済み |
| 4 | `ColorRampFixtureClampsStopPositionsBeforeInterpolation` | **実際のバグ → 修正済み** | 同上 | 修正済み |
| 5 | `AllLegacySocketConversionsHaveExplicitExpressions` | テスト側の誤り | `matConvert()` の Vector3/Vector4→Vector2 は `v + ".xy"`（すでに float2 式）で、`float2(...)` ラップは出力しない | 修正（下記） |
| 6 | `MultipleMaterialOutputsRequireExplicitSelection` | 既知ギャップ | 複数 MaterialOutput は `ok=true` のまま storage 順先頭を採用。警告文も `Surface unconnected` 警告が先に入ると設定されない | EF 登録 |
| 7 | `FailedLoadPreservesExistingGraph` | **実際のバグ → 修正済み** | `kind` 不一致・`nodes` 欠落/非配列を拒否、skipped link 時は graph を置換しないよう fromJson を修正 | 修正済み |
| 8 | `TypeMismatchLinkDoesNotReportSuccessfulDocumentLoad` | **実際のバグ → 修正済み** | `fromJson()` が型不一致 link を含む staged graph を reject し、既存 graph を置換しない（#7 の staged-load 修正と同じ境界） | 修正済み |
| 9 | `DuplicateInputLinksAreRejectedWithoutReplacingExistingGraph` | 既知ギャップ | 同一 input への複数 link を格納し、解決時に storage 順先頭を採用 | EF 登録 |
| 10 | `FiniteJsonNumberOutsideFloatRangeIsDiagnosed` | 既知ギャップ | `1e100` を double→float 変換で inf にし、診断なし | EF 登録 |
| 11 | `OutOfRangeNodeEnumIsDiagnosed` | 既知ギャップ | `op:17` を範囲検査せず `static_cast` で正規化 | EF 登録 |
| 12 | `VoronoiFixtureConnectsCellColorAndDistance` | テスト側の誤り | `sqrt` は helper 内 `dist = sqrt(dist)` で実行され、block は `artMatGraph_voronoi(voronoi_p, voronoi_Distance, voronoi_cell)` として out 引数で渡すだけ | 修正（下記） |
| 13 | `OutOfRangeGraphBaseColorAlphaIsDiagnosed` | 既知ギャップ | RGB の alpha literal は [0,1] 検査なし（Principled Alpha のみ `saturate`） | EF 登録 |
| 14 | `EmptyColorRampStopsAreNotSilentlyIgnored` | 既知ギャップ | 空 stops を受理し、lowering で黒 fallback | EF 登録 |
| 15 | `ExcessColorRampStopsAreNotSilentlyTruncated` | 既知ギャップ | loaderは64 stopsを超えると無言で切り捨てる。65 stopsを受理するなら全件保持し、拒否/正規化するなら明示診断する契約を要求 | EF 登録 |
| 16 | `LinkRejectsPinsOwnedByAnotherGraph` | 既知ギャップ | `NodeGraph::link()` は owner graph を検査しない | EF 登録 |
| 17 | `LinkRejectsIncompatiblePinTypes` | 既知ギャップ | `link()` はPinType互換性を検査しない。初版テストのFloat→Vector4はloweringで変換可能な組み合わせだったため、検査対象を非変換のShader→Floatへ修正 | EF 登録。修正後suiteを再実行 |
| 18 | `LinkRejectsMultipleWritersForOneInput` | 既知ギャップ | `link()` は single-writer を強制しない（2 本保持） | EF 登録 |
| 19 | `SanitizedNodeIdentifiersDoNotCollide` | **実際のバグ → 修正済み** | `sanitizeShaderId` で非識別子文字（`-` 等）を `_XX` にエスケープし、`base-color` と `base_color` が衝突しないように修正 | 修正済み |
| 20 | `GraphTraversalHandlesDeepChainsWithoutStackFailure` | 既知ギャップ | 深さ上限・診断が未定義（2048 chain をそのまま `ok=true` で compile）。`evaluation_manifest.json` の `supportedLimits` も全て `null` | EF 登録 |

集計（修正後）: テスト側の誤り 3 件（#2 / #5 / #12、修正済み）、実際の不具合4件（影響するtest caseは#3 / #4 / #7 / #8 / #19。#7/#8は同じstaged-load修正で解消）、既知ギャップ12件（EF候補）。修正後の契約テスト結果: 37 件中 PASS 25 / FAIL 12。#3 / #4 はテストの期待（`1.0f`）が正しく、実装が不正 HLSL を出していたためテストは変更せず EF とした。

### 既知ギャップの着手順（2026-11-25）

12件の expected failure は一括で解消せず、データを受け入れる境界の安全性から順に扱う。以下は既存分類とソース記述に基づく作業順であり、実装変更・再実行の結果ではない。

| 順 | 対象ケース | 次の実装境界 | 完了条件 |
|---|---|---|---|
| 1 | 重複 input の load (`DuplicateInputLinksAreRejectedWithoutReplacingExistingGraph`) | 既存の staged load に duplicate input 検査を加え、commit 前に拒否 | 重複 writer を含む JSON が `false` を返し、既存 graph が不変。診断に安定した分類がある |
| 2 | `LinkRejectsPinsOwnedByAnotherGraph` / `LinkRejectsIncompatiblePinTypes` / `LinkRejectsMultipleWritersForOneInput` | `NodeGraph::link()` の事前条件 | graph 所有・方向・型互換・single-writer を拒否し、失敗時に link collection が不変 |
| 3 | `CanonicalSerializationIgnoresNodeAndLinkInsertionOrder` | `toJson()` の canonical 順序 | 論理的に同一な graph を異なる挿入順で作り、serialize→load→serialize の canonical JSON が一致 |
| 4 | 数値・enum・ColorRamp の範囲ケース | JSON decode / node parameter validation | float overflow、enum 範囲外、BaseColor alpha 範囲外、空/過剰 ramp stops を許容範囲付きで拒否または明示診断 |
| 5 | `MultipleMaterialOutputsRequireExplicitSelection` / `GraphTraversalHandlesDeepChainsWithoutStackFailure` | compile entry validation と traversal limits | 出力の暗黙選択を拒否または明示選択させ、深さ・node/link 上限で bounded に診断 |

`FailedLoadPreservesExistingGraph` と型不一致 link の staged rejection は既に修正済みで、期待失敗リストには含めない。順1を先にする理由は、重複 writer を持つ document の受け入れを閉じ、既存 graph を保全する境界を完成させるため。順2は編集 API の状態不変条件、順3は永続化・hash の安定性を担う。後続の値域・出力選択・深さ制限は、上記のデータ境界が固まってから進める。各項目は ArtifactCore サブモジュールの変更を伴うため、親 repo のこの作業では実装せず、ユーザーが対象 repo の編集を明示した段階で着手する。

### CPU contract + Vulkan capture 実行更新（2026-11-25）

ユーザー許可の範囲で ArtifactCore に最小修正を入れた。`NodeGraph::fromJson()` はリンク方向・存在確認の後、既存 `matConvert()` が lowering できる数値型変換を受理する。直接 `NodeGraph::link()` の契約は変更せず、Shader/Texture 型の不一致は引き続き拒否する。契約テストには `dynamic_ramp_legacy_uv.json` の Vector2→Float と `texcoord_math_roughness.json` の Vector2→Vector4 / Vector4→Float のロード・compile確認を加えた。

Vulkan初回captureは全ゼロだった。logの `ViewMatrix` 未宣言を調査し、material graph epilogueがPS側でのみ参照するview行列をPSOへバインドしていないのが原因と特定した。MeshRendererのPS sourceに既存定数バッファと同layoutの `GraphViewConstants` を追加し、PS stageにも既存constant bufferをbindingした。これで再実行したcapture testはPASSし、描画値を取得した。

- CPU: 39 cases、**27 passed / 12 failed**。失敗はmanifestの既知expected-failure 12件と一致。case auditで `LinkRejectsIncompatiblePinTypes` の初版が変換可能なFloat→Vector4を拒否させていた誤りを見つけ、真に非変換のShader→Floatへ修正した。修正版でも直接 `NodeGraph::link()` が不正linkを保持し、このcaseは残る11件とともにFAIL。最新log `temp/shader-graph-r2/contract-final-assertion-fix.log`, SHA-256 `3E1FF85395B38643DF45A191D39498A7CB043C218CFFCC7744C29D452F51E73E`（exit code 1）。既存 `x64-Debug-Agent` build treeで対象だけ再build。初回linkはSDK `rc.exe` 未検出で失敗したが、記録済みSDK binをPATHへ加えた再試行でbuild成功。build logsは `build-contract-test-assertion-fix.log` と `build-contract-test-assertion-fix-retry.log`。
- Vulkan: `VulkanMeshRendererAcceptanceTest.CapturesLegacyAndDynamicRampAndRoughnessMathCandidatesOnVulkanMeshRenderer`、NVIDIA GeForce RTX 4070 Ti / Vulkan 1.4.341 / driver 98.352.0、**Core修正後もPASS**。report `temp/shader-graph-r2/vulkan-capture-after-core-fixes/shader-graph-ramp-vulkan-capture.json`, SHA-256 `AA8A396A87233321D9A13FEF5FDEFC5FF216E4F5CDA979BD6E6DCC4F5BFDAF8E`。legacy RampとcandidateのRGBA32F raw captureはそれぞれ1 MiB。
- Offline raw-capture analyzer `tools/shader_graph_rd/analyze_shader_graph_rgba32f.py` は再取得reportのhash検査とsample値のraw-file再計算を完了。結果 `temp/shader-graph-r2/vulkan-capture-after-core-fixes/analyzer-report.json`。analyzerはthresholdを指定せず、品質合否は判断しない。
- Dynamic candidateは5つのRamp factor全てで独立 formula goldenと全4 channel一致。Legacy Core repeat captureは決定的だった。ちょうどfactor `0.5` は同位置duplicate stopに当たり、Legacy Coreは赤、candidate/formula goldenは緑を返すため、legacy-vs-candidateにこの一点のRGB差がある。Coreの `std::sort` duplicate-stop順序は安定契約ではないため、この点を全面parityとは扱わず、candidateのtie policyとCore挙動差として記録する。
- Roughness Math legacy path / projected candidateは5つのUV0.x sampleすべてCPU goldenと一致。BaseColor Add/Subtract/Multiply/positive-floor Divideは4 RGBA lane × 5 sampleでlegacy/candidate/goldenが一致。
- これは同一 Vulkan MeshRenderer内の特定fixture/candidate captureであり、D3D12比較、production graph adapter、save/reload、compile-failure後のeffective-material回復、性能測定、steady-state allocationの証拠ではない。残り12 CPU contract failureも未解決。

### CPU contract source assertion audit（2026-11-25）

この節は直前の39-case CPU log記録を、テスト前提監査後の再実行で更新する。`LinkRejectsIncompatiblePinTypes` は変換可能なFloat→Vector4を拒否させていたため、非変換のShader→Floatへ修正した。`ExcessColorRampStopsAreNotSilentlyTruncated` は「拒否/診断、または65件全保持」を検査するよう明確化した。実装sourceと実行結果の両方で、現loaderが65件を受理後64件へ無言切り捨てすることを確認した。修正版suiteも39 cases、27 passed / 12 failed（exit code 1）で、失敗は期待失敗一覧と一致する。

最新log `temp/shader-graph-r2/contract-final-contract-audit.log`、SHA-256 `2987B06D942CC675C8DE59AE73E644B0B78B48A8185F7758642DE6A0E6896799`。既存 `x64-Debug-Agent` build treeを再利用し、CPU contract targetのbuildは成功。build log `temp/shader-graph-r2/build-contract-test-no-truncation.log`、SHA-256 `D7F84ACECCC65C9F38EE4A533E9DEB495DF517B03F8F030F6654E2F0E9DE399E`。

### ArtifactCore contract-boundary fixes（2026-11-25）

明示許可後、ArtifactCoreの `ArtifactShaderNode.cpp` に限定して残りの契約境界を修正した。`NodeGraph::link()` はgraph所有pin、方向、lowering可能な型変換、single-writerを確認してから追加する。JSON loaderはparameter適用を含めstaged loadを失敗時にcommitせず、finite binary32範囲外、enum範囲外、RGB alpha範囲外、ColorRampの明示empty stopsと64件超を診断する。Rampの64件上限は従来の無言切捨てを明示拒否へ変更した。compileは複数Material Outputを拒否し、DFSは最大1024 node深度超を診断する。

既存 `out/build/x64-Debug-Agent` treeで `ArtifactCoreShaderGraphContractTest` を再buildし、39/39 PASS、exit code 0を確認した。log `temp/shader-graph-r2/contract-parameter-boundaries.log`、SHA-256 `095DC311AD577813A58ACF7C1AF72112A4F4C88DB3D4D85BC49C557B7DA79E9F`。build log `temp/shader-graph-r2/build-cpu-parameter-boundaries.log`、SHA-256 `D844836E815573B43D94C8445D78A2C787DF260D5E7AE3F0A0B70C5782700303`。manifestとsource observationsを同期しvalidatorはPASSした。対象Vulkan captureはこのCore変更後に再確認する。

### Identifier collision capture の更新（2026-11-25）

`identifier_collision_compile_failure.json` は sanitizer 修正前の衝突入力であり、現在は backend compile failure を起こす fixture ではない。従来の Raster capture source はこの fixture を backend failure と誤認して clear-color-only 出力を期待していたため、現行の修正を壊れた経路として判定する状態だった。source を更新し、fixture の `base-color` / `base_color` ID を安全な `base_color_left` / `base_color_right` に置き換えた control graph と、元 fixture の全画面 linear RGBA32F を同一 Vulkan route で比較する構造にした。候補と control の完全一致に加え、両者が既存の missing-output fallback capture と異なり、候補中心画素が clear color と異なることを要求する。これにより両者が fallback へ落ちた一致と PSO 不在による clear-only 出力を合格にしない。合否条件は ID だけが異なる同一意味 graph の全チャンネル完全一致（最大絶対差 0）で、image quality / backend parity の主張には使わない。capture は未ビルド・未実行。実際の backend compiler failure injection と rollback は依然 runtime-unverified。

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

### 性能証跡 analyzer の境界（2026-11-25）

`tools/shader_graph_rd/analyze_shader_graph_performance.py` は独立した生サンプルJSONを検査・集計し、manifestの `performanceMeasurementRecordSchema` 形式へ正規化する。入力は `measurementKind` を `distribution` / `counter` / `snapshot` から明示し、metric名から種別を推測しない。各recordはrevision/build/compiler/backend/GPU/driver/route/resolution/scene/計測器条件を含むcontextを必須とし、paired比較時に全項目の一致を要求する。各sampleに `pairId` を要求し、条件ごとのrun IDと対照条件のrunを対応付ける。steady-state recordは5 paired run以上、各runちょうど200個の連続frame sampleを要求し、不足・欠落を含むデータは正規化しない。cold-compile recordは `cacheState` を必須にし、空値や非文字列を拒否する。また、独立したprocess/run identityを持つ5 run以上、各run 1 sampleに限定し、paired baseline/candidate間で同じ `pairId` のprocess/run identityが異なることを要求する。出力にはpooled summaryに加えてrun別summary、pair別summaryとsteady-state frame範囲を含める。`--compare-baseline <record> --compare-candidate <record>` は、metric/phase/unit、runtime context、pair ID・sample indexが一致する正規化record同士を照合し、candidate−baselineのsample差、pair別差、集計を出す。これは差分解析であり、合否閾値を適用しない。`--capture-report <report>` を渡すとreportのSHA-256と、reportに実際に存在するbackend/adapter/device/build/compiler metadataを性能recordへ結び付け、reportに値があるbackend/adapter/device type/build/compiler identityは計測contextと一致することを検証する。report側で値が省略された項目は `not-reported` として残し、計測contextとの一致を証明した扱いにしない。`--append-to-evidence-record <envelope>` はmanifestの必須フィールドを持つcapture envelopeを読み、性能recordを `performanceMeasurements` に追加したenvelope全体を出力する。これらは計時器ではなく、既存の `CapturesLegacyAndDynamicRampAndRoughnessMathCandidatesOnVulkanMeshRenderer` reportにも未接続である。同report sourceにはVulkan、adapter、device type、capture解像度、fixture/raw capture hashがある一方、build identityとshader compiler versionは公開されず、CPU/GPU timing、PSO/cache counters、VRAM、allocation/resource countsも出力しない。そのため現reportから性能値を再構成しない。実測に進む前に、計測器を追加し、build/revision/backend/device/driverとcapture/evidence run IDを結ぶ必要がある。analyzerは未実行で、性能証跡recordは空のまま。

生測定値とreportが取得できた後は、入力のevidence envelopeを上書きせず別ファイルへ出力する。

```powershell
python tools/shader_graph_rd/analyze_shader_graph_performance.py --input <measurement.json> --capture-report <capture-report.json> --append-to-evidence-record <evidence-envelope.json> --output <evidence-envelope-with-performance.json>
```

## Legacy Math projection拡張（2026-11-16、compiler-only）

Selected BaseColor Vector4 and Roughness Float adapters now map unclamped Add/Subtract/Multiply/Divide to typed operations. Divide preserves Core's positive epsilon denominator floor. BaseColor Subtract/Multiply/Divide each compile through DXC/HLSL and glslang/GLSL for Vulkan 1.2, with exact four-lane binary32 output matches. Roughness Subtract and negative-denominator Divide match the scalar oracle at six UV samples in both frontends (24 outputs). The expanded compiler summary reports 10/10 cases passed and the manifest validator passes.

これはoffline compiler evidenceで、GPU capture、Core loader、production adapter、Diligent binding、project save/reloadは未検証。次のruntime gateは前節のVulkan capture sourceであり、Divideのフルruntime挙動を網羅するものではない。

## 未完了の評価範囲

- D3D12 / Vulkan paired captureとbackend間画像・resource-state比較
- production layer経由のsave/reload、compile failure後のeffective materialと回復
- CPU contract failureは解消。残る範囲はVulkan再確認、duplicate-stop tieの仕様判断、D3D12 parity、runtime recovery、performance計測
- shader compile時間、CPU/GPU時間、PSO/cache、VRAM、steady-state allocation計測

## 次の実装候補: renderer entryのJSON変換をsteady-stateから外す

2026-11-25のread-only call-chain traceで、JSON変換はフレーム経路にあると確認した。`Artifact3DModelLayer::draw()` (Artifact/src/Layer/Artifact3DModelLayer.cpp:2990) は通常のmeshを `ArtifactIRenderer::drawMesh()` (同3313) へ渡す。final renderでは `ArtifactCompositionRenderController.cpp:46158-46255` が条件成立時に同じ `layer->draw()` をBeauty/Emission/Normal/Velocity/Object ID/Material ID/Albedo/Position/UVの各出力で呼ぶ。AOV targetが存在する場合、1 layerあたり1 frameで最大9回のmesh経路になる。

各経路で `ArtifactIRenderer.cpp:2837-2838` は `material.materialGraphJson()` を値取得して `static_cast<std::string>` する。`Material::materialGraphJson()` は ArtifactCore `Material.cpp:814` で `UniString` を値返却し、`UniString` copy constructor (`UniString.cpp:99`) は `new Impl(other)`、UTF-8 conversion (`UniString.cpp:190-193`) は `QString::toUtf8()` と `std::string` 構築を行う。その後の `MeshRenderer::setMaterialGraphJson()` はCore側の既存文字列と比較して同一payloadならcompileを省くが、この入口変換後なので毎回のコピー/変換は避けられていない。これはコード上のアロケーション経路の確認であり、計測値ではない。

次の修正候補は、`Material::materialGraphJsonRef()` のような所有Materialへのconst参照と `MeshRenderer::setMaterialGraphJson(const UniString&)` を追加し、Renderer側で保存済みsourceとの比較を変換前に行う経路。payloadが変わった時だけ `UniString`→UTF-8 `std::string` を一度生成して既存loaderへ渡す。std::string overloadは互換用途として残す。これなら既存graph ownershipとshader behaviorを保ちつつ、同一JSONの描画/AOV反復から深いUniString copy、toUtf8、std::string確保を外せる見込みだが、実装・allocation計測前の設計候補である。`Artifact` と `ArtifactCore` の両child APIをまたぎ、型/lifetime/ABIに関わるため、実装にはArtifact側編集の明示許可が必要。CPU contractと対象Vulkan caseの再build/runについて既に許可された範囲は利用できるが、他backendの実行は含まない。計測はmanifest protocolに沿い、同一revision・build・scene・backend・deviceで5 paired run、各200 steady-state frameに計時とallocation/resource countersを記録する。Vulkan単独ではbackend parityを主張せず、D3D12 laneは別の明示許可後に測る。

## 再現・証跡

- CPU 39-case log: `temp/shader-graph-r2/contract-parameter-boundaries.log` (39 pass / 0 fail)
- Vulkan report: `temp/shader-graph-r2/vulkan-capture-after-core-fixes/shader-graph-ramp-vulkan-capture.json`
- RGBA32F analyzer output: `temp/shader-graph-r2/vulkan-capture-after-core-fixes/analyzer-report.json` (hash-verified; no quality decision)
- Build tree: `out/build/x64-Debug-Agent`、Ninja/Debug、`ARTIFACT_BUILD_TESTS=ON`、`ARTIFACT_ENABLE_RAY_TRACING_TEST=ON`; source treeとtoolchainの一致を確認済み。CMake再configureなし。

### R&D manifest validatorの再同期（2026-11-25）

許可済みCore変更後にR&D validatorが4件失敗したため、固定データと検査条件を突き合わせた。MixRGB/Math goldenは入力や数値ではなくsource digestだけが古かったため再生成し、manifestの参照hashも同期した。Vector3 Dot validatorはDotを次のFloat Addへ接続するfixtureなのに、途中のDot nodeを最終returnと誤認していたため、合成グラフの `n_sum_result` を検査するよう修正した。Operation registry reportはmanifestが自身のreport SHAを含む循環hashだったため、self-pinを除くcanonical manifest projection digestへ切り替え、reportを再生成した。関連manifest hashも再同期し、`python tools/shader_graph_rd/validate_shader_graph_manifest.py` が **Shader Graph R&D manifest is consistent.** を返すことを確認した。

同validatorは最新39-case CPU executionのpass/fail件数、source case数、expected-failure名一覧を相互照合する。今回は39 PASS / 0 FAILでexpected-failure一覧は空。ignored `temp` logが存在する環境では、記録SHAとGoogleTest summaryも照合する。Vulkan captureの対象test、PASS状態、4本の256×256 RGBA32F raw出力、comparison summary、未実施範囲も必須契約とする。Core修正後のVulkan run log、capture report、raw RGBA32F、analyzer reportはローカルに存在する場合、記録SHA/sizeとpassing test/device metadataを照合する。生成物がcheckoutにない場合は不存在だけを理由に失敗させない。

これはsource/fixture/manifestの内部整合性であり、shader runtime・画像品質・別backend parity・性能の評価結果ではない。

### 性能analyzerのcold compile契約（2026-11-25）

analyzer reviewで、manifestが要求するcold compileのcache stateと独立run/process identityが未記録でも、性能recordとして正規化できる隙間を確認した。analyzerはcold-compile recordの `cacheState`（非空文字列）、独立run 5件以上、各run 1 sampleを要求する。paired比較では各pairのcache state一致と、baseline/candidateで異なるrun identityを要求する。条件をmanifest schemaへ反映し、schema validatorがanalyzer定数と照合するよう同期した。operation registry auditもmanifest更新後に再生成した。

manifest validatorはPASS。生測定を使ったanalyzer動作確認は実施しておらず、測定recordも存在しないため、ここで性能結果やanalyzer全機能の実行検証を主張しない。

capture reportをperformance recordへ添付する境界も確認した。reportに実在するbackend、adapter、device type、build identity、shader compiler identityは、performance contextの同項目と一致しなければ拒否する。Vulkan captureの `deviceType` はDiligent enum整数なので10進文字列へ正規化する。現capture reportのbuild/compiler値は「このharnessでは未公開」を明示するplaceholderのため `not-reported` とし、計測contextとの一致を証明した扱いにしない。envelopeへ既に保存されたcapture metadataも、再利用時に同じcontext照合を行う。照合フィールド対応と正規化規則もmanifest schemaとvalidatorに含めた。

## 関連

- `docs/planned/MILESTONE_SHADER_GRAPH_RND_2026-11-13.md`
- `docs/planned/MILESTONE_EFFECT_PRODUCT_CAPTURE_PARITY_HARNESS_2026-11-15.md`
- `Artifact/src/Render/ArtifactIRenderer.cpp`（`setMaterialGraphJson` 接続）
- `ArtifactCore/include/Material/Material.ixx`
- `ArtifactCore/include/ShaderNode/ArtifactShaderNode.ixx`
