# ビルド時間改善レポート（synth重複コンパイル削減と build graph縮小）

**最終更新:** 2026-12-15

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

## 9. 追補（2026-12-14）: synthゼロ到達・configure高速化・LLDバグ修正

### 9.1 現状（両ツリーで synth edges = 0）

- 既存Agentツリー: 16,003 edges / synth 0 / exe 409。
- スクラッチツリー（同一preset条件で再configure）: 15,956 edges / synth 0 / exe 404。
- Dec 11 時点で残存していた ArtifactCore synth_0（1,104 edges）も解消済みで、graph上のsynth重複コンパイルはゼロになった。

### 9.2 configure時間の内訳と最適化

Google Trace形式のプロファイリング（`--profiling-format=google-trace`）で計測した内訳の要点:

- FetchContent populate 約32秒（新規ツリー時のみ。既存ツリーではキャッシュ済みで発生しない）
- generate（graph生成）約30秒、find_package系 約42秒、execute_process 約42秒、file() 約17秒
- `if` 評価 約15秒のうち、ArtifactCore の実装ファイル解決ループ2箇所が120万回（各604k回）で約12秒を占めた。いずれも「ファイル毎に `get_cmake_property(VARIABLES)` で全変数を列挙し、regex照合する」実装だった。

対策として、ドメイン/所有ターゲットの解決をループ前段の事前計算マップ（list(FIND)検索）へ置換した（`ArtifactCore/CMakeLists.txt`、first-match順序の意味論を保持）。効果:

- Configuring 27.0秒（従来の暖キャッシュ時44〜49秒から短縮）
- 置換前後の `build.ninja` 全15,952 edges について FLAGS/DEFINES/INCLUDES/rule が完全一致（振る舞い同一を実証）
- ArtifactWidgets のビルド成功で検証

なお REAL_PATH 系は字句正規化（`cmake_path(NORMALIZE)`）への置換が既に入っており、残りの file() コストは主に Artifact 側の partition 検出スキャン（約6秒）だった。partition検出はマニフェスト生成時に移すのが本筋だが、生成スクリプトが存在せず手動リスト保守になるため今回は見送った。

### 9.3 LLDブロッカーの修正

ルート `CMakeLists.txt` の LLD分岐にある `$ENV{ProgramFiles(x86)}` は、括弧を含む環境変数名としてCMake構文エラーになるため、`ARTIFACT_USE_LLD=ON` は常時失敗していた（ユーザーのLLD試行で発覚）。リテラルパス `C:/Program Files (x86)/...` へ修正した。preset `x64-Debug-ClangCL` には既に `ARTIFACT_USE_LLD=ON` / `ARTIFACT_LLD_THREADS=8` / `ARTIFACT_USE_SCCACHE_DILIGENT_WITH_CLANG_CL=ON` が入っており、修正後にconfigureが成功することを確認。Widgets DLLの再リンク計測では、小規模DLLのため差は数秒オーダー（5.5秒 vs 9秒の単発比較でノイズ注意）だった。

### 9.4 `all` クロージャとテスト除外の判断

- `all` の到達edgesは14,718（graph全体の約92%）、`Artifact.exe` 単体は11,862edges。テスト群＋toolsは約19%を占める。
- テストexeへの `EXCLUDE_FROM_ALL` は Tests preset（allビルド→ctest）のワークフローを壊すため実施しなかった。日常ビルドは `--target Artifact`（約−19%）を推奨する。406本のテストexe統合（feature単位）は次の大きな削減余地として残る。

### 9.5 見送った項目と理由

- **PCH**: モジュール実装ユニット中心の構成ではGMF（global module fragment）の再パースが主コストであり、PCHの適用範囲が限られる。効果が見込める対象が小さく、見送った。
- **sccacheのOpenUSD/SPIRV拡張**: Diligent分はpresetで有効化済み。OpenUSDへの拡張は既存ツリーでの初回再ビルド（約1,155 TU）を強いる割に、継続ツリーでは効果がないため見送った。
- **RenderController系imports最小化**: 対象の `ArtifactCompositionRenderControllerImpl.cpp` とインターフェース `.ixx` が現在作業中（未コミット変更あり）のため、競合回避として未実施。作業が落ち着いてから着手すべき。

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

## 10. MSVC synth解消・job pool・LLD/sccache有効化（2026-12-12）

§7 の残件のうち、MSVCレーンの synth 統一、RAMスレッシング対策、LLD `/threads`、Diligent向け sccache を実施した。変更は作業ツリーのみで、コミット・pushはしていない。

### 10.1 MSVC synth 8,260 → 0

- 既存MSVCツリー（`x64-Debug-Agent`）の生成グラフで、real と synth の FLAGS 集合を比較して消費側グループを特定した。原因は次の4系統だった。
  1. `/FI` 強制includeのパス綴り差（`ArtifactWidgets/../ArtifactCore/...`、`Artifact/../ArtifactCore/...` 対 `ArtifactCore/...`）がusage hashを分けた。
  2. Artifact側ターゲット群（効果系・Render系・AppRuntime等）が `/std:c++latest`・`/experimental:module`・`/FI` を持たず、プロバイダ（Core本体・split群・Widgets）と集合が一致しなかった（§9.3のClang側 `CXX_EXTENSIONS` と同型）。
  3. `ArtifactWidgets` のターゲット単位 `/reference;std=<絶対パス>` が他ターゲットに無く、Widgets消費時のsynth_1を生成した。
  4. root直下・tools製exe群（`ArtifactAudioBusViewer`、playground群、`ArtifactFogHdrLab`等）が統一パターンを持たなかった。
- 対応: `/FI` を `${CMAKE_SOURCE_DIR}/ArtifactCore/include/Compat/QtListForward.h` へ全箇所正規化（`ArtifactWidgets/CMakeLists.txt`、`Artifact/CMakeLists.txt` の2箇所）。不足トークン3点（`/std:c++latest`・`/experimental:module`・`/FI正規パス`、いずれも `$<$<BOOL:${ARTIFACT_COMPILER_MSVC_CL}>:...>` 形式でClangレーンには影響なし）をArtifact側53箇所・root3箇所・VideoPreviewBench2箇所・DockFoundation・playground群・FogHdrLabへ追加。`/reference;std=` はCoreの既存ループ（全`ArtifactCore*`ターゲットへ`/FI`を付ける箇所）を拡張し、Artifact・root・DockFoundation・tools・FogHdrLabにも同形式で追加して全ターゲット統一。rootで `CMAKE_CXX_EXTENSIONS OFF` の伝播条件に `ARTIFACT_COMPILER_MSVC_CL` を追加（§9.3のClang条件と同箇所）。
- 結果: MSVC Agentツリーで synth scan/compiler edge は **8,260 → 0**。FLAGS付きcompiler/scan edge総数は16,720→8,834（テストOFF化の効果を含む）。総edgesは24,692→12,224。
- 途中で発生した `error C7684`（モジュール名 `std` のIFCあいまい解決）は、Core側7 TUにだけ残っていたソース単位 `/reference;std=CMakeFiles\__cmake_cxx23.dir\artifact_std.ifc`（相対パス）と、新しいターゲット単位の絶対パス指定の二重指定が原因だった。ソース単位の7件を削除してターゲット単位へ一本化した。
- 検証: MSVCツリーで `ArtifactWidgets` をビルドし、Coreモジュールの再コンパイルと `lld-link` での `ArtifactWidgets.dll` リンクまで成功（exit 0）。初回は上記C7684と、lld-linkのPATH問題（§10.3）で停止したが、修正後に完了した。

