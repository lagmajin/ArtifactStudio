# Artifact Suite テストガイド

**最終更新:** 2026-12-06

## テストの実行方法

`x64-Debug-Tests` preset は `x64-Debug-Agent` と同じ build tree（同じ generator / toolchain / compiler / configuration）を使い、`ARTIFACT_BUILD_TESTS=ON` だけを追加します。既存の library / module artifact はそのまま再利用されます。

```bash
# Configure the shared repository build tree with tests enabled
cmake --preset x64-Debug-Tests

# Build only the requested test target
cmake --build --preset x64-Debug-Tests --target <TestTarget>

# Run only the requested test
ctest --preset x64-Debug-Tests -R "^<TestName>$"

# Filter by label
ctest --preset x64-Debug-Tests -L contract
```

`ctest --preset x64-Debug-Tests` は失敗したテストの出力を表示し、結果を `out/test-results/x64-Debug-Tests/results.xml`（JUnit XML）へ書き出します。テストが1件も登録されていない build tree では `noTestsAction: error` により明示的に失敗します。

ルートのテスト target はアプリ本体と同じ CMake build tree に登録し、既存の production library target をリンクします。テストごとに別の `build` directory を作ると、共通 library・module・package の生成物を再利用できません。generator、toolchain、compiler、configuration が異なる場合は互換な生成物を共有できないため、preset ごとの build tree を維持してください。

## テストの追加方法

1. 対応するサブディレクトリ（ArtifactCore, Artifact, ArtifactWidgets）にテストファイルを作成
2. そのディレクトリの CMakeLists.txt にテストを追加

新しい suite もルート CMake target として登録し、上記の共有 build tree を使います。独立 `project()` は reduced module closure などの理由がある場合だけにし、必要な場合は suite をまとめて `out/standalone-build/<preset名>/<suite名>` に構成します。

例:
```cmake
artifact_add_test(MyComponentTest
    SOURCES
        MyComponentTest.cpp
    LIBS
        MyComponentLib
    LABELS "core;cpu;contract"
    TIMEOUT 60
    ENVIRONMENT "QT_QPA_PLATFORM=offscreen"
    RUN_SERIAL
)
```

`artifact_add_test()` は `SOURCES` / `LIBS` に加えて `LABELS` / `TIMEOUT` / `ENVIRONMENT` / `RUN_SERIAL` / `DISCOVER_CASES` を受け取ります。Windows では `$<TARGET_RUNTIME_DLLs>` を実行ファイル隣へコピーし、`PATH` の先頭にそのディレクトリを追加します。`QApplication` を `QT_QPA_PLATFORM=offscreen` で動かすテスト向けには、Qt の offscreen プラグインディレクトリを `QT_QPA_PLATFORM_PLUGIN_PATH` に設定するため、プラグインを手動配置する必要はありません。`ENVIRONMENT` に `VAR=VALUE` を複数並べると CTest の環境変数として登録されます。

`GTEST_SKIP()` でスキップしたテストは CTest 上で `Skipped` と表示されます（helper が `SKIP_REGULAR_EXPRESSION "\\[  SKIPPED \\]"` を設定）。スキップを「成功」と取り違えないよう、CI では `Skipped` 件数を確認してください。

`DISCOVER_CASES` を付けると `TEST()` / `TEST_F()` ごとに CTest エントリが作られ、`ctest --preset x64-Debug-Tests -R "MyComponentTest.MySuite.MyCase"` のようにケース単体で実行できます。

```cmake
artifact_add_test(MyComponentTest
    SOURCES MyComponentTest.cpp
    LIBS MyComponentLib
    LABELS "core;cpu;contract"
    DISCOVER_CASES
)
```

注意点:
- ケース単位登録では CTest 名が `MyComponentTest.MySuite.MyCase` になるため、登録後に `set_tests_properties(MyComponentTest ...)` を呼んでも効きません。ラベル・タイムアウト・環境変数は `artifact_add_test()` の引数で渡してください。
- discovery はビルド後に実行ファイルを `--gtest_list_tests` で起動します。ビルド時実行を避けたい場合は `DISCOVER_CASES` を使わず、実行ファイル単位の登録のままにしてください。
- discovery 経路のプロパティは生成スクリプト経由で再生されるため、`$<TARGET_FILE_DIR:...>` のようなターゲット依存の生成式は評価されません。パスを渡す場合は configure 時に確定した値を使ってください。

## ArtifactCore standalone suites

`tests/ArtifactCore` には、フルの ArtifactCore ライブラリをリンクせず、必要な C++ module closure を各 suite が定義する standalone project があります。複数 suite をまとめて実行するときは、共通の Core / Container module artifact を同じ build tree で共有する親 project を使ってください。

```powershell
$env:VSLANG = '1033'
$repoRoot = (Get-Location).Path
cmake -S tests/ArtifactCore/StandaloneSuite -B out/standalone-build/x64-Debug-Agent/ArtifactCoreStandaloneSuite `
  -G Ninja -DCMAKE_BUILD_TYPE=Debug `
  "-DCMAKE_TOOLCHAIN_FILE=$repoRoot/cmake/toolchain-msvc-v143.cmake" `
  -DVCPKG_TARGET_TRIPLET=x64-windows -DVCPKG_MANIFEST_MODE=OFF
