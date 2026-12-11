# MILESTONE: EXR AOV オフライン配線・2D意味論・Cryptomatte仕様適合 (2026-12-09)

**最終更新:** 2026-12-11
**ステータス:** In Progress（Phase A〜D 実装済み・静的確認のみ。ビルド・テスト・実機確認は未実施＝ユーザーが本ラウンドのビルドを許可しなかったため。受入手順は §9）
**関連:** `Artifact/docs/MULTI_CHANNEL_OUTPUT_DESIGN_2026-04-30.md`（現状記述が陳腐化、本mileで訂正）、`docs/analysis/IMAGE_PIPELINE_AUDIT_2026-08-02.md:316,332-336`、`tools/CryptoMatteLab/README.md:121-148`

## 1. 目的

Render Queue の EXR AOV 出力を「選んだチャンネルが約束通り出る」状態にし、2Dコンポジションでの AOV 意味論を定義・実装し、Cryptomatte を仕様適合させる。

## 2. 現状（2026-12-09 実コード照合で確定）

**既に実装済み（作り直し禁止）:**

- writer: `ImageExporter::writeMultiChannel`（`ArtifactCore/src/IO/Image/ImageExporter.cpp:667-838`）— OIIO経由の名前付き22チャンネルEXR、half/float、アトミック書込み
- readback: `ArtifactIRenderer::readbackToMultiChannelImage`（`Artifact/src/Render/ArtifactIRenderer.cpp:6417-6616`）— 全チャンネル対応。aux source 不在時はそのチャンネルを黙ってskip
- Viewport G-buffer: auxターゲット確保・束縛（`ArtifactCompositionRenderControllerFrameExecution.cpp:2508-2521,2770-2920`）と `drawGpuLayer*ToTarget` producer 群（`ArtifactCompositionRenderControllerGpuPasses.cpp:1558-1752`）。ただし全て `layer->is3D()` ゲート付き
- Render Queue: チャンネル選択UI（`ArtifactRenderOutputSettingDialog.cpp:2551-2587`、11グループ）、ジョブ永続化、欠落チャンネルのハード失敗（`ArtifactRenderQueueService.cpp:9924-9932`）、Velocity＋Depth はオフラインでも生成（velocity target束縛 `:9049-9052`、producer `:9769-9806`）

**欠けているもの（本mileの対象）:**

1. **オフライン producer 配線**: Render Queue は Velocity のみを束縛・生成する。Normal/ObjectId/MaterialId/Albedo/Emission/Position/UV を選ぶと欠落エラーで失敗する（Viewport側producerは存在する）
2. **2D AOV の意味論と生成**: producer は全て3D限定。2Dレイヤーの ObjectId / Velocity は未定義・未生成。Depth は生DSV readback（device depth 0..1）で、2Dコンポでの意味は未定義
3. **Cryptomatte の仕様非適合**: `nameToFloat` が24bit切り捨ての数値化で仕様の `uint32_to_float32` ビットキャストでない、`CryptoImage` は1ID/px（rankなし）、manifest形式の逆転・`conversion` 属性欠落、チャンネル名末尾の仕様差（`tools/CryptoMatteLab/README.md:121-148`）。加えて `ImageExporter` のドラフト合成（`:698-746`）は Render Queue が書く動的ID表記と不一致で到達不能の疑い。CryptoMatteLab本体は未実行
4. **設計メモの陳腐化**: `MULTI_CHANNEL_OUTPUT_DESIGN_2026-04-30.md:7-9` の「writerはプレースホルダ」「readbackはbeauty+depthのみ」「Render Queue未配線」は現行コードと一致しない

## 3. 設計判断（2D意味論）

| チャンネル | 3Dレイヤー | 2Dレイヤー | 根拠 |
|---|---|---|---|
| ObjectId | 既存mesh ID pass（最前面ID） | **新規**: solo描画で実測した被覆寄与が最大のレイヤー（支配的レイヤー）のIDをfloat符号化。寄与は前面レイヤー群の累積被覆で減衰させる（painter's algorithm） | 3D側の「最前面ID/px」契約に揃える。rank付き被覆はCryptomatte側の責務とし、ObjectIdは単一IDに留める |
| MaterialId | 既存mesh ID pass | **新規**: ObjectIdと同じ支配規則で.materialKey（`layerName\|material`、3Dモデルは `materialSignature()`）のIDを生成 | Cryptomatte material sidecar とflatチャンネルの一貫性のため |
| Velocity | 既存（NDC差分×(0.5,-0.5)、+0.5符号化、readbackで復号、メタデータ `ndc_delta_xy`） | **新規**: レイヤー変形のフレーム間差分をNDC差分として同形式で符号化。`v(p) = T_frame(p) − T_prev(p)`（NDC単位） | 3D側の単位系に揃え、コンポジット先（Nuke等）での解釈を統一する |
| Depth | 既存DSV readback | 既存のまま（device depth）。**捏造しない** | 2D描画は深度を書かないため、値の意味はメタデータ開示済み（`device_depth_0_1`）のまま。不明な2.5D深度のfabricateはしない |
| Normal / Albedo / Emission / Position / UV | Viewport producerをオフラインでも実行 | 生成しない（対象外として明示） | 2Dレイヤーに幾何法線・マテリアルは存在しない。黙って0で埋めず、選択時は既存の欠落エラー契約を維持する |

