# ビルド時間改善レポート（synth重複コンパイル削減と build graph縮小）

**最終更新:** 2026-12-11

## 1. 概要

ArtifactStudio のビルドが長すぎる問題について、静的調査で原因を特定し、ユーザー承認のもとで段階的に実験・検証を行った結果をまとめる。

本レポートでは、実時間を測定した並列度の改善、生成グラフ上で確認したコンパイル edge の削減、Clang の SLoc 容量対策を区別する。グラフの縮小や BMI サイズの縮小だけから、ビルド所要時間の短縮を断定しない。

主因はコンパイラ性能ではなく、次の3点であった。

1. **ビルド対象の広さ**: Agent と Tests の configure preset が同じ binary directory を共有していたが、Agent preset がテスト設定を明示せず、Tests preset の ON 設定が cache に残っていた。修正後は Agent=OFF / Tests=ON が切替時にも確定する。
2. **CMake synthターゲットによる同一モジュールの重複コンパイル**: 消費側ターゲットのコンパイルオプション集合がプロバイダと異なると、プロバイダの全モジュールがコンテキスト専用に再コンパイルされる。全消費者グループのオプションを同一集合へ統一することで、synth edges を 12,671 → 1,968（−84.5%）まで削減した。
3. **jobs設定の両極端**: buildPreset は jobs:1（直列）またはninja既定の26並列（24スレッド/32GBではスレッシング）であり、実測では同一グラフで `-j 8` = 264秒に対し `-j 1` は1,200秒超過でも未完了だった。これは今回確認できた実時間の改善である。

## 2. 結果サマリ（graph計測値）

計測方法: 生成済み `build.ninja` における `CXX_SCAN__*synth*` / `CXX_COMPILER__*synth*` ルールのedge数を数えた。ベースラインは既存 `out/build/x64-Debug-Agent-Clang24SLOC`、実験は同一preset条件のスクラッチツリーで再configureして比較した（再現性確認済み）。

| 指標 | ベースライン | Phase 1後（Coreのみ統一） | 全グループ統一後（最終） |
|---|---|---|---|
| 総edges | 29,521 | 23,469 | **18,191** |
| synth edges | 12,671（43%） | 6,940（−45%） | **1,968（−84.5%）** |
| ArtifactCore synthコンテキスト | 6個 | 3個 | **1個（synth_0）** |
| ArtifactAppRuntime synthコンテキスト | 2個 | 1個 | **0（消滅）** |
| CXX_SCAN edges | 9,816 | 6,991 | **4,556** |
| build.ninjaサイズ | 138MB | 118MB | **78MB** |

## 3. 調査で確認した事実

### 3.1 規模数値

- Artifact: `.cpp` 831本/617,594行、`.ixx` 735本
- ArtifactCore: `.cpp` 501本/182,372行、`.ixx` 856本（全モジュール約1,650本）
- テスト: `.cpp` 607本/299,064行（製品Coreと同規模）。`tests/CMakeLists.txt:8-20` の `artifact_add_test` は1テスト=1exeの定義で、graph上のexeリンク対象は406本。

### 3.2 synth（重複コンパイル）の機構【最小再現で確定】

社外の最小CMake再現実験（プロバイダ1＋コンシューマ数ターゲット、CMake 4.4.4）で以下を確認した。

- 消費側の PRIVATE コンパイルオプション**集合**がプロバイダと異なると、プロバイダの全モジュールインターフェースがその消費コンテキスト専用に再コンパイルされる（`@synth_N` ターゲット生成）。
- 次の要因では発生しないことを確認: オプションの順序、重複トークン、INTERFACE include追加、プロバイダのPUBLIC INTERFACE include、リンク可視性（PUBLIC/PRIVATE）、追加のPRIVATEコンパイル定義、`CXX_MODULE_STD`差異。
- フラグをプロバイダと一致させると synth は完全に消滅する（再現実験で @synth 参照36行→0行）。

実ツリーでの当初のコンテキスト差分は `/WX-` `/wd5050` `/permissive-` の有無の組み合わせであり、split lib群に3パターン（`ArtifactCore/CMakeLists.txt` の split ブロック参照）＋オプション設定自体が無いコンパクト記法11libが存在したことが主因だった。