### 10.2 Ninja job poolによる同時コンパイル数制限

- ルートに `ARTIFACT_COMPILE_POOL_DEPTH`（既定6）を追加し、Ninja生成時に `JOB_POOLS` グローバルプロパティと `CMAKE_JOB_POOL_COMPILE` 変数を設定する。なお `JOB_POOL_COMPILE` はグローバルプロパティではなくターゲットプロパティであり、変数経由で初期化する必要がある（グローバルプロパティに設定しても無効だったため変数方式へ修正）。
- 生成グラフで確認したところ、CXX_SCAN・CXX_COMPILER・Cコンパイルの全edgeにpoolが付与される（Clangツリーで3,078+4,777+123件）。 `-j8` のまま同時コンパイルが最大6件に制限され、巨大TU同士の衝突時のRAMピークを抑える狙い。実時間への換算は未計測（§9の `-j8` スレッシング観測に対する対策としての導入）。

### 10.3 LLD `/threads` とMSVCレーンのlld-link化

- presetの `x64-Debug-ClangCL`（Clang24SLOCが継承）と `x64-Debug-MSVC` に `ARTIFACT_USE_LLD=ON`、`ARTIFACT_LLD_THREADS=8` を追加。Clangレーンは従来から `lld-link` を使用しており、追加効果は `/threads:8` の並列化のみ。MSVCレーンは `link.exe` → `lld-link` へ切り替わる。
- CMakeのVSリンクwrapperはLLD時に `lld-link` を裸名で呼ぶため、MSVC preset（configure・Agent/Tests build preset）の `PATH` 先頭にVS付属Llvm binを追加した。これを欠くと `LINK: no such file or directory` でリンクが失敗する（実測）。tree内で直接ninjaを叩く場合はこのPATHが前提になる。

### 10.4 Diligent向けsccache有効化（Clangレーン）

- sccache探索hintにWinGet配置を追加した。hintはディレクトリ指定のため、globした `sccache.exe` の格納ディレクトリをhintへ渡す（フルパス直接指定では検出できないことをisolated scriptで確認）。
- `x64-Debug-ClangCL` presetに `ARTIFACT_USE_SCCACHE_DILIGENT_WITH_CLANG_CL=ON` を追加（Clang24SLOCが継承）。Agent/Tests build presetのenvironmentに `SCCACHE_DIR=${sourceDir}/out/sccache-cache` と `SCCACHE_CACHE_SIZE=24G` を設定し、キャッシュをCドライブ既定位置から分離した。
- 検証: Clangツリーで `ArtifactCore` + `ArtifactWidgets` をビルド成功（420 action、うちDiligent再コンパイル）。その後 `BasicFileSystem.cpp` のmtimeだけを進めて同一 TU を再コンパイルした結果、sccache統計は1 request / 1 hit / 100% だった。キャッシュ実体は `out/sccache-cache` に生成された（約0.1 GB、初回は全てmiss）。
- 注意: sccacheの統計はサーバー稼働中のみ保持され、サーバー停止でリセットされる。キャッシュ実体はディスクに残る。

### 10.5 残件

1. Tests preset（MSVC/Clang）のテストターゲット群は今回の統一対象外（`tests/` 配下のパターンは単行形でなく、今回の機械変換では0件だった）。Testsグラフのsynth残存は未計測。Agentグラフは0（MSVC）/ 6（Clang、§9.4のISA分のみ）。→ §11で解消。
2. ClangレーンのAppRuntimeフルビルド成功は引き続き未確認（§9のSLoc上限・TU不足の問題は本節の対象外）。→ §11で現状確認と分割計画を記録。
3. MSVCレーンで `/showIncludes` の日本語「メモ: インクルード ファイル:」がビルド出力へ漏れる既存問題（§9.1末尾）も未解消。`VSLANG=1033` はpresetにあるが、scan系edgeでは効いていない。→ §11で原因確定（英語UIパック未インストール）。
4. reconfigure時間は両ツリーとも約44〜48秒で不変（MSVCはvcpkg manifest installを含む）。configure高速化は別調査。→ §11で内訳を計測。
5. 直接ninjaでMSVCツリーをビルドする場合、§10.3のPATHが無いとlld-linkを検出できない。preset経由のビルドが前提。（→ §12でMSVCレーンのLLDは無効化に変更）

## 11. Tests/ISA synth解消と残件の確定（2026-12-12 続き）

### 11.1 Tests presetのsynth統一（MSVC・Clang両方0）

- `tests/CMakeLists.txt` の `artifact_add_test` と `ArtifactMaskVisualTest` に§10.1と同じ統一トークン（`/std:c++latest`・`/experimental:module`・正規化`/FI`・`/reference;std`）を追加。直接定義ターゲット群（`tests/Artifact/CMakeLists.txt`、`tests/ArtifactCore/CMakeLists.txt`）にはファイル末尾のループで全ターゲットへ同一集合を適用した。
- MSVCツリーを `x64-Debug-Tests-MSVC` で再構成し、synth scan/compiler edge **0** を確認。`ArtifactCoreFrameTimeTest` のビルド+リンクも成功。実行はctest preset経由ではタイムアウト（300秒）したが、切り分けによりctest環境で実行ディレクトリしかPATHに無く推移的DLLの不整合解決で静的初期化中にハングすることが判明した。`artifact_add_test` のPATH修飾へビルド出力ディレクトリとvcpkg実行時binを追加した結果、ctestは0.86秒で完了し、失敗2件は§5で記録された既知の無関係問題（`TimeCodeTest.DropFrameRoundTrips...`、`RationalTimeTest.RescaledToAvoids...`）のみだった（同一exeの直接実行でも480msで52/54件）。
- Clangツリーを `x64-Debug-Tests` で再構成し、synthはISA分のみ7件/phaseだった（§11.2で解消）。検証ビルドとして `ArtifactCoreEnvironment`・`ArtifactDockFoundation`・`ArtifactTextRenderTargetRuntime`・`ArtifactCoreFrameTimeTest` が成功（synth解消に伴う一度きりの再スキャンが広がり、30分超を要した）。

