**最終更新:** 2026-12-13

# シェーダー・ホットリロード（Phase 1: コンピュートシェーダ）

## 目的

開発中に HLSL を編集したら、アプリを再起動せずに `ComputeExecutor` のコンピュートシェーダへ反映する。対象は ArtifactCore の `Graphics.Compute` モジュール（`Compute.ixx` / `Compute.cpp`）で、既存ファイル内のみに実装した（新規モジュールファイル・CMake 変更なし）。

既存の先行例は ArtifactScript のホットリロード（Core の `ArtifactScriptHotReload` + Composition の `QFileSystemWatcher`）であり、本機構はその分割（Core=レジストリと再コンパイル、Artifact 側=ファイル監視）と同じ型に寄せた。

## 有効化方法（既定 off）

| 変数 | 意味 |
|---|---|
| `ARTIFACT_SHADER_HOT_RELOAD=1`（または `true`） | 機構を有効化する。起動時に一度だけ解決し、実行中は変えない |
| `ARTIFACT_SHADER_HOT_RELOAD_DIR=<path>` | オーバーライド先ディレクトリ。未指定なら exe 同階層の `shader-hot-reload/` |

未指定・無効時は従来動作と完全に同一になる（`ComputePipelineDesc::hotReloadFileName` を設定した executor も含め、ファイルは読まれない）。

`ArtifactStartup.json`（`Shader/HotReload` 等）への対応は Phase 1 では未接続。起動フラグ契約（[`STARTUP_FLAGS_CONTRACT_2026-09-29.md`](STARTUP_FLAGS_CONTRACT_2026-09-29.md)）の「起動時1回だけ読む」規約に沿って env で解決する。

## 仕組み

1. **オプトイン**: 各 executor の構築側が `ComputePipelineDesc::hotReloadFileName`（例: `"LUT3DApply.hlsl"`）を設定する。null の executor は一切対象外。
2. **起動時オーバーライド**: `build()` は有効時、`<DIR>/<hotReloadFileName>` が存在すれば埋め込みソースの代わりにそれでコンパイルし、内容ハッシュ（SHA-256）をレジストリに記録する。
3. **ファイル監視**: Artifact 側の `ShaderManager`（`Artifact/src/Render/ShaderManager.cpp`）が `QFileSystemWatcher` を所有する。監視対象はホットリロードディレクトリとレジストリ登録ファイルで、変更のたびに全量再構築する（置換保存でパスが落ちる問題への対策。Composition のスクリプト監視と同型）。
4. **再コンパイルと保留**: 変更検知で Core の `reloadShaderFromFile()` がハッシュ差分のある executor だけを再コンパイルする。失敗時は古いパイプラインを保持し、成功時は「保留中」スロットに格納する。
5. **境界スワップ**: 保留中パイプラインは、レンダースレッド側の最初 の `set*()` / `dispatch()` / `createShaderResourceBinding()`（`applyPendingShaderReload()`）で現在のパイプラインと原子的に差し替わる。ウォッチャースレッドがフレーム途中でオブジェクトを差し替えることはない。未保留時は atomic load 1回のみがホットパスに増える。

## オーナー側の契約

- **動的リソースは毎回バインドし直すこと。** 差し替え後の SRB は新しいため、`apply()` 冒頭で `setBuffer` / `setTextureView` 等を呼ぶ既存パターン（Duotone / LUT3D / LayerBlend 等）の executor がそのまま対応する。
- **静的変数へのバインドは自動再生される。** `set*()` で静的変数に当たったバインドは executor が記録（AddRef 保持）し、再ロード時に新しい PSO へ再生する。
- `desc.variables` 配列は executor 生存期間中、呼び出し側で保持されていることが前提（現行の `build()` 呼び出し側はすべて `static` 配列であり、従来から同種の前提）。

## Phase 1 のパイロット

- `LUT3DGPUComputer`（`ArtifactCore/src/Graphics/Compute/LUT3DComputer.cpp`、`desc.hotReloadFileName = "LUT3DApply.hlsl"`）。
- サンプル: `ArtifactCore/resources/shader-hot-reload/LUT3DApply.hlsl`（埋め込みソース `Shaders::LUT3D::LUT3DSource` の写し）。ビルド対象には含まれない。