### 3.3 jobs設定

- `CMakePresets.json` の buildPreset は Agent=jobs:1 / Tests=jobs:4。
- UiTest/Widgetsグラフ（1,529 edges）での実測: `-j 8` は264.2秒で完了、`-j 1` は1,200秒で打ち切っても未完了。
- 機械は i7-13700KF（24スレッド）/ RAM 32GB。無制限並列（ninja既定26）はRAMスレッシングを起こすため、8が妥当な線。

### 3.4 その他の要因（実測・静的確認）

- reconfigure（build.ninja生成）は70〜150秒（`.ninja_log` の生成edge実測）。`ArtifactCore/CMakeLists.txt` は7,393行で手書き `/reference` ブロック群を含む。
- ハブモジュールのfan-in: `Memory.SharedPtr` 423ファイル、`Utils.String.UniString` 416、`Property.Abstract` 361等。ハブ `.ixx` 編集が数百TUへ波及する。
- `ArtifactCompositionRenderController*.cpp` 31ファイル/63,507行のうち16ファイルは共通142 importsを抱え、各々144〜153モジュールをimportする（同ファミリで4 importsのファイルも存在し、最小化は不可能ではない）。
- `Artifact.exe` のリンク入力は1,645個、MSVC実測25〜45秒。clang-clレーンのリンクは既に vs_link_exe 経由で lld-link を使用しており、`ARTIFACT_USE_LLD=ON` の追加効果は `/threads` 並列化のみと推定される（未実測）。
- sccacheは標準clang-clレーンでは無効（`CMakeLists.txt:443-464`）。モジュールPCMのキャッシュは公式に部分的であり、非モジュール部分への適用が現実解。

## 4. 実施した変更

コミットはしていない。全て「トークン追加」と「オプションブロック挿入」のみで、既存トークンの削除は行っていない（VideoPreviewBenchのMSVC分岐への追加を除く）。

### Phase 1: ArtifactCore split lib群の統一（synth −45%）

- `ArtifactCore/CMakeLists.txt`: pattern A/B/C の35行を `/EHsc` 込み同一形へ統一。オプション欠落のコンパクト記法11lib（Sound/Sequence/Material/Environment/Light/Crowd/Domain/FileSystem/Icon/Network/Collaborate）へ同形式ブロックを追加。

### Phase 2（差し戻し）: 部分統一の逆効果

テストhelperとWidgetsのみを先行統一したところ、synth edges が 6,940→9,060 へ**増加**した。コンテキストは「グループをまたいだ同一集合」でなければ減らず、部分適用は新コンテキストを生む。この実験分は即時差し戻し、後述の全グループ一括統一に組み込んだ。

### Phase 3: 全消費者グループの一括統一（最終形）

- `Artifact/CMakeLists.txt`: 43lib（無設定約30件へブロック追加、既存13件の両ブランチへトークン追加）、AppRuntime/UiTest/ArtifactTextGlyphSmoke、INTERFACE lib 3件のINTERFACEオプション。
- `Artifact/DockFoundation/CMakeLists.txt`: clang系分岐の追加＋MSVC分岐へのトークン追加。
- `ArtifactWidgets/CMakeLists.txt`: `/wd5050 /EHsc` 追加。
- `tests/CMakeLists.txt`（2箇所）、`tests/Artifact/CMakeLists.txt`（直ターゲット5箇所。ユーザー自身の未コミット変更2行とは無干渉を確認）、`tests/ArtifactCore/CMakeLists.txt`（Transition系3箇所）、`tests/ArtifactCore/StandaloneTestHelpers.cmake`（4箇所）。
- ルート `CMakeLists.txt`: viewer/test exe 13件＋プラグイン2件。
- `tools/{Particle2D,Particle3D,ParticleMir,Light3D,TimelineClipBar}Playground/CMakeLists.txt`、`tools/VideoPreviewBench/CMakeLists.txt`。
- `CMakePresets.json`: Agent buildPreset の jobs 1→8（MSVC/Clang両方、Testsの4は維持）。

`/openmp` は標準clangレーンでは元々無効であり（実使用はArtifact内2ファイルのみ、Core内0件）、統一対象のトークンからは除外した。