### 11.2 Clang ISA synthの解消（残り6→0）

- 原因は、JoltのPUBLIC INTERFACEオプション（`-mavx2 -mbmi -mpopcnt -mlzcnt -mf16c`、Taskflowの`/wd4324`）を継承する消費側と、継承しないプロバイダ（`ArtifactCoreEnvironment`、`ArtifactDockFoundation`、`ArtifactTextRenderTargetRuntime`）のusage hash差分だった（§9.4の未統合分）。
- プロバイダ3件へClang frontend限定で同ISA集合を追加し、残った非ISAコンシューマ6件（`ArtifactClapHostTestPlugin`、`ArtifactRenderTextSmoke`、`ArtifactProxyWorker`、テスト3件）へもroot/Artifact/tests各所のループと `artifact_add_test` 内で同集合を追加した。MSVCレーンには影響しない（ガード付き）。
- 結果: Clang Agent/Tests両グラフでsynth **0**。注意: プロバイダ3件のTUはAVX2前提コード生成になる。本体アプリは従来から大半のTUが同フラグでコンパイルされており、ベースラインCPU要件は実質不変と判断したが、ISAを持たないCPU向け互換性が要る場合はこの3件の追加が影響する。

### 11.3 `/showIncludes`日本語漏れの原因確定

- 生成済み `rules.ninja` の `msvc_deps_prefix` は英語（`Note: including file:`）だが、ビルド時のcl.exeは日本語を出力するため一致せず、Ninjaのdeps記録は0件だった（`ninja -t deps` で両TUとも `#deps 0` を確認。Clangツリーはdepfile経路で正常）。
- 単体実験で `VSLANG=1033` を付けてもcl.exeは日本語のまま出力されることを確認した。原因は対象toolset（MSVC 14.52）に英語UIパック（1033の `clui.dll`）が未インストールで1041（日本語）のみ存在すること。モジュールTUは `.ddi` dyndep 経路で依存が保たれるため影響は非モジュールedge（Diligent/OpenUSD等）のヘッダ依存記録とログ出力に限られる。恒久対策はVS Installerで英語言語パックを追加すること（マシン設定変更のため本作業では実施せず）。presetの `VSLANG=1033` はパック追加後に効くよう維持する。

### 11.4 configure時間の内訳（約45秒）

- タイムスタンプ付きでMSVC Agentツリーのconfigureを計測した結果、最大の無音区間は33.2秒で、OpenUSDの最後のメッセージ直後からArtifactCore内のOpenCV `find_package`（FFmpegラッパー警告）までだった。vcpkg installのメッセージは今回0回（manifest再チェックは無言で完了する範囲）だった。
- マーカー挿入による二分で内訳を確定した（各マーカーは計測後に除去済み）。OpenUSD終盤は約0秒、`ArtifactCore`評価全体で約35秒、その内訳は「冒頭のソース単位`/reference`テーブル評価（`foreach`＋巨大`elseif`連鎖、約17.7秒）」と「モジュール/実装リスト定義＋ソース単位オプション正規化ループ（約13.1秒）」が大半で、split lib群のターゲット定義は約0.01秒だった。つまり費用は860本前後のソースに対する `set_property`/`get_source_file_property` の反復実行であり、安易な短縮策は無い（テーブル評価のキャッシュ化や遅延化は別設計で切り分ける）。`--profiling-format=google-trace` は対象ファイルで絞れないため全量で2.9GBの出力を生成し、実用に耐えなかった。
- なおClang側のscan edge平均は約0.28秒（`.ninja_log` の最終記録ベース）で、scan自体はコンパイル総量に対して小さく、`CXX_SCAN_FOR_MODULES`削減の優先度は低いと判断した。

### 11.5 Clang AppRuntimeの残存SLoc TU（→ §12で2件とも分割完了）

- 現行ツリーで対象オブジェクトを直接ビルドし、現在の状態を確認した。`ArtifactApplicationManager.ixx` 等の前提BMIは生成できたが、次の2 TUは改造Clang 24の `Run out source location space`（ASTReaderのassertion failed / frontend crash）で失敗した。
  - `ArtifactRenderQueueService.cpp`: 13,643行・670KB・75 imports。164行目から匿名namespaceのヘルパー群（〜6,697行）と、156個のメンバメソッド（6,698行〜）で構成される。
  - `ArtifactCompositionRenderControllerLayerDrawing.cpp`: 2,805行・36 imports。未使用import候補（`Math.Vec`、`Graphics.SurfaceColorContract`）の削除を試行したが不足で、未証明のため巻き戻した。
- 分割時の制約: ヘルパーは匿名namespace共有のため、メソッドだけを別TUへ移すとヘルパー参照が壊れる。§9で実施した分割（ProjectService等）は「移すメソッド群＋その専用ヘルパー」を一緒に移す形が前提だった。本2 TUは次を推奨する。
  1. RQ: 巨大メソッド（`preflightRenderQueueAt` 665行、`startAllJobs` 734行）とその専用ヘルパー群（preflight系: 647-1,180行付近）を1 TUへ、ジョブアクセサ群（7,242行〜の小メソッド群）を1 TUへ切り分け、共有ヘルパーは内部ヘッダへ抽出する。各TUのimportは実際に使うものへ削減する。
  2. LayerDrawing: コントローラのメソッド群を2 TUへ分割し、共有ヘルパー（`Impl`パーティション側）の扱いを先に確認する。
  3. いずれもMSVC/Clang両レーンで対象オブジェクトをビルドして確認する。本番パス（レンダーキュー・描画コントローラ）のため、専用作業として切り分ける。

## 12. SLoc TU分割の実施とMSVC LLDの撤回（2026-12-12 続き2）

### 12.1 LayerDrawing分割（完了・両レーン検証済み）