- 新規シグナル/スロット、QImage/QPainterの本流採用はしない（AGENTS.md）。2D AOV生成は Render Queue のコールドパス（書き出し時）でのみ実行し、ホットパス（フレーム毎プレビュー）には入れない
- 生成は明示関数のみ（暗黙変換禁止）。チャンネル不在時は既存の明示エラーとし、サイレントな0埋めをしない

## 4. フェーズ

| Phase | 内容 | 主な対象 |
|---|---|---|
| A | オフラインproducer配線: Render Queue で全auxターゲットを確保・束縛し、Viewportと共有のproducerを呼ぶ。最小縦切り = 3Dレイヤー1個のコンポで Normal＋ObjectId がEXRに出ること | `ArtifactRenderQueueService.cpp`、Viewport producer群の共有（呼び出しのみ、Viewport側の挙動は変えない） |
| B | 2D意味論の実装: ObjectId（最前面レイヤーID×被覆）＋Velocity（変形差分の符号化）を書き出し時コールドパスで生成。3Dレイヤー混在時は3D passの値と2Dの値を合成規則で衝突させない（3Dが勝つ範囲を明記） | `ArtifactRenderQueueService.cpp`（既存Velocity経路の隣） |
| C | Cryptomatte仕様適合: `nameToFloat` のビットキャスト化、`CryptoImage` のrank付きペア保持、manifest／チャンネル名／必須属性の仕様適合、ドラフト合成との一本化（到達不能なドラフト経路の除去または接続） | `ArtifactCore/include/Image/Cryptomatte/*`、`src/Image/Cryptomatte/*`、`ImageExporter.cpp` ドラフト部、`tools/CryptoMatteLab` への回帰確認手順の記録 |
| D | 設計メモ訂正＋本mileの状態更新 | `Artifact/docs/MULTI_CHANNEL_OUTPUT_DESIGN_2026-04-30.md`、`docs/planned/MILESTONES_BACKLOG.md` |

Phase C は `ArtifactCore`（子リポジトリ）の変更を含む。本mileの起票とユーザーの「C5全体を実装」指示を、Core編集の明示依頼として扱う。`ArtifactWidgets` は変更しない。

## 5. 受入条件（ビルド許可後に確認）

- 3Dレイヤーを含むコンポで Normal/ObjectId/MaterialId/Albedo/Emission/Position/UV/Velocity/Depth を Render Queue EXR に書き出し、外部ツール（Nuke/Blender相当のEXRリーダ）で全チャンネルが読める
- 2Dのみのコンポで ObjectId/Velocity が3 §の定義通り生成され、Normal等を選択した場合は従来通り明示エラーになる。サイレントな0埋めチャンネルが混入しない
- Cryptomatte: 公式テストベクタ（CryptoMatteLab内蔵）に対し `nameToFloat`・manifest・被覆rankが一致する。単一IDのドラフト出力が残存しない
- 既存の通常EXR（beautyのみ）・連番出力の回帰が無い（基準画像比較）
- D3D12/Vulkan 両lane、half精度での書き出し確認

## 6. リスク

| # | 項目 | 対処 |
|---|---|---|
| R1 | Viewport producerの共有方法によってはプレビューの挙動が変わる | producer関数の「呼ぶだけ」共有に限定し、Viewport側コードは変更しない。変更が必要な場合は本表に追記してから触る |
| R2 | 2D Velocity の変形評価コスト（毎フレーム全レイヤー×2フレーム評価） | 書き出し時のコールドパスに限定し、前フレーム評価は既存Velocity経路の `goToFrame(N-1)` 往復に相乗りする |
| R3 | Cryptomatte仕様の詳細がリポジトリ内に全ては無い | Labの指摘範囲に限定して適合させ、リポジトリ外の仕様推測を実装根拠にしない。不明点は本mileに未決として残す |
| R4 | 本ラウンドはビルド禁止のため、コンパイル・実機確認が無い | 全Phaseを「静的確認まで」と明記し、受入は §5 で別途許可後に行う |

## 7. 実装記録（2026-12-09、静的確認のみ）