## 5. 検証結果

スクラッチツリー（preset `x64-Debug` 相当を新規作成）で configure → graph計数 → 実ビルドまで実施した。

- configure: 約45〜74秒＋生成約16〜20秒で成功（下記 §6.1 の回避策を使用）。
- ビルド成功（exit=0）: `ArtifactCore`、`ArtifactWidgets`、`ArtifactColorGrading`（挿入ブロックの検証）、`ArtifactCoreFrameTimeTest`。
- テスト実行: `ArtifactCoreFrameTimeTest` は54件中52件通過。失敗2件（`TimeCodeTest.DropFrameRoundTripsAroundEveryMinuteAndTenMinuteBoundary`、`RationalTimeTest.RescaledToAvoidsIntermediateOverflowNearSignedLimits`）は変更対象外モジュールの既存問題と判断した。
- `ArtifactUiTest` ビルド: 6,710秒で39 TUが失敗した。失敗TUを `/permissive-` 無しで直接再コンパイルしても同一エラー（例: `ArtifactPropertyEditorString.cpp` の `QAbstractButton` 未宣言）であり、**追加フラグは原因ではない**ことを確認した。Agent-ClangツリーにはUiTest exe自体が存在せず、clangレーンのAppRuntimeビルドは従来から未完成だったとみられる（Artifact子リポジトリに52ファイルの作業中変更あり）。

## 6. 発見した既存の問題（今回の変更とは無関係）

### 6.1 vcpkg onnxruntime の欠落（configure不能の環境問題）

`C:/vcpkg/installed/x64-windows/lib/onnxruntime.lib` が存在せず、`ArtifactCore/CMakeLists.txt:4903` の `find_package(onnxruntime CONFIG QUIET)` が壊れたconfigを読んで失敗する。新規configureは現在不可能であり、CMakeListsを変更した以上、既存ツリーでも次回build時のreconfigureで同じエラーが出る。根本対応は `vcpkg install onnxruntime:x64-windows` 等の修復（Cドライブ空き約30GBに注意）。実験ではconfigディレクトリの一時退避で回避し、終了時に復旧済み。

### 6.2 MeshRendererのPCM依存race

`ArtifactCore/src/Graphics/MeshRenderer.cpp` は split lib側の `Asset.Database.pcm` を必要とするが、対応するOBJECT_DEPENDSがninja edgeに出ず、クリーンツリーではPCM未生成で失敗する。既存ツリーでは残存PCMで偶然成立しており、フルビルド時の順序依存（race）になっている。実験時は該当PCMを先行ビルドして回避した。

### 6.3 UiTest 39失敗（§5）

clangレーンでのAppRuntime TUの直接include/import不足が主因。AGENTS.mdの「使うファイル側で直接include」ルールに沿ったソース側修正が必要で、作業中ファイルが多いため今回の範囲外とした。

## 7. 残存課題と次のステップ

1. **synth_0（Core 1,104 edges）**: 消費者はArtifact側35ターゲット。captured変数（flags/defines/includes）は本体と同一になっても残存し、最小再現でも発生条件を特定できなかった。差分はCMakeのINTERFACE伝播同一性と推定される。候補策はプロバイダ（ArtifactCore本体）への該当Diligent include 2件の **PUBLIC** 追加（PRIVATE追加では効果なしを確認済み・差戻し済み）で、実施時はgraph再計数と検証ビルドが必須。
2. **テストexeの統合**: 406本のexeリンク対象は、EXCLUDE_FROM_ALL化またはfeature単位exeへの統合（AGENTS.mdの既存方針）で大幅削減可能。日常ビルドは `--target Artifact` 等の絞り込みが即効策。
3. **RenderController系のimports最小化**（16ファイル×約150）、**ハブ `.ixx` の実装逃がし**（`Memory.SharedPtr` 等423ファイルfan-in）。
4. **MSVCレーン**: synthコンテキスト数は未計測（機構はMSVC再現実験で確認）。`/Zf`・`/MP`・`/experimental:module`・`/FI` の扱いが別途必要。
5. **LLD `/threads`**: clangレーンは既にlld-link使用中のため、追加効果は並列化のみ。Artifact.exeリンク時にA/B計測する価値がある。
6. **sccache**: 非モジュール部分（Diligent/OpenUSD/SPIRV-Tools）のツリー横断再利用に適用するのが現実解。モジュール自体のキャッシュhit率は要実測。
7. **RAM計測**: -j8時のコンパイルフェーズ中のピークRAMは未計測。