cmake --build out/standalone-build/x64-Debug-Agent/ArtifactCoreStandaloneSuite --config Debug --parallel 4
ctest --test-dir out/standalone-build/x64-Debug-Agent/ArtifactCoreStandaloneSuite -C Debug --output-on-failure
```

この suite はフルの `ArtifactCore` target とは異なる reduced module closure を検査するため、ルート build tree の object / IFC は共有しません。独立 configure が必要な例外として、共通 module/helper の生成物を suite 内で共有し、全152 test source を feature 単位の13 executable / CTest entry にまとめます。同じ feature 内の GoogleTest cases は同一プロセスで実行されます。各 feature の個別 configure は一時的な調査に限り、通常の継続利用では suite 全体を一つの build tree で構成してください。個別 suite では `tests/ArtifactCore/CoreValueStandalone`、`CoreUtilityStandalone`、`ColorSpaceStandalone`、`FrameRateStandaloneSuite`、`GeometryStandaloneSuite`、`RawImageStandalone`、`DataStandalone`、`AudioStandalone`、`AssetDatabaseStandalone`、`AssetMetaFileStandalone`、`AssetFingerprintStandalone`、`AssetSequenceStandalone`、`DiagnosticEngineStandalone`、`OpenExrStandalone` を対象にできます。

## Build tree sharing audit

Many standalone CMake projects remain under `tests/`. The 13 ArtifactCore feature suites share one standalone build tree. Static comparison found 20 test source files that were unique to individual standalone projects and can use production module targets; those tests now run from the root test build tree, with compatible cases added to existing feature executables. Contracts already present in either the root test graph or the combined suite remain there. The Mesh Shader LOD and Pyro Volume projects retain separate focused paths because they exercise optional GPU support and a reduced simulation closure, respectively.

The separate `tests/ImageEffects` harness duplicated Artifact production targets in another build tree. Its 52 previously unregistered test sources now use two feature executables in the root test graph; the old standalone entry point reports the root configure/build command instead of rebuilding Artifact.

The CPU Mesh Shader LOD and Animation Dynamics tests now link the production `ArtifactCore` target in the root test graph; the optional Vulkan Mesh Shader LOD acceptance test remains a separate GPU target. Pyro Volume retains a reduced simulation closure for focused investigation. Other standalone CMake projects duplicate tests already represented in the root graph or the combined suite. Keep their individual configure path for focused reduced-closure investigation only; use the root preset or the combined suite for routine work. Before consolidating more projects, compare test source files, module target names, package requirements, source-level compiler options, and runtime isolation. A raw `add_subdirectory()` sweep would recreate duplicate targets and could make one source compile with conflicting module references. Do not use per-test build trees as the routine path.

## PBR / Ray Tracing acceptance test

`tests/ArtifactCore/RayTracingAcceptanceTest.cpp` はアプリ本体を起動しない独立 executable `ArtifactCoreRayTracingAcceptanceTest` として動きます。既存の `ArtifactCore` と Diligent Vulkan backend をリンクするため、別途 Diligent や ArtifactCore の複製ビルドは不要です。GPU は Vulkan ray tracing 対応が必要です。

既存の configure 済み build tree を使い、対象だけを増分ビルドして実行します。

```powershell
# build は普段使っている configure 済み build directory
cmake --build --preset x64-Debug-Agent --target ArtifactCoreRayTracingAcceptanceTest
ctest --test-dir out/build/x64-Debug-Agent -C Debug -R "^ArtifactCoreRayTracingAcceptanceTest$" --output-on-failure
```

その build tree で初めてこの suite を有効にする場合だけ、同じ build directory を再configureし、既存の generator・toolchain・vcpkg 設定を維持したまま `-DARTIFACT_ENABLE_RAY_TRACING_TEST=ON` を追加します。新しい build tree を作ると既存ライブラリの再利用ができない場合があるため、まず `CMakeCache.txt` がある既存 tree を確認してください。configure後も上記の個別 target と CTest filter を使えば、他の suite やアプリ全体のビルド・実行を避けられます。

`ArtifactCompositionViewportRayTracingIntegrationTest` はproduction
`ArtifactAppRuntime` とComposition controllerを使い、Ray Traced shading modeから
Perspective / Orthographic viewportへ出力が届くことを確認します。Core受入れテストと同じ
`ARTIFACT_ENABLE_RAY_TRACING_TEST=ON` configureでtargetが追加され、Windowsでは非表示のnative Qt host、
他platformではQt offscreen platformとVulkan backendをCTest環境に設定します。既存の共有build tree上で対象だけを実行します。

```powershell
cmake --build --preset x64-Debug-Agent --target ArtifactCompositionViewportRayTracingIntegrationTest
ctest --test-dir out/build/x64-Debug-Agent -C Debug -R "^ArtifactCompositionViewportRayTracingIntegrationTest$" --output-on-failure
```

このsuiteはeditorを起動せず、desktop captureも行いません。WindowsではDiligentのswapchainが
必要とするnative surfaceのためWindows QPAを使い、`WA_DontShowOnScreen` でhostを画面へ表示しません。
他platformではQt offscreen QPAを使います。テスト/build/CMakeの実行許可は、このsuiteの追加とは
別に必要です。

受入れfixtureには合成trefoil knotのUV/normal付き高密度OBJ、テクスチャ3枚、synthetic Radiance HDRI、
clearcoat／anisotropic／sheen material、およびarea／spot／point lightを含みます。入力の再生成と
hashは `experiments/CompositionViewportRayTracing/` のgeneratorとfixture manifestを参照してください。

## 現在のテスト

- ArtifactCore
  - UtilsTest: Levenshtein 距離計算と文字列/パス変換のテスト
