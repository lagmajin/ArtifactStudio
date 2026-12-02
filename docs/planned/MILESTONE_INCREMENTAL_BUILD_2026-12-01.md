# 差分ビルドの最適化

**最終更新:** 2026-12-02
**ステータス:** In Progress

既存の ClangCL / MSVC / Ninja ツリーで、日常の実装変更を対象オブジェクトと必要な再リンクに収める。Diligent と OpenUSD の成果物は、依存側のソース、構成、ツールチェーンに変更がない限り再利用する。

## 確認できた範囲

- CMake 4.5.1 で既存 ClangCL ツリーを再構成できた。構成が落ち着いた状態で `EnvironmentVariable.cpp` の更新を模擬した結果、実装オブジェクト1件を再コンパイルし、Diligent BasicPlatform と Vulkan の再コンパイルは0件だった。
- OpenUSD のヘッダーコピーは出力内容が同じ場合に更新時刻を維持する。Ninja でコピー33件を実行し、検証対象の `env.cpp` の再コンパイルは0件だった。
- `MeshImporter` を `ArtifactCoreMeshImport` に移した。CMake 4.5.1 の生成グラフでは、OpenUSD の生成ヘッダーを待つ順序依存が `ArtifactCore` で0件、インポーターで21件。 `RawImage.cpp.obj` から到達するコマンドは2,312件から1,208件に減り、OpenUSD のコピーとコンパイルは含まれない。モジュールのインターフェースと実装は新ターゲットだけが持ち、キャプチャ用実行ファイルのリンクルールには新ターゲットと OpenUSD が残る。インポーターの静的ライブラリ生成は後述の検証で完了した。実行ファイルの最終リンクは未検証。
- MSVC ランタイムの探索先を修正して D3D12 プローブが通り、Diligent の D3D12 ターゲットが生成された。この切り替えで Diligent のコンパイルコマンドが変わり、既存ツリーに一度限りの再ビルドが発生した。
- Core から D3D12 とシェーダーツールの順序依存を外し、Core の Vulkan ファクトリー参照を利用側のリンクで解決するようにした。生成グラフの `RawImage.cpp.obj` から到達するコマンドは1,208件から849件になった。D3D12 と Vulkan はアプリのリンクに残る。
- この依存分離後、`RawImage.cpp.obj` を実際にビルドした。ツリーを再利用して `RawImage.cpp` の更新時刻だけを変えた場合、そのファイルのスキャンとコンパイル、および Core の dyndep 再生成が走った。コンパイル1件、OpenUSD と Diligent の処理は0件。元の更新時刻は復元した。
- ClangCL プリセットは Ninja のレスポンスファイルを使用する。従来は `CreativeEffectFactory.cpp` のスキャンが Windows のコマンド長上限で止まった。レスポンスファイルでスキャンが通り、ClangCL で不要な MSVC 用 IFC 参照を追加しないようにした後、同ソースと `RawImage.cpp` の生成ルールの IFC 参照が0件になった。
- ClangCL の Diligent 専用 sccache は新規ツリー向けの選択肢。既存ツリーでランチャーを切り替えるとコンパイルコマンドが変わる。生成された `BasicFileSystem.cpp` のコンパイルコマンドで出力先だけを一時ディレクトリに変え、sccache を2回呼び出した。1回目はミス、2回目はヒット。バックエンド全体でのヒット率は未計測。

- SDK の絶対パスから `fxc` を起動する構成で、D3D12 と `ArtifactCoreMeshImport` の静的ライブラリを生成した。同じ2ターゲットを無変更で再度要求すると Ninja は `no work to do` を返し、シェーダー生成と C++ コンパイルはいずれも0件だった。実行ファイルの最終リンクとは別の検証。

## 残る作業と判定条件

CMake の `OPTIMIZE_DEPENDENCIES` を一律有効にした試行では、ClangCL の `Event.ixx` が使う合成ターゲットのモジュールマップから `Event.Bus` が欠けた。この設定を撤回し、モジュールマップの参照と `Event.ixx` のコンパイルが復元することを確認した。撤回後の `RawImage.cpp.obj` から到達するコマンドは862件で、OpenUSD のヘッダーコピー、D3D12、Vulkan、SPIRV-Tools の処理は含まれない。