## 8. 計測方法に関する注意

- `.ninja_log` は複数回ビルドの累積ファイルのため、合計時間の算出には使わず、edge単体の持続時間サンプルとしてのみ使用した。
- graph比較はビルドなし（configure＋build.ninja静的解析）で行い、効果量は「再コンパイルされるedge数」の削減として評価した。実時間への換算は jobs と TU 構成に依存する。
- スクラッチツリーは実験後に削除済み。本レポートの数値はすべて上記方法で得た実測値であり、推定値には「推定」と明記した。

## 9. ローカル main 統合後の再検証

- 対象は親リポジトリの `4fd00bb1` と、未コミットの ArtifactCore 修正。既存の `x64-Debug-Agent-Clang24SLOC` ツリーを使用した。このツリーには `CMAKE_DISABLE_FIND_PACKAGE_onnxruntime=TRUE` が設定済みで、ONNX DirectML はスタブ構成。
- 同じツリーの再生成前後で、Ninja の synth scan/compiler edge は 12,418 → 1,910（84.6%減）。PCM 依存の修正前後では再生成したグラフの 1,910 は同数で、edge 削減は既存のフラグ統一による。ビルド全体の実時間はこの数値からは算出していない。
- 手動で `OBJECT_DEPENDS` を残す試行では、Asset 側の dyndep が Core 側の `CXXModules.json` を待ち、Core 側の `MeshRenderer.cpp.obj.ddi` が Asset 側の object を待つ循環が発生した。そこで `Asset.Database` と `AssetType` を `ArtifactCore` に所属させ、手動 PCM 指定を廃止した。
- CMake の再生成後、Ninja の dyndep が `MeshRenderer.cpp` に両 PCM の依存を登録した。対象 object のビルドでは両 PCM が同じ実行内で生成され、その後に `MeshRenderer.cpp.obj` のコンパイルが成功した。

