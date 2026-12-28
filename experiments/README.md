# 画像処理研究の移行先

2026-12-28 に画像処理研究と画像評価用の review_harness を独立リポジトリ `ImageProcessingLab` に移した。[GitHub の研究一覧](https://github.com/lagmajin/ImageProcessingLab#readme) を参照。過去の文書にある対象 Lab の `experiments/<Lab>/` は移行先でも同じ相対パスを使う。

製品への採用、ルート CMake に組み込まれた FogHdrLab と NeuralIrradianceLab、ビューポート操作の評価は ArtifactStudio に残す。