## AI（外部プロセス）からの指示チャンネル

AI デスクトップアプリ等の外部ドライバが、ファイル経由で実行中アプリへホットリロードを指示できる。プロトコル処理は Core（`processShaderHotReloadCommands`）、駆動は `ShaderManager` の既存ウォッチャー（コマンドディレクトリも監視対象）が担当する。

- リクエスト: `<DIR>/commands/req-<id>.json` に JSON を書く（temp ファイル + rename で原子的に置くのが安全）。
- レスポンス: アプリが `res-<id>.json` を書き、リクエストを消費（削除）する。
- アクション: `status`（登録ファイル一覧等を返す）/ `reloadShader`（`file` 指定、相対は `<DIR>` 基準）/ `reloadAllShaders` / `rescanOfxPlugins`（アプリ層ハンドラ経由のOFX再スキャン。世代ガード付きで安全に再読込される）。
- 結果 JSON: `id` / `action` / `ok`、成功時は `file`・`reloaded`・`message`、失敗時は `error`。
- アプリ層アクション: Coreの処理は未知アクションを登録済みハンドラ（`setShaderHotReloadActionHandler`）へ委譲する。OFXホスト（Artifact側）が起動時に `rescanOfxPlugins` を登録する。VST3/CLAPの再スキャンはインスタンス状態の扱いの設計が要るため未対応。
- ドライバ用スクリプト: `tools/Invoke-ArtifactHotReload.ps1 -Action status|reloadShader|reloadAllShaders|rescanOfxPlugins [-File ...] -Dir <DIR>`（結果をポーリングして表示し、`ok` で終了コード 0/2、タイムアウトで 3 を返す）。

前提は通常のホットリロードと同一（アプリ側 `ARTIFACT_SHADER_HOT_RELOAD=1`）。書き込み権限がそのまま指示権限になるため、共有ディレクトリでの運用は想定しない（ローカル開発専用）。

## Phase 2: グラフィックス PSO（スプライトパイロット）

- 対象ファイル: `<DIR>/SpriteVS.hlsl` / `<DIR>/SpritePS.hlsl`。`ShaderManager::createShaders()` が起動時オーバーライドを解決し、ウォッチャー（ファイル/ディレクトリ変更）と `reloadSpriteShadersFromDisk()` が再コンパイルと DrawSprite PSO の再構築を行う。失敗時は旧 PSO を保持する。
- 伝播: `ShaderManager::pipelineGeneration()`（成功時に release で +1）を `DiligentImmediateSubmitter` が `submitImpl` 冒頭でポーリングし、変化時にスプライト系PSOを再クローンして TransformCB / g_sampler 等を再バインドする（新規シグナルなし、未変化時は atomic load 比較のみ）。スワップとゲッターは `spriteMutex_` で排他する。
- 横展開（同Phaseで実施）: スプライトシェーダを共有する SpriteTransform / MaskedSprite / GlyphQuad / ClonerSpriteTransform の各PSOも保存済み create-info を再利用して一括再構築する（全て成功時のみ差し替え）。GlyphQuadTransform は無関係なシェーダのみ使うため対象外。`PrimitiveRenderer3D` のギズモPSOコピーも `setPSOs` 時点の世代を保持し、flush境界で世代変化時に追従する。
- 太線/ギズモのファイル化（追加対応）: `ThickLineVS.hlsl` / `ThickLinePS.hlsl` / `GizmoVS.hlsl` をオーバーライド対象に追加し、Line / ThickLine / SolidTriangle / Gizmo3D / Gizmo3DTriangle の5PSOを一括再構築する（保存済みcreate-info再利用、全成功時のみ差し替え、`thickMutex_` で排他）。Submitterの世代更新対象にも線系3PSOを追加。サンプル3ファイルを `ArtifactCore/resources/shader-hot-reload/` に収録（埋め込みと一致を機械照合済み）。DotLineシェーダ（`DotLineVS.hlsl` / `DotLinePS.hlsl`、DrawDotLine PSO）も同型でファイル化済み。
- 残りPSO群のファイル化: SolidRect / SolidRectTransform / Gradient / Outline / Checkerboard / Grid / BatchSolidRect / BatchSolidRectAA / Skybox の9PSOと対応する14シェーダ（`SolidRectVS/PS.hlsl`、`SolidRectTransformVS.hlsl`、`GradientPS.hlsl`、`OutlineVS/PS.hlsl`、`CheckerboardPS.hlsl`、`GridPS.hlsl`、`BatchSolidRectVS/PS.hlsl`、`BatchSolidRectAAVS/AAPS.hlsl`、`SkyboxVS/PS.hlsl`）を一括再構築する `reloadRemainingGraphicsShaders` に集約。共有（retain）関係は差し替え時に参照を付け替える。Submitterの世代更新対象にSolid/Transform/Gradient/Outline/Checker/Grid/BatchAAを追加。注: `createSkyboxPSO` は現在呼び出し元が無くSkybox PSO自体は生成されない（死に経路）ため、Skyboxの再構築は将来の生成経路復活時に効く。