- `ArtifactCoreFrameTimeTest` はビルド後に再実行し、前回と同じ2件が失敗（52/54件通過）。`ArtifactCoreRotoMaskContractTest` は `QRectF` の直接 include を追加してビルド成功。実行結果は13/15件通過で、Step 補間の境界値と反転マスクの不透明度の2件が失敗した。
- 残る1,910 edge のうち、`ArtifactCore@synth_0` は1,108。生成グラフの `NamedVector.ixx` では、本体と synth のフラグ・定義は同じで、synth に Diligent の `GraphicsEngine/interface` と `GraphicsEngineVulkan/interface` が追加されていた。モジュール依存情報では、Core 本体と synth が異なる `ArtifactCoreEnvironment` の synth コンテキストを参照している。原因を切り分けるには各差を個別に変えた再生成比較が必要。
- `-j8` での AppRuntime コンパイル途中に、物理メモリ総量32,616 MiB、空き487 MiBを観測した。これは単一時点のサンプルで、ピークや `-j4` との比較ではない。
- `ArtifactCompositionPhysics2DContractTest` は、依存する `ArtifactAppRuntime` の `ArtifactContentsViewer.cpp` で `ArtifactCore::MediaType` が見えずコンパイル失敗。現行ソースは `MediaPlaybackController` を import するが、列挙型を公開する `Media.MetaData` を直接 import していない。失敗確認後にビルドを停止し、テスト実行は未実施。
- `ArtifactCore` に `Diligent-GraphicsEngineVkInterface` を PUBLIC で追加した比較では、`NamedVector.ixx` の Diligent include 差は解消したが、synth edge 数は全体1,910、Core 1,108のまま。試行は差し戻した。Core 本体と synth が参照する `ArtifactCoreEnvironment` のコンテキストは引き続き異なる。
- Composition テストの object 単独ビルドでは、補間型の直接 import、`QJsonArray::at()`、`FrameRange` の整数アクセサを使うよう修正後、コンパイル成功。実行には引き続き AppRuntime のビルドとリンクが必要。
- Environment の実体と Core が使う Environment の synth を比較すると、差の一部は Core 経由の Jolt の x86 命令セットオプションと Taskflow の `/wd4324`。ただし Environment の synth 0 と 1 は展開後のフラグ集合が同じで、この差だけでは Core の synth が残る理由を説明できない。Environment 単体に同じ命令セット制約を追加する案は採用していない。
- Artifact 側では `ArtifactContentsViewer.cpp` に `Media.MetaData` を直接 import し、先行実験でエラーになった `ArtifactPropertyEditorString.cpp` の未使用宣言を除去した。AppRuntime の再ビルドで `ArtifactContentsViewer.cpp.obj` のコンパイルを確認した。`-j6` 実行中に空き836 MiBと毎秒76,852ページ入力を観測したため、残りを `-j3` で再開した。
- ビルド中に共有ツリーの Media Foundation 関連ファイルが更新されたため、いったん停止して現行ツリーで CMake を再生成した。再開後の AppRuntime では `ArtifactAbstractComposition.cpp` と `ArtifactRenderQueueService.cpp` で Clang 24 SLoc fork の ASTReader が `Run out source location space` で停止した。前者と同種の制限は 3D Physics 採用ゲートにも記録済み。Composition テストは作成・実行できていない。
- 既存 MSVC Agent ツリー（MSVC 14.52、Debug、Ninja、テスト有効）でも現行ソースから configure と generate に成功。生成グラフには synth scan/compiler edge が8,260あり、Core は4コンテキストで計4,424、AppRuntime は1コンテキストで1,234。Core の `NamedVector.ixx` では、複製先によって `/FI` のパス表記、`/experimental:module`、`/std:c++latest` などが異なる。これは MSVC の現状値で、MSVC 内での最適化前後の比較ではない。
- MSVC の初回ビルドで見つかったポリゴン頂点数の型不一致と、Impulse キーフレームを復元する非 const 参照への渡し方を修正し、AppRuntime と Composition テストのリンクに成功。負フレームでの Dynamic handoff テストは、公開 API で Components のプロパティを初期化してから Body Type を取得するよう fixture を修正した。再実行でヘッドレス `ArtifactCompositionPhysics2DContractTest` は6/6件通過。Clang の AppRuntime 全体は未検証。
- 現行の Media Foundation 共有実装を改造 Clang 24 で再検証し、`MFSupport.hpp` の `IMFSample**` 受け渡し、存在しない `IMFMemoryBuffer` 型、および `MFFrameExtractor.cpp` の余分な式を修正した。`MFFrameExtractor.cpp.obj` の単独ビルドは成功。
- `ArtifactAbstractComposition.cpp` の保存処理を `ArtifactCompositionEffectPersistence.cpp` へ分割し、両翻訳単位の明示 import を補った。両 object の単独ビルドは成功し、Composition 本体では SLoc 上限に到達しなかった。残った `getenv` の deprecation warning は今回のビルド停止原因ではない。
- Property Editor の4翻訳単位で `QComboBox` / `QLineEdit` の直接 include と `Color.Float` import を補い、`ArtifactPropertyEditorEnum.cpp.obj`、`DashPattern.cpp.obj`、`Color.cpp.obj`、`Path.cpp.obj` はすべて単独ビルドに成功。
- AppRuntime 全体の再ビルドでは `ArtifactRenderQueueService.cpp` が Clang 24 SLoc fork の ASTReader で `Run out source location space` により停止した。別の再開では `ArtifactCompositionRenderControllerLayerDrawing.cpp` でも同じ上限を確認した。CMake 再生成後の全ターゲットは 1,253 edge、AppRuntime の再構築対象は最大273 object、最終再開では未生成のモジュール object が236件あった。全体再構築は未完了で、SLoc 上限に当たる2翻訳単位も未解消のため、Clang AppRuntime 全体の成功とは判定しない。
- CMake 再生成後に ArtifactCore の静的ライブラリと `ArtifactAsset` / `ArtifactWidgets` の共有ライブラリはリンクされた。全体再構築では前記2件以外にも直接 include/import 不足が出たため、確認できた4 Property Editor は修正・単独検証した。残りの Clang TU は網羅確認していない。
- SLoc 制限への追加調査では `ArtifactCompositionViewDrawing` を公開 interface と実装に分け、新 BMI は 85,358,564 bytes（81.40 MiB）で旧 BMI の 121.88 MiB から約33%減り、interface / 実装および関連2 object の単独ビルドに成功した。Pointwise Preview Cache も別 interface / 実装へ分け、両 object は成功したが、`ArtifactCompositionRenderControllerLayerDrawing.cpp.obj` は引き続き改造 Clang 24 `b4e6c400` の ASTReader で SLoc 上限に達した。
- コントローラ interface の不要な import を整理した後、同 PCM は 117,166,896 → 107,579,452 bytes（約9.1 MiB減）。LayerDrawing の失敗位置は import 群からファイル本体の開始直後へ移ったが、object は未コンパイル。これは SLoc 容量に対する改善であり、ビルド所要時間の短縮を測定・実証した結果ではない。