- **Phase A**: `ArtifactRenderQueueService.cpp` — ジョブのチャンネル要求から `AuxiliaryTargetRequest` の全AOVフラグを立て、初期化ゲートに `auxAovRequested` を追加、全SRVを束縛し、Velocityと同型のmesh-only producerループで Emission/Normal/Albedo/Position/UV/ObjectId/MaterialId を生成（IDは `CryptoSample::nameToFloat`、materialKey規則はViewportと同一）
- **Phase B**: 同ファイルreadback直後のCPUパス — 全レイヤーを前面順にsolo描画し被覆寄与（前面累積で減衰）を実測。支配的レイヤーの ObjectId/MaterialId をGPUの零ピクセルへ補完し、2D Velocity は `getGlobalTransformAt` のフレーム間変位をNDC差分として符号化。ranked top-2寄与から `CryptoImage` sidecar（object/material）を生成し `FrameRenderOutput` 経由でExporterへ渡す。3Dレイヤーも被覆減衰に参加させる（2Dが3Dピクセルを奪わない）。GPU IDのみのピクセルはbeauty alpha被覆の単一rank sampleとしてsidecarへmerge
- **Phase C**: `CryptoPixel.cpp` のID符号化を仕様化（24bit切り捨て撤廃＋指数補正＋ビット再解釈、`floatToId` もビット再解釈）、`CryptoImage` のmanifest向き修正・零/非有限ガードの適正化・`fromRankedBuffers` 追加、`CryptoExrWriter` の7桁小文字metadata key・`conversion`属性・小文字suffix化、`ImageExporter` のドラフト合成（単一ID+alpha、ハードコード `00000000` キー）を削除しranked sidecarからの実チャンネル＋属性生成へ置換。`tests/ArtifactCore/CryptomatteContractTest.cpp` と `tests/Artifact/RenderQueueLayerImageIntegrationTest.cpp`（validatorのpacked条件を仕様形不変条件へ、ドラフト専用テスト2件を新APIへ、CMakeのgtest_filter連動）を更新
- **保持した互換**: `populateCryptomatteDraftAttributes` の呼び出しはmain経路にも維持（`artifact.cryptomatte.*` 属性と標準属性を従来通り出力）。CPUパスのmanifestは全レイヤー登録とし、Exporterが書く標準属性と内容を一致させた。レガシー `renderSingleFrameGPU`（呼び出し元なし）は無変更
- **未解決事項**: 2D+3D混在ピクセルでは ObjectIdフラットチャンネルはGPU値優先、Cryptomatteは寄与ranked（支配的レイヤーが前面2Dならそちら）が入るため、両者が食い違う範囲がある。3Dのrank≥1（半透明の奥の被覆）はsidecarに含まれない。trueなranked 3D被覆はdeep AOV側の課題として残す

## 8. 検証状況

- 2026-12-09: 起票＋静的調査＋実装。`ImageExporter.cpp`、`ArtifactIRenderer.cpp:6417-6616`、Render Queueのvelocity経路・欠落失敗条件、Viewport producer群、Cryptomatte APIとLab指摘を照合して実装
- **未実施:** ビルド・テスト・CMake・実機EXR確認（本ラウンドはビルドなしの指示に従う。§5の受入条件はビルド許可後に確認すること）

## 9. 受入検証手順（ビルド許可後に実施）

標準ツールチェーンは改造Clang 24 SLOC（AGENTS.md）。presetは `x64-Debug-Tests`、binary directoryは `out/build/x64-Debug-Tests-Clang24SLOC`。

1. **cache確認**: `out/build/x64-Debug-Tests-Clang24SLOC/CMakeCache.txt` の source directory / generator / compiler path / configuration がpresetと一致することを確認する。不一致なら共有せず、別presetで構成し直す（理由を報告に残す）
2. **configure**: 上記presetで構成する（テストoptionは同treeのcacheへ）
3. **build**: 対象ターゲットのみ
   - `ArtifactCoreCryptomatteContractTest`（Core契約: 仕様ベクタ・manifest向き・ranked intake）
   - `ArtifactRenderQueueLayerImageIntegrationTest`（Exporter往復・validator・coverage契約）
4. **test**: `ctest` で上記と、登録済みの個別CTestsを実行する
   - `ArtifactCoreCryptomatteContractTest`
   - `ArtifactExrWriterOutputContractTest` / `ArtifactExrMultiChannelAovContractTest` / `ArtifactExrCryptomatteCoverageContractTest`
5. **失敗時の切り分け順序**: コンパイルエラー（module import/可視性）→ Core契約テスト → 統合validator（混在compのID二重表現・被覆不変条件は §7 の未解決事項を参照）→ CryptoMatteLab（下記）
6. **CryptoMatteLab**: `-DARTIFACT_BUILD_CRYPTOMATTE_LAB=ON` で別途ビルドし、プローブ（特に `spec-vectors` / `id-encoding` / `exr-required-attributes` / `exr-channel-naming`）を実行して findings の解消を確認する（Labは既定OFFの独立ターゲット）
7. **実機確認**: 3Dレイヤーを含むコンポと2Dのみのコンポで全AOV（Normal/ObjectId/MaterialId/Albedo/Emission/Position/UV/Velocity/Depth）のEXRを書き出し、外部リーダで読戻す。D3D12/Vulkan両laneとhalf精度を確認する。2DのみでNormal等を選んだ場合は明示エラーになることも確認する（§3の契約）