- `ArtifactCompositionRenderControllerLayerDrawing.cpp`（2,805行）を4 TUへ分割した。同partitionの複数TUはCMakeが同じPCM名を生成して衝突するため、interface partition方式（既存の`:PointwisePreviewCache`と同型）へ切り替えた。
  - `ArtifactCompositionRenderControllerLayerDrawingHelpers.ixx`: ヘルパー群の宣言と型（`DirectShape3DCard`、`SceneLightEntry`、`BoxFrustumClass`等）、`LayerDrawingParams`構造体、`applySurfaceAndDrawForLayer`の宣言。
  - `...LayerDrawingHelpers.cpp`: ヘルパー定義群（95-774行相当）。
  - `...LayerDrawing.cpp`: 3Dカード節と`drawLayerForCompositionView`本体（`applySurfaceAndDraw`ラムダはパラメータ構造体経由の関数呼び出しに置換）。
  - `...LayerDrawingBranches.cpp` / `...LayerDrawingBranchesVideo.cpp`: レイヤー種別ごとの分岐を`LayerDrawingParams&`を取るbool関数として分離（元の`return;`は関数レベルでのみ`return true;`へ変換し、ネストしたラムダ内のreturnは維持）。
- 各TUのimportを実使用分まで削減した（TU-A 31→約19、ヘルパーTU 35→22等）。Clang/MSVC両レーンで4 TU全てのオブジェクトビルド成功を確認した。

### 12.2 RenderQueueService分割（完了・両レーン検証済み）

- 前提として`Impl`クラス定義（3,509行）を新モジュール `Artifact.Render.Queue.Service.Impl` へ抽出した。元々`.ixx`に前方宣言されていたネスト`Impl`は別モジュールへ定義できない（添付エラー）ため、`ArtifactRenderQueueServiceImpl`という独立クラスへ改め、Service側は `using Impl = ArtifactRenderQueueServiceImpl;` のエイリアスとした（TU1側の`impl_`参照は不変）。
- 分割後の構成（全てClang/MSVC両レーンでオブジェクトビルド成功を確認）:
  - `ArtifactRenderQueueServiceImpl.ixx`: Impl宣言・マネージャー宣言・共有ヘルパー宣言・`TileRenderMode`列挙（Service.ixxから移動し、Service側はエイリアス参照）。
  - `ArtifactRenderQueueServiceImpl.cppm`: ヘルパー定義＋`ArtifactRenderQueueManager`の非インライン化定義。
  - `ArtifactRenderQueueServiceImplMethods.cppm` / `...ImplRender.cppm`: Implメソッド群（コンストラクタ〜パーシスタンス／レンダリング実行）。
  - `ArtifactRenderQueueService.cpp`（TU1、13,643行→約1,400行）: キュー管理・リセット系。
  - `...Preflight.cpp` / `...Jobs.cpp` / `...Execution.cpp` / `...Tail.cpp` / `...Farm.cpp` / `...Start.cpp`: 残りのメソッド群。
- 途中で判明し修正した既存問題: `MotionBlurSettings` が `Artifact.Render.MotionBlurPass` と `Artifact.Composition.InitParams` の両モジュールに異なる定義で存在するODR違反だった。InitParams側を `CompositionMotionBlurSettings` へ改名（外部利用者は無しを確認）して解消した。
- 所有者参照の循環（Impl→Serviceの完全型を要する箇所）は、`owner_`を`QObject*`化し、`toJson`/`fromJson`呼び出しをImplモジュール宣言・TU1定義の自由関数へ寄せて回避した。Serviceクラスへは `friend class ArtifactRenderQueueServiceImpl;` を追加した。

### 12.3 Clang AppRuntimeの意味エラー修正（20 TU）

- §11.1の続きで、不足import・直接include漏れ・重複宣言（`applyThemeTextPalette`の二重定義をPropertyEditor側へ一本化）・`QUuid`の`{}`代入の曖昧性（`QUuid()`へ明示化）・GMF前方宣言による添付エラー（`LODManager`/`ImageByteSurfaceView`等をpurview importへ置換）を修正した。対象TUは個別に再ビルドして確認済み。

### 12.4 MSVCレーンのLLD無効化

- §10.3で有効化したMSVCレーンのLLDは、実行ファイルリンク時に `lld-link: error: ArtifactRender.lib: truncated or malformed archive (long name offset ... 'CXXMODWEAKSYM/' ...)` で失敗することを確認した（再アーカイブしても同一オフセットで再現する決定的な解析失敗で、`CMAKE_AR`の差し替えはMSVCプラットフォーム規則により無効だった）。MSVC presetの `ARTIFACT_USE_LLD` を `OFF` へ戻し（既存キャッシュの `CMAKE_LINKER_TYPE` も解除し）、`link.exe` でのリンク成功を確認した。ClangレーンのLLDは従来通り有効（生成規則がフルパスでlld-linkを呼ぶため問題なし）。
- MSVCでは `ArtifactAppRuntime` 全体と `Artifact` 実行ファイルのリンクまで成功した（exit 0）。

### 12.5 残件

- Clang AppRuntime全体は未完。残り13 TU（および`ArtifactCompositionMenu`のSettings TU）がSLoc上限系のアサーションで失敗する（`AppMain`（10,888行/102 imports）、`ArtifactInspectorWidget`（8,151行/100 imports）、`ArtifactTimelineWidget`（13,607行/72 imports）、`ArtifactAssetBrowser`（5,375行/38 imports）、`AppDebuggerWidget`（2,880行/19 imports）、`ArtifactViewMenu`（4,668行/35 imports）、`ArtifactLayerMenu`、`ArtifactCompositionEditor`（17,090行/99 imports）、`ArtifactCompositionRenderControllerImpl`（3,530行/152 imports）、`ArtifactLayerEditorWidget`、`ArtifactLayerPanelWidget`（10,451行/59 imports）、`ArtifactTimelineTrackPainterView`（12,819行/47 imports）、`ArtifactProjectManagerWidget`）。import剪定だけでは不足で（`ArtifactCompositionRenderControllerImpl` は81件剪定しても不足し巻き戻し済み）、§12.1/12.2と同型のTU分割が各々に必要。SLoc消費の実測ではimport側PCMが支配的（TU-E計測で99%）であり、分割と同時に各TUのimportを実使用分へ絞ることが必須。
- `ArtifactCompositionMenu` はSettings TU（`showSettings` 919行を分離）まで分割済みで、TU1（本体）とRenderQueue TUはClang/MSVC両レーンでコンパイル確認済み。Settings TUのClangコンパイルは、並行セッションのMF WIP（`MFSupport.cpp`のSDKシグネチャ問題）とビルドツリー競合により未完了（MSVC側も同依存で未検証）。
- `ApplicationSettingDialog` はimport剪定＋不足分の復旧でClangコンパイル成功を確認した（残り14 TUから除外）。
- Clang実行ファイルのリンクは上記TUが残るため未検証。

## 13. 追補（2026-12-14）: configure高速化とLLDブロッカー修正、synthゼロ到達の確認