## Phase 3: ブレンドモード群＋コンピュータ横展開

- `LayerBlendPipeline` の全executorを登録: ブレンドモード別 `Blend_<Mode>.hlsl`（34モード、列挙順でファイル名解決）、`BlendCrossfade.hlsl` / `BlendLayerToFloat.hlsl` / `BlendBgraToStraight.hlsl` / `BlendClearRegion.hlsl` / `BlendChannelDisplay.hlsl` / `MatteTrack.hlsl`。各 `blend()` 等が毎回全リソースを再バインドする既存契約のため、保留中スワップがそのまま効く。
- 個別コンピュータ: `DuotoneApply.hlsl` / `HalftoneApply.hlsl` / `CurvesApply.hlsl` / `EchoBlendApply.hlsl` / `EdgeEchoSobel.hlsl` / `EdgeEchoWarp.hlsl` / `EdgeEchoComposite.hlsl` を登録（いずれも `apply()` 内で再バインドを確認）。サンプルは `Blend_Normal.hlsl` と `DuotoneApply.hlsl` を `ArtifactCore/resources/shader-hot-reload/` に収録（埋め込みソースと一致を機械照合済み）。

## 既知の制限・未対応

- **グラフィックス PSO の残り。** ShaderManager内の全PSOファミリ（スプライト系・太線/ギズモ系・DotLine・Solid/Outline/Gradient/Checker/Grid/Batch/Skybox）はファイル化済み。Skybox PSOのみ生成呼び出し元が無い（死に経路）ため実質未使用。
- **ブレンドモード executor 群は未登録。** `LayerBlendPipeline` は全モード共通名 `"Blend PSO"` で個別ソースを渡すため、ファイル名ベースの登録キーと衝突する。Phase 2 でモード別ファイル名（例: `Blend/Normal.hlsl`）を割り当てる。
- **登録タイミングの競合**: executor が ShaderManager の監視開始後に登録された場合、その登録を含む初回編集はディレクトリ変更ハンドラ側の全ファイル再試行（ハッシュ差分のみ再コンパイル）で拾う。最悪でも次の保存で反映される。
- **ShaderManager が作られない経路**（GPU 無効環境・テスト）ではウォッチャーは働かない。その環境ではコンパラブルなシェーダも無いため実害なし。
- PSO キャッシュ: 再コンパイルは `desc.psoCache` をそのまま使うため、ドライバ側キャッシュは内容ベースで安全に効く想定だが、実測は未実施。

## 検証状況（2026-12-13 時点）