ClangCL の統合ビルドで、従来のスキャン対象から外れていた ReactiveEvents.cppm が自分のモジュールを解決できなかった。既存の .cppm 実装を C++ ソースとして依存スキャンに通し、Reactive.Events.pcm を指すモジュールマップと実装オブジェクトの生成を確認した。

1. 同一ツリーで無変更、実装のみ、公開モジュール、外部依存更新をそれぞれ計測する。実行したスキャン、コンパイル、アーカイブ、リンクを Ninja の出力から数える。`ninja -t commands` は到達可能なコマンドを列挙するため、実行数の判定には使わない。
2. 通常の実装変更では、無関係なオブジェクトと Diligent / OpenUSD の再コンパイルを0件にする。公開モジュール変更では依存する利用側の再コンパイルが走ることを確認する。
3. 分離したインポーターを使う実行ファイルの最終リンクを検証する。
4. D3D12 が有効なアプリ側の統合ターゲットで初回ビルドを済ませ、無変更での再実行を確認する。

### CMake が生成する BMI の構成差

現在の ClangCL の生成グラフでは、ArtifactCore の直接の合成ターゲットにモジュールスキャン規則が4,932件あり、同じ Animatable(deprecated).ixx だけでも9構成に登録されている。これは生成規則の件数であり、増分ビルドの実行件数は別途計測する。統合リンク確認後に、利用側ごとに BMI を再生成させるコンパイル定義、オプション、継承依存を照合する。統一できる条件を絞り、必要な ABI とモジュール可視性を保った状態で BMI の生成数と公開インターフェース変更時の再コンパイル数を比較する。

同インターフェースの synth_0 と synth_1 を比較すると、生成された定義とインクルードの集合は一致した。オプションの集合には差があり、synth_0 は /openmp、synth_1 は /WX- と /permissive- を追加している。警告設定の統一と OpenMP の適用範囲の見直しは、別々に生成グラフで効果を測る。

アプリの CMake では Artifact 全体に OpenMP の使用要件を適用している。Artifact、ArtifactCore、ArtifactWidgets の C/C++ ソースを検索した範囲では OpenMP プラグマ、API 呼び出し、_OPENMP 判定は見つからなかった。ターゲット全体への適用を外す試行では、依存ヘッダー経由の使用とアプリのリンクも確認する。