### 13.1 現状確認（両ツリーで synth edges = 0）

- 既存Agentツリー: 16,003 edges / synth 0 / exe 409。
- スクラッチツリー（同一preset条件で再configure）: 15,956 edges / synth 0 / exe 404。
- §7で残存課題としていた ArtifactCore synth_0（1,104 edges）も解消済みで、graph上のsynth重複コンパイルはゼロになった。

### 13.2 configure時間の内訳と最適化

Google Trace形式のプロファイリング（`--profiling-format=google-trace`）で計測した内訳の要点:

- FetchContent populate 約32秒（新規ツリー時のみ。既存ツリーではキャッシュ済みで発生しない）
- generate（graph生成）約30秒、find_package系 約42秒、execute_process 約42秒、file() 約17秒
- `if` 評価 約15秒のうち、ArtifactCore の実装ファイル解決ループ2箇所が120万回（各604k回）で約12秒を占めた。いずれも「ファイル毎に `get_cmake_property(VARIABLES)` で全変数を列挙し、regex照合する」実装だった。

対策として、ドメイン/所有ターゲットの解決をループ前段の事前計算マップ（list(FIND)検索）へ置換した（`ArtifactCore/CMakeLists.txt`、first-match順序の意味論を保持）。効果:

- Configuring 27.0秒（従来の暖キャッシュ時44〜49秒から短縮）
- 置換前後の `build.ninja` 全15,952 edges について FLAGS/DEFINES/INCLUDES/rule が完全一致（振る舞い同一を実証）
- ArtifactWidgets のビルド成功で検証

なお REAL_PATH 系は字句正規化（`cmake_path(NORMALIZE)`）への置換が既に入っており、残りの file() コストは主に Artifact 側の partition 検出スキャン（約6秒）だった。partition検出はマニフェスト生成時に移すのが本筋だが、生成スクリプトが存在せず手動リスト保守になるため今回は見送った。

### 13.3 LLDブロッカーの修正

ルート `CMakeLists.txt` の LLD分岐にある `$ENV{ProgramFiles(x86)}` は、括弧を含む環境変数名としてCMake構文エラーになるため、`ARTIFACT_USE_LLD=ON` は常時失敗していた。リテラルパス `C:/Program Files (x86)/...` へ修正した。preset `x64-Debug-ClangCL` には既に `ARTIFACT_USE_LLD=ON` / `ARTIFACT_LLD_THREADS=8` / `ARTIFACT_USE_SCCACHE_DILIGENT_WITH_CLANG_CL=ON` が入っており、修正後にClangレーンのconfigureとリンクが成功することを確認した（Widgets DLL再リンクは数秒オーダーで、差分の正確な評価は大規模リンク時が望ましい）。§12.4のMSVCレーンLLD失敗（アーカイブ解析エラー）は本修正とは別の問題であり、Clangレーンとは無関係である。

### 13.4 `all` クロージャとテスト除外の判断

- `all` の到達edgesは14,718（graph全体の約92%）、`Artifact.exe` 単体は11,862 edges。テスト群＋toolsは約19%を占める。
- テストexeへの `EXCLUDE_FROM_ALL` は Tests preset（allビルド→ctest）のワークフローを壊すため実施しなかった。日常ビルドは `--target Artifact`（約−19%）を推奨する。テストexeのfeature単位統合が次の大きな削減余地として残る。

### 13.5 見送った項目と理由

- **PCH**: モジュール実装ユニット中心の構成ではGMF（global module fragment）の再パースが主コストであり、PCHの適用範囲が限られる。効果が見込める対象が小さく、見送った。
- **sccacheのOpenUSD/SPIRV拡張**: Diligent分はpresetで有効化済み。OpenUSDへの拡張は既存ツリーでの初回再ビルド（約1,155 TU）を強いる割に、継続ツリーでは効果がないため見送った。
- **RenderController系imports最小化**: 対象の `ArtifactCompositionRenderControllerImpl.cpp` とインターフェース `.ixx` が現在作業中（未コミット変更あり）のため、§12のTU分割作業との競合回避として未実施。

## 14. 追補（2026-12-15）: テストexeのEXCLUDE_FROM_ALL化、MotionPath剪定のブロッカー確認、ディスク整理

### 14.1 テストexeの `EXCLUDE_FROM_ALL` 化（§13.4の判断を変更して実施）

- buildPresetの `targets` フィールドがCMake 4.4.4で利用可能であることを最小実験で実証した（指定ターゲットのみビルドされることを確認）。
- ルート `CMakeLists.txt` に集約ブロックを追加した: `tests/` 配下（tests本体・Artifact・ArtifactCore・ArtifactPr条件付き）の全EXECUTABLEターゲットへ `EXCLUDE_FROM_ALL` を設定し、集約ターゲット `ArtifactAllTests` を作成。Tests preset（MSVC/Clang両方）へ `"targets": ["ArtifactAllTests"]` を指定したため、`cmake --build --preset x64-Debug-Tests` → `ctest --preset ...` のワークフローは維持される。
- 効果計測: `all` の到達edgesは14,718→12,007（−2,711）、含まれるexe数は398→7。`Artifact.exe` 単体のclosure（11,862 edges）は不変で、製品側への影響はない。
- 実装上の注意: `BUILDSYSTEM_TARGETS` の取得には `get_property(DIRECTORY ...)` が必要で、`get_directory_property` 形式では空になることを最小再現で確認した（CMakeの癖）。

### 14.2 MotionPath import剪定のブロッカー（ImplのSLoc枯渇）

- スクラッチツリーでMotionPath TUの依存closure（7,342 edges）をビルドした結果、残り1件の `ArtifactCompositionRenderControllerImpl.cpp` が改造ClangのSLoc枯渇で失敗した（診断: ASTファイルからロードされたlocation 2.11GB、全量2.14GBで使用可能容量の99%）。Partition系TUはすべてこのImpl PCMに依存するため、MotionPath自体の剪定検証もこのブロッカーで進められない。
- 残存SLoc TU（AppMain/InspectorWidget/TimelineWidget/AssetBrowser/ProjectManagerWidget/CompositionEditor/LayerPanelWidget/TimelineTrackPainterView等）は全て作業中（未コミット変更あり）であることを確認したため、競合回避として剪定は実施しなかった。§12.5のTU分割が完了した時点で、シンボル走査による候補抽出（152 imports中64件が本文識別子に現れない）→コンパイル検証→戻し入れ、の手順で再開できる。

### 14.3 ディスク整理（J: 0GB → 約254GB、C: 19GB → 約106GB 空きへ回復）