### 9.2 Agent / Tests preset の再比較

- `x64-Debug-Agent` と `x64-Debug-Tests` は同じ `out/build/x64-Debug-Agent-Clang24SLOC` を使う。Agent preset が `ARTIFACT_BUILD_TESTS` を指定していなかったため、先に Tests preset を使った後も ON が cache に残る状態だった。Agent preset（MSVC / 改造 Clang 24 の両方）に `ARTIFACT_BUILD_TESTS=OFF` と `ARTIFACT_ENABLE_RAY_TRACING_TEST=OFF` を明示し、Tests preset は ON を維持した。
- 同一 Clang 24 / Ninja binary directory で Tests preset を configure して graph を数え、続けて Agent preset に戻して再計数した。configure はそれぞれ 63.2 秒と 53.8 秒。これは CMake 再生成時間であり、C++ のビルド時間比較ではない。

| 生成グラフ指標 | Agent（テストOFF） | Tests（テストON） | ON→OFFの差 |
|---|---:|---:|---:|
| build edges | 15,146 | 18,241 | −3,095（−17.0%） |
| `CXX_SCAN` edges | 4,024 | 4,566 | −542（−11.9%） |
| synth scan / compiler edges（各） | 953 / 953 | 956 / 956 | 各−3 |
| executable link edges | 16 | 406 | −390（−96.1%） |
| test / fuzz / benchmark executable link edges | 1 | 391 | −390（−99.7%） |

- これはテストを既定の Agent build graph から外す改善であり、ビルド対象量の削減を edge 数で確認したもの。ON/OFF 間の synth scan/compiler 差は各3 edgeだけで、synth コンパイル削減の根拠にはならない。この比較では `cmake --build` を実行しておらず、上表からビルド所要時間の短縮率は主張しない。
- この節の初回 Agent OFF snapshot では `ArtifactCore@synth_0` が554 module interfaces（scan 554＋compiler 554）を占めていた。Core 本体と synth の include / option 表記も比較したが、フラグ順序の統一や Diligent include の追加では graph は減らず、試行は差し戻した。実際の互換性原因は §9.3 で特定した。
- テストOFFでも `ArtifactUiTest` の link edge が1件残る。ターゲットは `Artifact/CMakeLists.txt` で無条件に定義され、UI capture 用の明示ターゲットとして維持する。この時点では Agent の既定 build から除外していなかったが、後続対応を §9.5 に記録した。
- したがって実時間で確認できているのは §3.3 の同一グラフ上の並列度比較（`-j8`: 264.2秒、`-j1`: 1,200秒超で未完了）。テストOFFは build graph の縮小、synth 統一は再コンパイル edge の縮小、SLoc 分割・import 整理はコンパイラ容量の改善として別々に評価する。

### 9.3 Clang-cl module extension mode の整合

