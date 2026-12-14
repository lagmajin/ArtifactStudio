# MILESTONE: Gaussian Splat生成（写真→PLY） (2026-12-11)

**最終更新:** 2026-12-11
**ステータス:** Not Started（設計のみ。Lab・表示上限スパイク・実装は未着手）
**関連:** `ArtifactCore/include/Graphics/GaussianSplat.ixx`、`Artifact/src/Layer/ArtifactGaussianSplatLayer.cpp`、`docs/technical/IMAGE_EFFECT_RND_EVALUATION_RULES.md`（画像R&Dの評価計画が先行必須）

## 1. 目的

複数枚の写真から3D Gaussian Splatを生成し、既存の `ArtifactGaussianSplatLayer` でそのまま編集・配置できる `.ply` を作る導線を成立させる。

## 2. 現状（2026-12-09 実コード照合で確定）

**消費側は完成している（生成側はゼロ）:**
- ローダ: `loadGaussianSplatPly`（`ArtifactCore/src/Graphics/GaussianSplat.cpp:157-353`）。必須14プロパティ（`x,y,z,f_dc_0..2,opacity,scale_0..2,rot_0..3`）、`f_rest_*`（SH第2バンド以上）は不要かつ無視される＝**DCのみ（SH degree 0）前提**。色は `0.5 + SH_C0 * f_dc`、opacityはsigmoid、scaleはexp、回転は `(w,x,y,z)`→正規化xyzw
- 描画: GPU billboardインスタンシング（`ArtifactGaussianSplatLayer.cpp:347-387`）。回転と異方性は未使用で、カメラ facing の等方quad。**上限 `kMaxBillboardInstances = 4096`**（`.ixx:46`）＋等間隔サブサンプリング、毎フレームCPUソート
- CPUフォールバック: 正射影XYラスタライザ（`:178-268`、上限25万点、カメラ非依存）
- PLY writerは `ArtifactCore` に存在しない。COLMAP/SfM/NeRF/gsplatへの参照は製品・Labsともに0件（`docs/ref/REFERENCE_REPOSITORIES.md` のnvpro-samples言及のみ）

**生成Labの前例:** DepthMapLab / MatteLab（ONNX、モデルpinning・hash・license記録、weightsはgit外）、NeuralIrradianceLab（PyTorch CUDA、隔離venv）。本mileはこの2系統の規律に倣う。

## 3. 前提決定（Phase 0：表示予算スパイク）

生成物が製品で見えなければLabの評価が歪むため、生成の前に表示側の予算を決める。

- 計測: 既存PLYサンプル（または合成PLY）でインスタンス数を変え、GPU billboard経路のフレーム時間とソートコストを実測（要ビルド許可。ホットパス規則に従い計測はコールドパス）
- 選択肢: (a) 生成時に点数を表示予算へ圧縮する（画質は落ちるが表示側無変更） (b) 表示上限を緩和しインスタンス構築を事前確保化する（renderer変更、設計レビュー対象） (c) 専用3DGSラスタライザ（大規模、後回し）
- 決定内容（生成点数目標・品質許容範囲）は本mileへ追記してからLabへ進む

## 4. Lab評価計画（experiments/GaussianSplatLab）

画像評価計画（`docs/technical/IMAGE_EFFECT_RND_EVALUATION_RULES.md`）を事前に固定する。

- **fixture**: カメラ軌道が既知の静物被写体写真セット（学習用＋holdout視点）。出典・ライセンス・hashをmanifestに記録。静的シーンのみ（動画フレーム連続撮影は対象外）
- **候補lane**: COLMAP系SfM（カメラ推定）＋3DGS trainer（`sh_degree=0` で学習し、現行ローダのDC-only契約に合わせる）。trainer/COLMAPの版・ライセンス同梱可否はLab開始時に確認し `MODELS.md` 相当へ記録（未確認のまま製品同梱しない）
- **指標**: holdout視点の再描画PSNR/SSIM（既存CPUラスタライザ経由の固定視点描画で比較）、生成点数、PLYサイズ、生成時間（SfM/trainer別）、現行ローダでの読込成功、座標系変換の検証結果
- **座標系**: SfM出力の慣習座標からレイヤー期待系への変換（軸対応・スケール・反転）をmanifestに固定し、変換後に既知の対象位置が一致することをfixtureで検証する
- **gate**: rd0実測後に閾値を固定（他の画像Labと同型）。gate未設定の間は製品採用の根拠にしない

## 5. フェーズ計画

| Phase | 内容 | 対象 |
|---|---|---|
| P0 | 表示予算スパイク（§3）とLab評価計画の固定 | 計測はビルド許可後。計画文書は `experiments/GaussianSplatLab/EVALUATION_PLAN.md` |
| P1 | 生成Lab: COLMAP＋trainerを外部実行しDC-only PLYを生成。既存ローダ/CPUラスタライザで検証、gate判定 | `experiments/GaussianSplatLab/`（製品コード無変更） |
| P2 | 表示側の前提作業（P0決定に従う）: 圧縮で足りる場合は生成側のみ、表示上限緩和の場合はrenderer変更（設計レビュー必須、ホットパス規則の対象） | `ArtifactGaussianSplatLayer` 周辺 |
| P3 | 製品導線: 写真フォルダ選択→生成ジョブ→`.ply`配置→GaussianSplatレイヤー作成（1 Undo）。外部バイナリの配布形態（同梱/外部依存の明示/リモート実行の可否）はP1のライセンス確認結果で決める | Layer作成導線（既存 `handleCreateGaussianSplat` の隣） |

**範囲外:** SH第3バンドのデコード（ローダ拡張は別mile）、動画からの生成、背景の自動セグメンテーション（Single Image Layerization側）。

## 6. 受入条件（ビルド許可後に確認）

- Lab fixtureで holdout視点の再描画品質がgateを満たし、生成PLYが現行ローダで読み込める
- 座標変換がmanifest通りで、生成レイヤーが意図した位置・向きに表示される
- 製品導線では生成失敗時に診断（写真不足・SfM失敗等）を明示し、不完全なPLYを黙って配置しない
- 生成点数と表示上限の関係がP0決定通りであり、超過時は明示的に圧縮される（黙って間引かない）

## 7. リスクと未決事項

| # | 項目 | 対処 |
|---|---|---|
| R1 | COLMAP/trainerのライセンス・配布形態が未確認 | P1開始時に確認して記録。確認できない場合はLab止まりとし製品同梱しない |
| R2 | 表示上限4096と生成点数の乖離 | P0で先に決定する。決定なしに生成Labの点数目標を固定しない |
| R3 | SH degree 0の画質上限（視点依存の色が出ない） | Labでholdout品質を実測し、不足する場合はローダ拡張（f_restデコード）を別mileとして起票判断する |
| R4 | 撮り方依存（写真の不足・ブレでSfMが失敗） | fixtureで失敗条件を記録し、製品導線では失敗理由を診断として返す |
| R5 | GPUメモリ/生成時間の見積もり違い | Labで実測し、製品ジョブの上限（写真枚数・点数）を決める材料にする |

## 8. 検証状況

- 2026-12-11: 設計のみ。2026-12-09の静的調査結果（ローダ契約・4096上限・DC-only・生成側不在）に基づき起票
- **未実施:** スパイク計測、Lab評価、ライセンス確認、ビルド・テスト・CMake・実機（いずれも別途許可が必要）