- ビルド成功: `x64-Debug-Agent-Clang24SLOC` ツリーで `ArtifactCore` / `ArtifactRender`（ShaderManager.cpp 含む）をビルド。初期エラー3件（`qEnvironmentVariable` は `const char*` 版、`QDir::filePath` は非 static、`IRenderDevice` の宣言不足）は修正済み。
- 実行時検証成功: `tests/Artifact/PostProcessPassContractTest.cpp` の `Lut3dShaderHotReloadSwapsAndKeepsLastGood` を追加し、`ARTIFACT_SHADER_HOT_RELOAD=1` + `ARTIFACT_SHADER_HOT_RELOAD_DIR=<tmp>` で実行して合格。起動時オーバーライド（出力0.25倍）→埋め込みソースへリロードして復元→壊れた HLSL でリロード失敗時に旧パイプライン継続、の3段階を Vulkan ヘッドレスで確認した。無効時は同テストが SKIP される。
- 全件実行（同テスト実行体）: 26 passed / 2 failed。外部アクション拡張は `ShaderHotReloadCommandExternalActionDispatch`（登録ハンドラへのディスパッチ・クリア時の未知アクション化）で確認。OFX実体側の登録コード（静的初期化で `rescanOfxPlugins` を登録）は単体コンパイルで確認する（AppRuntime全体ビルドは既知のclang TU問題でブロック中）。失敗2件（`UploadedLutTransformsPixelsAndRejectsMissingTransform` のチャンネル0不一致、`LutRejectsMismatchedOutputDimensionsWithoutWriting` の戻り値）は本変更を全て退避した A/B でも同一に失敗する**既存の不具合**であり、本変更起因ではない。新規テストはチャンネル0を絶対値ではなく相対スケールで検証し、この既存不一致を踏まない形にした。
- 太線/ギズモ検証: `ThickLineGizmoShaderHotReloadRebuildsPipelines` を追加し、線描画ベースライン→`ThickLinePS.hlsl`（×0.25）書換え＋リロードで5PSOのポインタ変化と出力低下→壊れたHLSLで旧維持を確認して合格。同型で `DotLineShaderHotReloadRebuildsPipeline` も合格。
- 残りPSO群検証: `RemainingGraphicsShaderHotReloadRebuildsPipelines` を追加し、SolidRect描画（バッチAA経路）ベースライン→`BatchSolidRectAAPS.hlsl`（×0.25）書換え＋リロードで9PSOのポインタ変化（Skyboxは未生成のため条件付き）と出力低下→壊れたHLSLで旧維持を確認して合格。ホットリロード系7テストは無効時に全てSKIP。
- Phase 3検証: `BlendShaderHotReloadSwapsNormalModeOutput` を追加し、Normalブレンドのベースライン→`Blend_Normal.hlsl`（×0.25）書換え＋リロードで出力が0.25倍になること→壊れたHLSLで旧維持を確認して合格。検証過程で既存不具合を1件修正した: `ShaderManager::createShaders` が `solidRectTransformShaders_.PS` を上書きする際に旧シェーダ参照を解放せず漏らしており、デバイス参照がプロセス寿命で残って次回Vulkanデバイス作成が失敗していた（`Impl::destroy` の永続化経路でも同様に参照解放するよう修正）。
- コマンドチャンネル検証: `Lut3dShaderHotReloadCommandChannelDrivesReload` を追加し、`status` / `reloadShader` / 不正アクションの3応答と、コマンド経由のリロードで出力が復元されることを確認して合格。ドライバスクリプトはアプリ不在時にタイムアウト（終了コード3）とリクエストファイル生成までを確認。
- Phase 2検証: `SpriteShaderHotReloadRebuildsPipelineAndSubmitterRefreshes`（PostProcessテスト実行体、Vulkanヘッドレス）を追加し、(1) 埋め込みスプライト描画が白いこと、(2) `SpritePS.hlsl`（RGB×0.25）への書換え＋`reloadSpriteShadersFromDisk()`で世代増加とPSOポインタ変化、(3) `setPSOs` 再呼び出しなしで次回submitの出力が0.25倍になること（世代ポーリングによるSubmitter自動更新）、(4) 壊れたHLSLで失敗し旧PSO・世代・出力が維持されること、を全て確認して合格。無効時は3テストともSKIP。
- ビルド上の注意: `ArtifactClonerGpuRenderContractTest` ターゲットは `ArtifactAppRuntime` リンクのため、`ArtifactLayerEditorWidget.cpp` の clang SLoc アサーション（既知の無関係なツールチェーン問題）で現在ビルドできない。そのためPhase 2テストは `ArtifactRender` のみリンクする `ArtifactPostProcessPassContractTest` 側に置いた。
- 未検証: 実アプリ（Artifact.exe）での対話的編集→反映およびウォッチャー経由のコマンド駆動（配線は既存スクリプト監視と同型でコンパイル確認まで）、グラフィックス PSO の横展開、ブレンドモード群（Phase 3扱い）、PSO キャッシュ越しの効果測定。