- Jドライブの最大要因は、3コピーにハードリンク共有された `.git` loose objects（メイン215,737個/71GB＋branch-review 127,423個/55GB）であり、`git repack -a -d` を順次適用中（完了後に効果を検証する。ハードリンクのため全コピー処理後にブロックが解放される）。
- 削除した再生成可能物: 旧ビルドツリー群（ClangCL互換レーン68GBほか）、`ArtifactStudio-main/out` 100GB、CosPattern旧build群約26GB、TacticsGame/RTSの混合生成物28GB、J:\temp probe群・両AI venv・未使用Qt・vcpkgキャッシュ（buildtrees 90GB/packages 10.7GB/downloads 2.9GB）等。合計でJ: 約380GB、C: 約104GBを回復した。
- 保持判断とした大きな残存: Agent-MSVCツリー148GB（Dec 12使用、互換レーン）、StabilityMatrixデータ48GB（Nov 2、モデル資産）、ImageAlgebraLab出力83GB（Dec 13〜進行中）、WideSlocTrial 56GB（使用中）。ソースツリーと未コミット変更のあるコピーは削除していない。

### 14.4 §13.4/§13.5への訂正

- §13.4はEXCLUDE_FROM_ALL見送りと記載したが、§14.1のとおり実施済みである。
- §13.5のsccache OpenUSD拡張見送りも、現在のルートCMakeListsではOpenUSDのadd_subdirectoryがsccacheラッパーで囲まれており（ARTIFACT_USE_SCCACHE_DILIGENT_WITH_CLANG_CL連動、presetでON）、実施済みである。

## 15. 追補（2026-12-15）: .git肥大の解消（repack+prune）と /Zi 計測結果

### 15.1 git loose objects の肥大と解消

- 3コピーの `.git/objects` は同一inodeをハードリンク共有しており、loose objectsがメイン215,737個（71.4GB）・branch-review 127,423個（54.9GB）に肥大化していた（容量計測では共有分を二重・三重に数えていた）。
- メインリポジトリ: `git repack -a -d -l` で到達可能分を44.3GiBパックへ集約（loose 215,851→44,985個）後、`git prune --expire 2.weeks.ago` で到達不能な古いlooseを削除（残り2,889個/50MBは2週間以内の到達不能分として保護）。
- branch-review: 到達可能分は小さく（pack 182MB）、残り127,391個は全て到達不能→pruneで全削除。**この時点で約55GBが解放された**（共有inodeのリンクが外れた分）。
- ArtifactStudio-mainコピー: repack適用済み（loose 215,737→2,701個、pack 44.29GB）。最終的なobject store実容量は、ハードリンク共有だったloose約71GB（実体）に対して各コピー独立のパック計約89GBとなり、合計では微増だった。ただし到達不能な古いloose（branch-review側で約55GB相当の実体を含む）はpruneで解放され、J: 空きは満杯状態から274GBまで回復した。教訓: ハードリンク共有コピーへのrepackは「共有looseの二重・三重管理」を解く一方、コピー毎のパックが同一内容を複製するため、コピー自体の削減が次の容量策になる。4コピー目の `.git`（サブモジュール側）は元から健全（looseほぼ0）だった。
- 教訓: 長期運用リポジトリでは `git gc` を定期実行すべきで、looseが数十万個に達するとrepack自体に数時間かかる。`maintenance` デーモン（git maintenance start）の有効化も選択肢。

### 15.2 /Zi vs /Z7 の単一TU計測（効果なし）

WidgetsのTU（FloatColorPicker.cpp）を手動コンパイルで比較したところ、`/Zi` でもオブジェクトサイズ・PDB産出は同一（clang-clでは実質同一）で、所要時間も誤差範囲（10〜14秒）だった。プロジェクトが `/Z7` Embedded を選択している理由（共有PDB競合の回避）は妥当であり、形式変更による高速化は見込めない。

### 15.3 MotionPath import剪定のブロッカー再確認

MotionPath TUの依存closure（7,342 edges）をスクラッチツリーでビルドした結果、唯一の失敗は前提モジュール `ArtifactCompositionRenderControllerImpl.cpp` のSLoc枯渇（AST location 2.14GB使用・99%）だった。Partition系TUはすべてこのPCMに依存するため、個別TUのimport剪定では検証が進められない。SLoc消費の99%はimport側PCM由来であることも同診断で再確認した（§12.5と一致）。剪定の再開条件は、§12のTU分割によりImpl PCMが生成できるようになることである。

### 15.4 ディスクの最終状態（この追補時点）

- J: 空き 274.5GB（満杯状態から回復）、C: 空き 105.5GB（vcpkgキャッシュ削除後）。
- 残存する大きな判断材料: Agent-MSVCツリー148GB（Dec 12使用）、StabilityMatrixデータ48GB（Nov 2、モデル資産）、ImageAlgebraLab出力83GB（進行中）、WideSlocTrial 56GB（使用中）。いずれもユーザーの利用状況に依存するため削除していない。

## 16. 追補（2026-12-15）: スキャンキャッシュによるconfigure高速化、repack完了

### 16.1 file(STRINGS) スキャンのmtimeキャッシュ化

configureプロファイル（§13.2）で残存していた反復コストは、内容スキャン系だった。

- Artifact partition/source-only分類（約800ファイル×最大2スキャン）
- Artifact impl分類（約780ファイル×最大3スキャン、同じく `file(STRINGS)` 連鎖）
- ArtifactCore GPU/Mpm importスキャン（501ファイル×最大3スキャン）

いずれも「path + mtime」をキーに分類結果（partition/export/named/import/GPU/Mpmフラグ）をバイナリ側キャッシュファイルへ保存し、変更・新規ファイルのみ再スキャンする方式へ置換した（キャッシュミス時は従来の正規表現をそのまま実行するため分類結果は不変）。

効果の実測（同一ツリーでの再configure比較）:

- Configuring 27.0秒 → 21.4秒（暖キャッシュ時。初回はキャッシュ書き込み込みで24.3秒）
- 置換前後で `build.ninja` 全15,958 edgesの FLAGS/DEFINES/INCLUDES が完全一致（振る舞い同一を実証）

削減幅は数秒程度に留まった（TIMESTAMP取得とリスト検索のオーバーヘッドがあるため）。追加の高速化は、生成（約17秒）と find_package（Qt設定ファイルの再評価）が支配的であり、graph規模の削減（テスト統合など）以外に大きな伸びしろは薄い。

### 16.2 repack完了と最終的な容量状態

