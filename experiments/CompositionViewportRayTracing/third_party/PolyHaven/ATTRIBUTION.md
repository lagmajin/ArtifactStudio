# Poly Haven PBR Model Fixtures

**最終更新:** 2026-12-06

These original 1K glTF assets and the files they reference are included as inputs to the
Composition Viewport ray-tracing acceptance fixture. Poly Haven lists both assets under
CC0. The records below preserve author and source provenance; exact downloaded URLs,
upstream MD5 values, and local SHA-256 hashes are in [`asset_manifest.json`](asset_manifest.json).

| Asset | Author | Poly Haven source | Listed dimensions / triangles | Maps used by the fixture |
| --- | --- | --- | --- | --- |
| Mid Century Lounge Chair | Kuutti Siitonen | [Asset page](https://polyhaven.com/a/mid_century_lounge_chair) | 1.2 m wide / about 6K tris | Base color, ambient-roughness-metal, normal |
| Portable Generator | James Ray Cock | [Asset page](https://polyhaven.com/a/portable_generator) | 0.8 m wide / about 26K tris | Base color, ambient-roughness-metal, normal |

Poly Haven's [license information](https://polyhaven.com/license) and [FAQ](https://docs.polyhaven.com/ja/faq)
state that its assets are released under CC0. The test keeps the source glTF and referenced
texture files unmodified. Re-download the pinned 1K packages with:

```powershell
python experiments/CompositionViewportRayTracing/third_party/PolyHaven/download_assets.py
```

Portable Generator also declares `KHR_materials_transmission` and
`KHR_materials_specular`. The acceptance fixture checks the core glTF metallic-roughness
inputs and does not treat those extra extensions as supported-rendering coverage.
