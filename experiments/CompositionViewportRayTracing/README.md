# Composition Viewport Ray Tracing

**最終更新:** 2026-12-06

## 目的

Production `CompositionRenderController` の Shading mode から、既存の
`ArtifactCore::IRayTracingManager` を使ってPBRモデルをレイトレースし、出力を
Composition VPの最終表示へ渡す。専用受入れtargetは既存のproduction runtimeを
リンクし、Windowsでは非表示のnative Qt host、他platformではQt offscreen platformで実行する。独立した複製CMake projectや
アプリのデスクトップ起動は使わない。

## 固定条件

- Input models: 9,216-triangle smooth trefoil knot, icosphere comparison sample, a procedural torus, the Khronos Avocado, the Khronos Metal-Roughness Spheres sample, Poly Haven's Mid Century Lounge Chair (about 6K triangles), and Portable Generator (about 26K triangles).
- PBR materials: copper trefoil with base-color, metallic-roughness, and tangent-normal maps; metallic / roughness / clearcoat / anisotropy factors; ceramic clearcoat sphere; brushed anisotropic gold torus; Avocado with three embedded PBR maps; Khronos metal/roughness spheres (501,776 source triangles, reduced to 25,088 for this viewport fixture); and two Poly Haven glTF assets with base-color, ARM, and normal maps.
- The seven model centers are spread across three rows around the composition center. Chair and generator occupy opposite sides of the middle row; their depth offsets also keep them separated in the Right perspective view. A fixed 0.62 viewport zoom keeps the complete sample arrangement in view.
- Lighting: deterministic Radiance HDR studio softboxes as IBL, plus a warm rectangular area key, cool spot rim, and blue point fill. The environment panorama is lighting-only; the viewport background remains independent.
- Composition / hidden host size: 640 × 480 logical pixels。画像はGPU描画結果のreadbackで取得し、desktop captureは行わない。
- カメラ: 同じシーンをPerspectiveとFront Orthographicで評価
- 実行環境: Vulkan RT対応GPU。Windowsはnative Diligent surfaceを作るためWindows QPAを使い、
  `WA_DontShowOnScreen` でhostを画面へ表示しない。他platformはQt offscreen QPAを使う。

## 受入れ条件

1. Composition controllerのRay Traced modeが1 frameにつきフルviewport dispatchを行う。
2. TLASのactive instance数が可視・対応モデル数と一致する（このシーンでは7）。
3. PerspectiveとOrthographicの双方で有限値を含むシーン画像を出す。
4. Composition VPのcompleted-frame readbackがRT output textureのreadbackと一致する。
5. HDRI／Area／Spot／Point lightsを有効にした画像と全照明0の画像で十分な画素差を確認する。
6. 2D、透明、マスク、modifier、layer effectを含む構成ではraster previewへfallbackする。
7. editor UI操作、desktop capture、フレーム中GPU readbackを評価経路に含めない。

## Capture / profiling

受入れtargetは比較画像をbuild tree内の`rt-captures/CompositionViewportRayTracing/`へ保存し、repoのcaptureへ保存しない。
手動で採用する最終証跡が必要になった段階でのみ、対象、GPU/backend、解像度、取得日、
出所、hashをmanifestへ記録し、`captures/` 内の選んだファイルだけを個別追跡する。
性能評価はRT mode有効時のGPU frame timeとTLAS build回数を記録し、raster baselineと
比較する。テストまたはcaptureの実行は別途明示許可後に行う。

## Fixture provenance

`fixtures/` は `generate_fixtures.py` で生成したライセンス制約のない合成入力だけを含む。
Trefoil OBJは192×24頂点リング（4,608 vertices / 9,216 triangles）、Radiance HDRIは256×128。
Base color、metallic-roughness、normal mapは各256×256で、再生成後のSHA-256は
`fixtures/fixture_manifest.json` に記録する。

## Third-party PBR models

`third_party/Khronos/` contains the original, unmodified GLB files used by the hidden
production-viewport acceptance fixtures. The Avocado fixture loads the GLB directly through
`MeshImporter`; its embedded PBR images are extracted to an importer-lifetime temporary
directory. Metal-Rough Spheres remains a generated OBJ/MTL fixture to keep its 501,776
source triangles bounded to 25,088 triangles in the viewport test. The converter applies
GLB scene transforms and uses meshoptimizer with border locking and 0.01 target error. The
source, license, credit, source hashes, and generated-file hashes are recorded in
[`ATTRIBUTION.md`](third_party/Khronos/ATTRIBUTION.md) and
[`asset_manifest.json`](third_party/Khronos/asset_manifest.json).

`third_party/PolyHaven/` contains the 1K glTF packages for the Mid Century Lounge Chair
and Portable Generator. The checked-in `download_assets.py` fetches each model and its
referenced files from Poly Haven, validates the API MD5 values, and records SHA-256 hashes
in `asset_manifest.json`. Poly Haven publishes both models as CC0; author and source links
are recorded in [`ATTRIBUTION.md`](third_party/PolyHaven/ATTRIBUTION.md). The acceptance
test verifies the models' core base-color, metallic-roughness, and normal texture inputs.
Portable Generator also declares glTF transmission and specular extensions; this fixture
does not claim those extensions are evaluated by the current renderer.

The converter uses only the Python standard library plus the `meshoptimizer` DLL from a
configured Artifact build. Regenerate the importable files with:

```powershell
python experiments/CompositionViewportRayTracing/third_party/Khronos/convert_glb_to_obj.py `
  --meshoptimizer-dll <path-to-meshoptimizer.dll> --target-index-ratio 0.05
```