- メイン: pack 44.29GB・loose 2,762個（53MB、2週間以内の到達不能分として保護）。
- branch-review: pack 182MB・loose 0。
- ArtifactStudio-main: pack 44.29GB・loose 2,762個（メインと同一reachable集合のため同サイズのパックを複製保持する形になった）。
- J: 空き271GB、C: 空き102GB。残存する判断材料は §15.4 のとおり（Agent-MSVC 148GB、StabilityMatrix 48GB、mainコピー全体約49GB、ImageAlgebraLab 83GB、WideSlocTrial 56GB）。

## 17. 追補（2026-12-15）: テストexe統合のトライアル（ArtifactCore系153件→1exe）

### 17.1 実装方式

- `artifact_add_test` に `GROUP` オプションを追加した。グループ指定時はソースを全域プロパティへ集約し、CTestエントリはその時点で即時登録する（`--gtest_filter=<Suite.*...>` をソースのTEST/TEST_Fマクロからconfigure時に抽出）。これにより呼び出し直後の `set_tests_properties` は従来どおり効く。
- `artifact_finalize_test_group` がグループexeを1本生成し、元のテスト名ごとにaliasを作成する（`--target <旧テスト名>` でのビルドはalias経由でグループexeのビルドになる）。
- 適用範囲: `tests/ArtifactCore` の `LIBS=ArtifactCore` 完全一致かつ追加プロパティ無しの153件（158ソース）。特殊プロパティ付き1件（Physics3DContractTest）と、後続で対象を参照する3件（AtmosphereFog/ViewportTransformer/Procedural3DQualityLodTest）は個別ターゲットのまま維持した。

### 17.2 トライアル結果（スクラッチツリーで検証）

- configure成功。ctest総件数は530件で個別エントリ名が保持されることを確認（グループ化したMaterialContractTestと個別のPhysics3DContractTestの両方が `-R` で引ける）。
- graph: exeリンクedgesは255（統合前402相当から−147）。グループexeのリンクedgeは1本、総edgesは15,217（golden比−741）。
- グループ内での Suite.Case 重複登録は0件（全158ソースを走査して確認）。
- グループexeのビルドは、現在のソースツリーの既存破損（§6.1/§14.2と同系統: Core側3TUの失敗と、それに連なるPCM未生成）により完走しなかった。対照としてグループ外の単体テスト（Physics3DContractTest）を同じツリーでビルドしても同一のCore依存3件で失敗することを確認しており、グループ固有の失敗ではない。リンク段でのシンボル衝突の有無は未検証（リンクに到達していないため）であり、ツリーが再びビルド可能になった時点で最初のグループリンクがその検証になる。

### 17.3 判断

統合機構（configure・CTest登録・alias・graph効果）は正しく動作することを確認したため、実装は維持する。残存リスクは (a) リンク時のシンボル衝突（判明した場合は該当ファイルをグループから外す手順で対応）、(b) 個別テストの初回ビルドがグループ全体のコンパイルを伴う点、である。Artifact側のRasterizer群（59件）・AppRuntime群（48件）への展開も同機構で可能だが、同様の検証が完了してから行う。

### 17.4 トライアル第2ラウンド（2026-12-15）: 前提修正3件と残存ブロッカーの分類

- グループビルドの前提として、既存破損のうち明確な3件を修正した（いずれもクリーンなファイルへの最小修正）: `EdgeEcho.cpp` / `MotionTrail.cpp` への `<memory>` 直接include追加、および `Core.ArtifactFunction` の所有権を本体ターゲットから `ArtifactCoreEnvironment` へ移す所有リスト変更（Environment側のTokenExpansionが本体モジュールをimportしつつ本体がEnvironmentをリンクする循環を断つため。ファイル移動なし、所有リストへの追加のみ）。
- 再ビルドの結果、失敗は57件→21件に減少した。残存の内訳は (a) ImageProcessing系13件: テスト側が `import ImageProcessing.BroadcastColors;`（dot形式）と書く一方で実体はpartition宣言 `export module ImageProcessing:BroadcastColors;` になっており、モジュールが見つからない（単体でも同一失敗になる既存破損）、(b) 作業中のsplit側2件（Gridのcopy constructor削除問題、Audioの `<atomic>` 不足。いずれも作業中のため未修正）、(c) テストソース側の既存エラー5件（API漂移に伴うもの）。
- グループ固有の失敗（重複シンボル・設定起因のエラー）は依然として確認されておらず、リンク検証はツリー全体の復旧後に持ち越す。Rasterizer/AppRuntime群への展開もその後とする。

## 18. 追補（2026-12-15）: グループexeのリンク成功と実行検証、Rasterizer/AppRuntime群の展開

### 18.1 前提修正（クリーンなファイルへの最小修正のみ）

- `EdgeEcho.cpp` / `MotionTrail.cpp` への `<memory>` 直接include追加（`std::make_unique` 使用箇所に対応）。
- `Core.ArtifactFunction` の所有権を本体ターゲットから `ArtifactCoreEnvironment` へ移動（所有リストへの追加のみ、ファイル移動なし）。TokenExpansion が本体モジュールをimportしつつ本体がEnvironmentをリンクする循環によりモジュール解決が失敗していたものを、依存を一方向化して解決した（単体ビルド成功で確認）。
- テスト側の既存破損のうち明確なもの: ImageProcessing partition系13件のimportを `import ImageProcessing;`（primaryモジュール経由）へ修正（primaryがpartitionを再exportしていることを確認）、不足import追加3件（ArtifactFunctionRef / Shape.Path / Shape.Operator）、改名追随1件（ModifierKey::NoModifier → None）。

### 18.2 グループexeのリンク・実行検証

- `ArtifactCoreContractTests.exe`（123件分・82MB）のリンクが成功した。重複シンボルは、未使用スタブ `include/Core/ShapePath.ixx`（モジュール名 `ShapePath`、実クラスとは別定義の空ctor/dtor）が本体側に残存していたことによるもので、マニフェストからの除外で解消した（実クラスは Shape.Path 側）。
- 実行: グループexe単体で TimeCodeTest.* を実行し12/13通過（残り1件は従来からの既存失敗）。ctest経由のサンプル（Material/ColorScopes/Fracture各エントリ）も通過を確認。
- 153件分のctest全件実行（124エントリ、-j8）では、ビルド不能な単体分（Not Run）と既存の実行時失敗・タイムアウトが混在した。切り分けとして ThreadPoolContractTest を一時単体化して同じハングを再現したため、ハングは統合起因ではなく既存破損と確定した（GROUP指定は復旧済み）。残る実行時失敗の一部は単体対照未実施であり、統合による静的初期化の影響の可能性は完全には排除できない。

### 18.3 Rasterizer/AppRuntime群への展開