ArtifactWidgets は OpenMP を PUBLIC でリンクし、Artifact も OpenMP を直接リンクする。現在の生成済み Ninja グラフで /openmp があるスキャン規則は、ArtifactAppRuntime の実ターゲットに1,146件、ArtifactCore の直接の合成ターゲットに2,740件あった。CMake の合成ターゲットは利用側のコンパイルオプションを引き継ぐため、両方の適用箇所を確認対象とする。 [CMake 4.5 の C++ モジュール仕様](https://cmake.org/cmake/help/v4.5/manual/cmake-cxxmodules.7.html)

Artifact と ArtifactWidgets のターゲット全体の OpenMP 依存を外し、CMake 4.5.1 で同じ ClangCL ツリーを再構成した。ArtifactCore の直接の合成ターゲットのスキャン規則は4,932件から2,740件に、Animatable(deprecated).ixx の登録は9構成から5構成に減った。再構成後の Ninja ファイルには /openmp を含む FLAGS 行が0件。削減値は生成グラフの比較であり、実行ファイルのリンクと無変更再実行を引き続き検証する。

### 差分ビルドの再測定

同じ ClangCL プリセットのビルドツリーと Ninja を使う。最初に対象をビルドして成果物をそろえ、同じ対象を無変更で再実行する。通常の実装編集の確認は RawImage.cpp、公開インターフェース経由の確認は EnvironmentVariable.ixx と、それを import する実装を使う。更新時刻だけを進めた場合の測定は、実際の編集時に起こる依存の変化と区別する。測定後は元の更新時刻を復元する。

Ninja の -d explain で再実行理由を記録し、ログの Scanning、Building CXX object、Linking の件数と対象を採取する。Diligent と OpenUSD は、ログに記録されたパスで照合する。Ninja がグロブの確認だけを行うケースでは、スキャン、コンパイル、リンクをいずれも0件と数える。CMake やコンパイラを変更した直後の初回ビルドは別に記録する。

残る5構成に含まれる /permissive- と /WX- を現行の clang-cl の -### 出力で照合した。比較では /WX- が -Wno-error を追加し、/permissive- が -fdelayed-template-parsing を外す。/permissive- の統一はテンプレート解析に影響するため、警告オプションの整理と独立に検証する。

OpenMP 依存を外した統合ビルドでは、MediaImageFrameDecoder.cpp のコンパイルで ClangCL が停止した。実装のモジュールマップが Memory.SharedPtr の合成 BMI を選び、Video.VideoFrame のインターフェースが通常の PCM を選んでいた。診断として実装側の参照を通常の PCM に揃えた単体コンパイルは成功した。生成されたモジュールマップを直接書き換える恒久対策は採用せず、ターゲットのコンパイルオプションを整合させる試行を行う。

Core のオプション順を Media／Video に揃える試行後も、同じ BMI の混在とフロントエンド停止が再現した。MediaImageFrameDecoder.cpp で既存の GpuVideoFrame::lifetime の型を使用して Memory.SharedPtr の重複した直接 import を外したところ、Ninja が通常の PCM を一つだけ記録し、対象オブジェクトを生成した。統合ビルドを同じツリーで再開した。

MediaAudioDecoder.cpp でも通常 PCM と合成 BMI の混在で ClangCL が停止した。ArtifactCoreMedia の直接リンクから ArtifactCore を外し、ArtifactCoreVideo と ArtifactCoreThread の PUBLIC 依存を利用すると、CMake が生成するモジュールマップの Core 参照が同じ合成ターゲットに揃った。元のオーディオ実装で対象オブジェクトの再生成に成功し、統合ビルドを再開した。

MediaPlaybackController.ixx で同じ混在が再現したため、ClangCL で Playback・NLE・Event の /EHsc 指定を関連ターゲットに揃えた。生成されたモジュールマップは通常の Playback.State、Video.VideoFrame、Memory.SharedPtr の PCM を選択し、MediaPlaybackController.ixx、MediaAudioDecoder.cpp、MediaImageFrameDecoder.cpp の3件が同じ Ninja 実行で成功した。

FileInfo の実装では、親インターフェースのない File:Info パーティションを手動 BMI 参照で扱っており、ClangCL で FileInfo の宣言を解決できなかった。通常の名前付きモジュール File.Info に揃え、スキャン対象に戻した。Ninja が File.Info.pcm と実装オブジェクトを生成することを確認し、MSVC 用参照表も更新した。MSVC の実コンパイルは未実施。

AIContext.ixx では AI の直接リンクと Configuration／Grid 経由のリンクから通常 PCM と合成 BMI が混在した。Configuration と Grid の ClangCL オプションを揃え、AI は Configuration の公開依存を利用するようにした。生成されたモジュールマップは Core の通常 PCM に揃い、対象オブジェクトの生成に成功した。

統合ビルド途中の Ninja 実行履歴では、ArtifactCore の合成 BMI のうち AbstractImageEffect.ixx が22.4秒、AbstractProperty.ixx が10.9秒だった。単発の観測値だが、合成構成の削減効果を見る際には件数に加え、同じ構成のビルド経過時間も比較する。

アプリ側で SurfaceAlphaMode を使う LumaKeyEffect.cpp と DifferenceKeyEffect.cpp に型を定義する Graphics.SurfaceColorContract の直接 import を追加し、両方のコンパイルが通った。ArtifactIRenderer.cpp では Diligent の CreateQuery が void を返すため、出力ポインターで生成結果を確認するよう修正し、対象オブジェクトを生成した。

ArtifactAppRuntime の依存グラフ生成では、描画コントローラーの :Impl パーティションが公開ファイルセットに入り、非公開パーティションを参照して停止した。実装ソースのパーティション判定に export module も含め、:Impl を既存の非公開ファイルセットに分類した。修正後は ArtifactAppRuntime の CXX.dd が生成され、アプリのコンパイルへ進んだ。

アプリの ArtifactAbstractComposition.ixx のコンパイル中に ClangCL のワーキングセット約7.5 GB、空き物理メモリ約140 MB を観測した。生成済みモジュールマップは126行。統合検証の並列度は1とし、公開インターフェースの依存を減らす際はこの箇所を優先して計測する。

ArtifactAbstractComposition.ixx はコンパイルを完了した。Ninja の実行履歴では99.7秒で、生成された Artifact.Composition.Abstract.pcm は約89.6 MB。処理中のワーキングセットは約8.3 GBまで観測した。

Ninja 履歴では ArtifactAbstractComposition.ixx に加えて、ArtifactProject.ixx が89.9秒、ArtifactPlaybackEngine.ixx が86.4秒、ArtifactAbstractLayer.ixx が83.4秒だった。公開モジュールの依存削減では、これらの時間と利用側の再コンパイル件数を同じ ClangCL 構成で比較する。

ArtifactApplicationManager.ixx は Clang 22.1.3 で `ran out of source locations` に達した。公開宣言で参照する EnTT の型を前方宣言ヘッダーに切り替え、合成ターゲットの BMI を縮小する設定を試した。CMake 4.5.1 の Ninja ルールから縮小 BMI を生成し、関連ライブラリはビルドできたが、ApplicationManager の `import Artifact.Service.ActiveContext` で同じ上限に達したため、CMake の内部ルールを上書きする試行は取り消した。統合ターゲットのリンクと実行は未確認。 [Clang の Reduced BMI 仕様](https://clang.llvm.org/docs/StandardCPlusPlusModules.html#reduced-bmi) [LLVM のソース位置上限の報告](https://github.com/llvm/llvm-project/issues/139453)

縮小 BMI の設定変更直後は、同じツリーでプロジェクト内の BMI とその利用側を再生成する。ApplicationManager の対象オブジェクトを指定した再生成で、713件目までに Diligent と OpenUSD のビルド／生成コマンドはともに0件だった。この初回の再生成は、通常のソース編集後の増分計測には含めない。

次の検証では、公開宣言が標準ヘッダーを直接使わない TestProjectManager から標準ヘッダーの一括 include を除いた。ActiveContextService のレイヤー型は実装で使うため、`Artifact.Layer.Abstract` の import を実装に移した。公開宣言を維持したまま、通常の BMI 生成設定で両モジュールと ApplicationManager を再コンパイルする。

通常の BMI 生成設定に戻した検証では、TestProjectManager と ActiveContextService の公開インターフェースをコンパイルできた。ApplicationManager は次の `import Artifact.Layers.Selection.Manager` まで進んだ後、同じソース位置上限で停止した。このビルドの Diligent と OpenUSD のビルド／生成コマンドはともに0件だった。

ActiveContextService の単一実装も同じ上限に達したため、既存モジュールの実装を再生・レイヤー時間編集・レイヤー分割の3ファイルに分けた。公開スロットと wobject の実体定義は維持した。CMake 4.5.1 / ClangCL の既存ツリーで3オブジェクトすべてを生成し、無変更の再実行は `no work to do`。モジュールマップの BMI 参照は順に130件、128件、141件。ApplicationManager の公開インターフェースは依然として別の検証対象となる。

ApplicationManager の Ninja モジュールマップには161件の BMI 参照がある。各 import 先のモジュールマップと照合すると、Project.Manager と Service.Project はそれぞれ自分自身を含め139件を参照し、ActiveContext は125件を参照する。ソース順で先に現れる import と重複を除くと、ActiveContext が追加するのは自身の BMI 1件。診断位置だけで依存の大きさを判断せず、多くの経路から参照される Project・Composition の公開インターフェースを優先して調べる。この件数はソース位置の消費量とは別の指標として扱う。

ApplicationManager のオブジェクト単体を指定したビルドでもエフェクトの各静的ターゲットが先に生成される。ArtifactAppRuntime 内には、エフェクト登録を行う ArtifactEffectService.cpp に加えて、レイヤー・コンポジション・インスペクター・描画コントローラーの実装にも個別エフェクトの直接 import がある。コンパイル依存を分離するには、各 import が実装で使われるかを確認し、実際に必要な登録や型の利用箇所を絞ってからターゲット境界を調整する。

LayerSelectionManager と GlobalEffectManager の公開インターフェースから未使用の一括 include を除き、両オブジェクトの生成を確認した。ApplicationManager は引き続きソース位置上限に達する。

AbstractLayer の10実装から使われていない個別エフェクト import を除いた。ClonerGenerator を型として使う実装では import を維持した。`:Impl` パーティションからは未使用の描画補助、イベント、プロパティシリアライズ、式評価の import と、使われていない Qt・標準ヘッダーも除いた。ClangCL で `Artifact.Layer.Abstract-Impl.pcm` とオブジェクトを生成できた。利用側の Transform 実装は別のソース位置上限に達しており、残りの実装のコンパイルは未確認。

続けて `:Impl` の未使用の Composition・サムネイル・ROI・エフェクト実装・物理ブリッジへの依存を除いた。生成された `:Impl` の BMI 参照は146件から120件に、PCM は102,232,656バイトから92,287,256バイトに減った。Transform 実装の未使用のヘッダーと import も外すと、同じ ClangCL ツリーでコンパイルが通った。無変更の再実行は `no work to do`。実装ファイルの更新時刻だけを進めた実行では、スキャン1件、dyndep 生成1件、オブジェクトの再コンパイル1件で、外部依存の再コンパイルは0件だった。

ProjectService で既存のイベント購読コールバックから内部処理へ渡す引数を CompositionID に絞り、公開インターフェースからイベント型への依存を外した。ProjectService と ProjectManager は ID を定義する `Utils.Id` を直接 import し、両公開インターフェースを ClangCL でコンパイルできた。ApplicationManager の BMI 参照は161件から159件に減り、ソース位置上限に達する箇所は `import Artifact.Tool.Manager` まで進んだ。

ProjectImporter・ProjectExporter・ToolManager から未使用のヘッダーを外し、各インターフェースをコンパイルした。ApplicationManager は `import Artifact.Tool.MotionSketchTool` まで進んだ。ProjectService の実装ではレンダーキュー処理とセッション記録を専用ソースに移し、そのオブジェクトは生成と無変更再実行に成功した。残る ProjectService の実装は RevisionService の import でソース位置上限に達し、統合リンクは未確認。

RevisionService の ProjectManager import は公開宣言で使っていなかったため実装に移した。ClangCL で RevisionService インターフェースの生成を確認した。RevisionService の実装には Render.Queue.Service で同じ上限が再現し、ProjectService 本体も引き続き上限に達する。MotionSketchTool・PuppetTool・BrushTool・CompositionManager の公開側から未使用ヘッダーを除いた状態で4インターフェースをコンパイルできた。BrushTool の `BrushStroke` を所有する Paint モジュールは引き続き必要で、ApplicationManager の失敗位置は MotionSketchTool の import のまま。

RevisionService のリカバリーポイント記録を専用の実装ファイルへ移し、Render.Queue.Service と SessionLedger の import をそこで扱うようにした。既存の ClangCL ツリーで本体と記録処理の両方をコンパイルできた。それぞれのモジュールマップは BMI 参照140件と23件。ApplicationManager と ProjectService 本体、および統合リンクは引き続き未検証。

ProjectService のプロジェクト診断・検証・オーディオスクラブ診断を専用の実装ファイルへ移した。そのオブジェクトを ClangCL で生成できた。キュー処理分離と診断分離の前に197件あった本体の BMI 参照は189件になった。本体は RevisionService の import で引き続きソース位置上限に達する。

### Core-only 実装のターゲット分離（2026-12-02）

`ArtifactAbstractLayerModulation.cpp` と `ArtifactSessionState.cpp` は、Artifact の公開 module を使わず ArtifactCore の module だけを import していた。両方を `ArtifactAppCoreSupport` static target に移し、ArtifactAppRuntime の全リンク依存をコンパイル時に要求しないようにした。レイヤー生成設定の実装は `Artifact.Layer.Abstract` でなく `Artifact.Layer.Type` を直接 import する。

既存 `x64-Debug-Agent` MSVC / Ninja ツリーで CMake 再生成後に新 target をビルドし、2 オブジェクトと static library を生成した。module map は modulation helper の4件、session state の1件の ArtifactCore IFC のみを参照し、`Artifact.exe` の link graph に新 static library が入ることを確認した。無変更の再実行は `ninja: no work to do.`。同ツリーの ArtifactAppRuntime DDI では `Artifact.Layer.Abstract` への直接参照が294オブジェクト、`Artifact.Composition.Abstract` が213オブジェクト。Artifact 実行ファイルの最終リンクは未検証。

`Artifact.Project.Health` の公開宣言は Composition の型を使わないため、公開インターフェースから `Artifact.Composition.Abstract` の import を外した。実装側は検査処理で Composition を使うため import を維持した。MSVC / Ninja で対象 IFC のコンパイルが成功し、更新された module map は `Artifact.Project` と `Utils.Id` のみを参照する。今回の実行では対象 IFC のほかに86個のターゲット別 CXX.dd と AppMain.cpp の依存スキャンも生成された。これは更新途中の共有ビルドツリーの再スキャンを含むため、通常のソース編集後の増分計測とは分けて扱う。

`Artifact.Widgets.TransformGizmo` の公開宣言も Composition 型を使わないため、直接 import を外した。MSVC / Ninja で対象 IFC を生成でき、module map から直接の `Artifact.Composition.Abstract` 参照が消えた。無変更の再実行は `ninja: no work to do.`。

`Artifact.Timeline.KeyframeModel` の公開 API が使う ID は `Utils.Id`、プロパティグループは `Property.Group` の所有だったため、公開インターフェースから `Artifact.Service.Project`、`Artifact.Composition.Abstract`、`Artifact.Layer.Abstract` の直接 import を外し、`Property.Group` を明示した。MSVC / Ninja で IFC 生成と無変更再実行を確認した。module map から3つの Artifact モジュール参照が消えた。実装ファイル側の Project・Layer import は処理で使うため維持した。

`Artifact.Audio.Mixer` は `LayerID` のためだけに `Artifact.Layer.Abstract` を import していた。`Artifact.Layer.SpatialAudio` は基底の `Artifact.Layer.Audio` を import 済みで、公開宣言から Abstract の名前を直接使っていなかった。`Artifact.Project.Statistics` も公開宣言で Layer 型を使わないため、3つの公開インターフェースから `Artifact.Layer.Abstract` の直接 import を外した。各 IFC の MSVC / Ninja コンパイルと無変更再実行が成功した。ArtifactAppRuntime の現在の DDI では `Artifact.Layer.Abstract` の直接参照が294から290に、`Artifact.Composition.Abstract` が213から210に減った。これは直接参照行の数であり、推移的な依存数ではない。

`ProjectFilterProxyModel.cpp` とプレビュー描画3ファイル (`ArtifactPreviewOtherLayers.cpp`、`ArtifactPreviewRasterLayers.cpp`、`ArtifactPreviewSolidLayers.cpp`) は Composition Abstract の型・APIを使っていなかったため、不要な import を除いた。MSVC / Ninja で4オブジェクトを生成でき、各オブジェクトの module map から `Artifact.Composition.Abstract` が外れた。最初のビルドでは依存グラフ再収束に伴い `ArtifactProjectService.ixx` も再生成されたが、直後の同一ターゲット再実行は `ninja: no work to do.` だった。

`ArtifactCompositionRenderWidget.ixx` は Renderer の型・APIを使っておらず、`Color.Float` など必要な依存を個別 import 済みだったため、未使用の `Artifact.Render.IRenderer` import を除いた。MSVC / Ninja で IFC を生成でき、module map の直接参照3件から Renderer が外れた。無変更の再実行は `ninja: no work to do.`。

`ArtifactMaterialContainerLayer.cpp` と `ArtifactPreviewVideoLayer.cpp` は Composition Abstract の型・APIを直接使わず、`ArtifactPerformanceHUD.cpp`、`ArtifactSolidImageLayerPersistence.cpp`、`ArtifactSolidImageLayerRender.cpp` も Layer Abstract を直接使っていなかったため、5実装から不要な import を外した。MSVC / Ninja で対象オブジェクトを生成でき、各オブジェクトの module map から該当する直接参照が消えた。無変更の再実行は `ninja: no work to do.`。

`ArtifactProjectStatistics.ixx` の公開宣言は Effect 型を使わないため、`Artifact.Effect.Abstract` import を外した。MSVC / Ninja で IFC を生成でき、module map の直接参照5件に Effect Abstract が含まれないことと、無変更再実行の `ninja: no work to do.` を確認した。

### MSVC / D3D12 統合ビルド（2026-12-02）

既存 `x64-Debug-Agent` MSVC / Ninja ツリーで `Artifact` を統合ビルドした。CMake の再生成後にアプリ側の依存が収束し、最初の Ninja 計画は462 actionだった。途中、`Artifact.Audio.Mixer` の公開 IFC から `Artifact.Layer.Abstract` を外した結果、実装が推移 import の可視性に依存していることが分かった。layer API を呼び出す `ArtifactAudioMixer.cpp` に同 import を直接追加し、残り317 actionを完了した。Diligent と OpenUSD の再コンパイルは発生しなかった。

最初の最終リンクは、`manifest.rc` がある一方でシェルの `PATH` に `rc.exe` がなく失敗した。CMake が検出した Windows SDK の `x64` bin をその実行時だけ `PATH` に加えてリンクと runtime 配置が成功し、ソースと CMake 設定は変更していない。同じターゲットの直後の再実行は `ninja: no work to do.`。ClangCL ツリーは初回ビルドに4,922 actionを要し、そのうち Diligent 内 SPIRV-Tools が先行したため23 compile 後に中断した。ClangCL の統合リンクは未確認である。

### ArtifactAppRuntime の条件付き定義をソース単位へ限定（2026-12-02）

テスト用 Render Queue hook は `ArtifactRenderQueueService.cpp` だけで使用し、Agility SDK のエントリーポイント定義は `AppMain.cpp` だけで使用する。コマンドパレット定義も `ArtifactMainWindow.ixx` と `ArtifactMainWindow.cpp` に限られるため、3つを `ArtifactAppRuntime`／`Artifact` のターゲット全体から対応するソース単位の `COMPILE_DEFINITIONS` に移した。既存 `x64-Debug-Agent` の CMake 再生成後に生成コマンドを照合し、テスト hook は Render Queue のみ、無関係な `AIClient.cpp` には付かないことを確認した。現在の構成では Agility SDK と Command Palette が無効なため、それらを有効にしたコンパイルは未確認。

完全な構成とリンクは未確認。最初の `Artifact` 要求は実行中の `Artifact.exe` がロックされ `LNK1168` で終了した。続く Render Queue オブジェクトの単独要求も、依存ターゲットを含む4,621 action の計画になり、Diligent の再コンパイル開始後に中断した。これは通常のソース変更の差分ビルド計測とは分けて扱う。MSVC の include 出力も日本語で Ninja の英語 `msvc_deps_prefix` と一致しなかったため、次回ビルド前に `VSLANG` の反映を再確認する。

### ArtifactApplicationManager の公開 import を削減（2026-12-02）

`ArtifactApplicationManager.ixx` は、公開 getter のポインター戻り値型を解決するためだけに11モジュールを import していた。型名を global module fragment の前方宣言に置き換え、インターフェースから11 import を除いた。`Artifact.Application.Manager` を直接 import する利用ファイルを静的走査し、呼び出す getter の所有モジュールを個別に import 済みであることを確認した。利用側の未使用モジュール依存を増やさない変更である。BMI 参照数とコンパイル時間の差は未計測。

この module interface の MSVC / ClangCL コンパイルは未確認。既存 MSVC Ninja グラフでは、この source の依存スキャン出力が `ArtifactAppRuntime` 全体の CXX dyndep 生成と target-order 依存につながっており、単一 source だけの通常ビルドでは検証できなかった。全体ビルドの再実行は、実行中アプリのロックと大規模な依存再生成を解消してから行う。