- CMake 4.4.4 の `cmCxxModuleUsageEffects` は usage hash に非 warning compile options と `CXX_STANDARD` / `CXX_EXTENSIONS` / `CXX_STANDARD_REQUIRED` を含める。warning option と preprocessor option は hash 対象から分離されるため、フラグ順序や include path の見かけを合わせても synth は消えなかった（[CMake 4.4.4 の実装](https://github.com/Kitware/CMake/blob/v4.4.4/Source/cmCxxModuleUsageEffects.cxx#L238-L306)、[`CXX_EXTENSIONS` の仕様](https://cmake.org/cmake/help/v4.4/prop_tgt/CXX_EXTENSIONS.html)）。
- `ArtifactCore` の module targets は `CXX_EXTENSIONS OFF`。親 `CMakeLists.txt` は Core の後に `CMAKE_CXX_EXTENSIONS OFF` を設定していたが、条件が `ARTIFACT_COMPILER_CLANG_GNU` のみで、今回の Clang 24 clang-cl（`ARTIFACT_COMPILER_CLANG_CL=ON`）には適用されず、後続 consumer と usage hash が一致していなかった。
- 親 `CMakeLists.txt` の条件に `ARTIFACT_COMPILER_CLANG_CL` を追加し、Clang-cl の後続 local targets にも `CXX_EXTENSIONS OFF` を継承するよう変更した。Artifact / ArtifactCore サブモジュールは変更していない。
- 同じ `x64-Debug-Agent-Clang24SLOC` graph で一時 cache override を使った比較では synth scan/compiler edge が各952から各6へ減少。override を削除し、source 側の条件だけで再生成した後も各6で再現した。`ArtifactCore@synth_0` の554 scan＋554 BMI compiler edge は消え、残る6 edge/phase は `ArtifactCoreEnvironment` 2件と `ArtifactDockFoundation` 4件。`CXXDependInfo.json` で AppRuntime の参照先は Core の実 target directory に戻った。
- Agent の総 `CXX_SCAN` edge は4,024から3,078へ減少した。代表的な Core と AppRuntime の module compile rule はどちらも `-clang:-std=c++23` と同じ残りの compile flags を維持している。CMake configure / graph 比較のみで、ビルド、テスト、実ビルド時間の測定は行っていない。これは重複 BMI compile task の削減を示すが、wall-clock の短縮率は示さない。

### 9.4 残存する ISA 別 synth context

- Agent の再生成グラフには `ArtifactCoreEnvironment` の scan/BMI compiler が各2 edge、`ArtifactDockFoundation` が各4 edge、合計6 edge/phase残る。
- 両プロバイダの通常 `CXXDependInfo.json` には `-mavx2 -mbmi -mpopcnt -mlzcnt -mf16c` がなく、synth側と `ArtifactCore` / `ArtifactAppRuntime` の consumer側には同オプションがある。CMake 4.4.4 の module usage hash が非 warning compile option を含めるため、残りは ISA コンパイル条件の異なるBMIコンテキストである。
- これらのオプションはコード生成と対象CPU条件に関わる。どの target に適用するかを動かす変更はCPU互換性への影響を確認する必要があるため、今回の続行では残る6件を統合していない。build / test / wall-clock計測も未実施。

### 9.5 Agent の既定ビルドから UI capture exe を分離

- `ArtifactUiTest` は `ARTIFACT_BUILD_TESTS=OFF` でも定義され、従来の `Artifact/all` にリンク対象が含まれていた。明示的な Ninja target `ArtifactUiTest` / `ArtifactUiTest.exe` は必要な場合に残す。
- 親 `CMakeLists.txt` で、テスト無効時だけ `ArtifactUiTest` の `EXCLUDE_FROM_ALL` を設定した。CMake の target property は ancestor の `all` から対象を外し、名前を指定した target build は引き続き可能である（[CMake `EXCLUDE_FROM_ALL`](https://cmake.org/cmake/help/latest/prop_tgt/EXCLUDE_FROM_ALL.html)）。
- `x64-Debug-Agent` の configure後、`Artifact/all` は `ArtifactUiTest.exe` を含まず、明示 target と linker rule は生成されたまま。総 `CXX_SCAN` は3,078、synth scan/BMI compiler edge は各6で変化しない。生成 graph全体の executable linker rule数は16のままであり、既定 `all` から到達しない UI capture linker ruleを1件分除いた。build / test / 実時間比較は行っていない。