- Rasterizer群59件（LIBS=ArtifactEffectsRasterizer）とAppRuntime群のクリーンな20件を、それぞれ `ArtifactEffectsRasterizerTests` / `ArtifactAppRuntimeTests` へグループ化した（アプリ生成TU・グローバル環境TU・特殊プロパティ・後続参照のある28件は個別ターゲットのまま）。
- configureとctest登録（総件数530件維持、graphのexeリンクedges 402→205）を確認。Rasterizerグループのビルドでは、モジュール再構成に伴う既存のモジュール未検出（ImageProcessing系partitionのテスト側import不整合など）とテスト側ソースエラーで失敗し、単体でも同一失敗になることを確認済みのため、リンク検証はツリー復旧後に持ち越す。AppRuntimeグループはImplのSLoc枯渇（§14.2）によりビルド検証自体が現在不可能である。

## 19. 追補（2026-12-15）: MSVCレーンでのRasterizer/AppRuntimeグループ検証

§18.3の結論をMSVCレーンで更新する。Wドライブのスクラッチツリー（専用toolchain `toolchain-msvc-v143.cmake`、VS18 Community 14.51のcl.exe、Insiders vcvars環境）で両グループexeのビルドを試行した。

### 19.1 Core側ブロッカーの修正（ArtifactFunction所有権とMSVC明示参照）

- 初回MSVCビルド（Rasterizer 38失敗 / AppRuntime 4失敗）の内訳は、Core依存4件（TokenExpansion・InputOperatorが `Core.ArtifactFunction`、PluginRegistry・LottieExporterが `Core.ArtifactUtility`）＋グループTUのモジュール未検出30件＋テスト側ソースエラー4件だった。
- 修正: `Core.ArtifactFunction` の所有権を本体ターゲットから `ArtifactCoreEnvironment` へ移した（TokenExpansionと同一ターゲット化）。あわせてloop1（基本参照）・loop2（import参照）へ当該モジュールのprovider分岐を追加し、未スキャン実装3件（InputOperator/PluginRegistry/LottieExporter）のハンド分岐へ不足参照を追加した。
- 次ラウンドで、所有権移動により同一ターゲット暗黙解決が効かなくなった本体・分割側の未スキャン実装10件（CrashHandler/AbstractProperty/AngelScript群/Python群/CSharpScriptEngine/CollaborationWebSocket/Media群）が新たに顕在化したため、loop1直後に対象10ファイルへ明示 `/reference`＋producer依存を付与するブロックを追加した。
- 検証: 対象TUのスポットビルドがMSVC・Clang双方で成功（Clangは新規スクラッチツリーでTokenExpansion/InputOperator.ixxを確認）。

### 19.2 Rasterizerグループ（MSVC）: リンク成功、ctestは23/48合格

- グループexe `ArtifactEffectsRasterizerTests.exe`（85.9MB）のリンクが成功した。重複シンボルはない。
- 前提として、finalizeのclosure拡張を `ArtifactEffectsRasterizer` 含むグループにも適用し、全 `ArtifactEffects*` split libをリンクするようにした（テストがimportするモジュールのproducerが歴史的なLIBSのINTERFACE closure外にあるため。単体LIBSは変更していない）。
- ctest実行（グループ48エントリ）: 23件合格 / 25件が実行時失敗（主にtemporal系エフェクトの数値・挙動アサーション）。テストはエフェクトクラスを直接構築して検証しており、失敗はグループ化の機構によるものではないと判断する（ただし、モジュール移行で単体コンパイル自体が不可能だったテストには単体対照が存在しない）。残り8件のNot Runは、グループ化されていない単体ターゲット（7件）と、グループから外したGlowテスト（1件）の未ビルド分である。
- 実行環境メモ: MSVCスクラッチでは `WinPixEventRuntime.dll` がexe隣へコピーされず、そのままでは起動できない（`0xc0000135`）。検証時は同DLLのディレクトリ（`WinPixEventRuntime/bin/x64`）をPATHへ前置した。単体テストでも同一の環境問題になるはずの既存事象とみられる。

### 19.3 AppRuntimeグループ（MSVC）: テストTUは全てコンパイル可、リンクはユーザー作業中コードで停止

- グループ19件のテストTUは全てコンパイル可能になった（後述のテスト側修正後）。
- exeリンクは `ArtifactAppRuntime` ライブラリ自体の失敗で停止しており、失敗は3TUのみで、全てユーザーが編集中のファイルである: `src/AppMain.cpp`（C1116、ProblemViewWidgetのQMetaType引数）、`src/Layer/ArtifactAbstractLayerImpl.cpp`（`ArtifactMarker` 未宣言）、`src/Widgets/Render/ArtifactCompositionRenderControllerImpl.cpp`（C1116）。これらには触れていないため、AppRuntimeグループのリンク・実行検証は作業完了後に持ち越す。

### 19.4 テスト側の既存破損修正（クリーンなファイルのみ）

- import名の是正: Glow（`Artifact.Effect.Rasterizer.Glow`→`Artifact.Effect.Glow`）、TimeDisplacement（→`Artifact.Effect.Distort.TimeDisplacement`）、Decal（→`DecalEffect`）、不足import（VectorFlowGlitch、Shape.*系3件）、`name()`→`getName()`（FilmDamage/PixelSortPro）。
- API追随の機械修正: `auto*`→`auto`（Lofi 7箇所）、`const auto&`→`auto&`（RenderContextLodのregisterSnapshot呼び出しのある4箇所）、曖昧な重みなし呼び出しへの `int64_t` 型付け（VideoProxyQualityLod 4箇所）、`PropertyGroup::properties()`→`allProperties()`＋`->`（NoiseLayer）、末尾のゴミ行除去（TwistTransform）。
- グループから除外したもの: PixelSort（EffectContext::samplerのAPI漂移）、Decal（AppRuntime所有で上記ブロッカーに巻き込まれる）、RasterizerGlow・EffectParameterLod（使用している `Artifact::RasterizerGlowEffect` クラス自体が消滅しており、代替APIへの写像が一意でない）。いずれも単体でも同一失敗になる既存破損であり、グループexeの検証を止めないための除外である。

### 19.5 残存事項

- AppRuntimeグループexeのリンク・実行（ユーザー作業中の3TUの復旧後）。
- Rasterizerグループの実行時失敗25件の切り分け（エフェクト再実装側の挙動差かテスト期待値の陳腐化かは、製品側の意図確認が必要）。
- ClangレーンでのRasterizerグループ再検証（finalizeのclosure拡張はレーン共通だが、今回のリンク成功はMSVCレーンでのみ確認した）。
