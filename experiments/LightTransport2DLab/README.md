# LightTransport2DLab — 高性能2D光輸送・2Dグローバルイルミネーション研究開発

**最終更新:** 2026-12-17

Artifactの2Dコンポジティング／モーショングラフィックス向けに、リアルタイム2D光輸送（2D Light Transport）と2Dグローバルイルミネーションを研究するLab。基礎は Radiance Cascades（RC）および Holographic Radiance Cascades（HRC）とし、区間結合（Radiance Interval Merging）の代数構造を利用したArtifact独自の高速化（Sparse／Temporal／Adaptive／Error-Bounded HRC、Algebraic Light Transport Fusion）を探索する。

本Labは親リポジトリ `ArtifactStudio` 配下の試作領域であり、子リポジトリ（`Artifact`／`ArtifactCore`／`ArtifactWidgets`）への統合は本Labの評価ゲート通過後に別途設計レビューで決める。

## 現在の状態

| フェーズ | 内容 | 状態 |
|---|---|---|
| Phase 1 | 理論整理＋参照レンダラー（CPU/Python） | **着手**: 区間結合の証明と等価性検証を実施。直接光参照は離散モデルであり、Jaroszらの2D放射輸送方程式の検証済みソルバーではない（`THEORY.md` §7参照） |
| Phase 2 | 標準Radiance Cascades再現 | **簡略版参照実装まで**: セグメント分割型ギャザのRCプロトタイプをBrute-forceと比較（`PHASE2_RC_HRC_RESULTS.md`）。論文のマージ手順そのものの再現ではなく、原典突合はPhase 2b課題 |
| Phase 3 | Holographic Radiance Cascades論文再現 | **HRC-liteまで**: 短区間キャッシュ再利用プロトタイプ（Brute比PSNR約44〜45dB、演算カウント実測）。階層プローブ化は未着手 |
| Phase 4 | GPUレイアウト／Compute最適化 | 未着手（HLSL骨格のみ`shaders/`に配置、未コンパイル） |
| Phase 5 | Sparse／Temporal／Adaptive／Algebraic Fusion | 未着手（理論提案のみ`THEORY.md` §6） |
| Phase 6〜8 | 物理統合・製品統合・4K/8K評価 | 未着手 |

性能目標値（512²: 0.1〜0.5ms、1024²: 0.5〜2ms、1080p: 1〜4ms、4K: 2〜8ms、RTX 5090級想定）は課題提示の**研究目標**であり、達成済みの実測ではない。論文記載値（HRC論文: RTX 3080 Laptopで512² 1.85ms、1024² 7.67ms）は課題提示に依るもので、本Labでは未再現・未再検証である。

## 実行（純Python標準ライブラリのみ、追加依存なし）

```powershell
# 区間代数の単体検証（結合則・順序非可換性・Beer-Lambert分割・prefix scan等価・誤差バウンド）
python experiments/LightTransport2DLab/reference/test_interval_algebra.py

# 参照シーン生成＋指標集計（生成画像とmetrics.jsonは captures/ 配下、Gitに含めない）
python experiments/LightTransport2DLab/reference/run_reference.py --size 96 --output experiments/LightTransport2DLab/captures/reference

# Phase 2/3: RC/HRC-lite単体検証と実験（Brute vs 簡略RC vs HRC-lite vs Sparse）
python experiments/LightTransport2DLab/reference/test_rc_hrc.py
python experiments/LightTransport2DLab/reference/run_rc_hrc.py --size 64 --output experiments/LightTransport2DLab/captures/phase2
```

検証の実測結果は `REFERENCE_RUN.md` に記録する。CPU/Pythonの実行時間はGPU性能の根拠にしない。

## レイアウト

| パス | 内容 |
|---|---|
| `EVALUATION_PLAN.md` | 画像評価計画（`docs/technical/IMAGE_EFFECT_RND_EVALUATION_RULES.md`準拠）。開始前に確定した評価項目・合否条件・未検証事項 |
| `THEORY.md` | 2D放射輸送・区間結合モノイドの証明・Beer-Lambert区間・誤差伝播/切断バウンド・RC/HRCの計算量とメモリの導出・独自最適化の数学的提案・必読論文リスト |
| `reference/light_transport.py` | 参照実装: 区間型と結合、Beer区間生成、逐次/木リダクション/prefix scan、レイ行進、誤差バウンド付き切断、点光源直接光（離散参照カーネル） |
| `reference/run_reference.py` | テストシーン（細い壁の硬い影、2色光源、色吸収スラブ、1px光源、移動遮蔽物）生成と指標・PPM出力 |
| `reference/test_interval_algebra.py` | 区間代数の単体検証 |
| `shaders/radiance_intervals.hlsl` | GPU移植用の骨格（未コンパイル・未検証）: 区間構造、結合、短区間トレースのカーネル雛形 |
| `manifest.json` | Lab識別情報・対象フェーズ・参考文献URL |
| `REFERENCE_RUN.md` | Phase 1参照実行の実測記録（検証範囲と未検証事項を明記） |
| `reference/rc_hrc.py` | Phase 2/3参照実装: Brute-force、簡略RC（セグメント分割ギャザ）、HRC-lite短区間キャッシュ、Sparse枝刈り、比較指標 |
| `reference/run_rc_hrc.py` / `test_rc_hrc.py` | Phase 2/3実験ドライバ（3シーン×4手法）と単体検証 |
| `PHASE2_RC_HRC_RESULTS.md` | Phase 2/3実測結果・演算カウント・失敗記録と原因・次の課題 |

## 対象／対象外（初回スコープ）

- 対象: 2D平面内の直接光輸送、硬い／色付き影、Beer-Lambert吸収、発光場・吸収場への集約、区間結合の高速化代数。
- 対象外（当面）: 屈折・コースティクス・異方性散乱の厳密解（HRC単体で扱える範囲の検証後に追加演算を研究）、3D光輸送、製品UI統合、エフェクトグラフ接続。

## 関連規則

- 画像評価: `docs/technical/IMAGE_EFFECT_RND_EVALUATION_RULES.md`（本Labは `EVALUATION_PLAN.md` で計画を固定）
- ホットパス規則: `docs/technical/HOT_PATH_RULES.md`（Phase 7統合時に適用）
- Git運用: `.github/GIT_WORKFLOW_PARENT_CHILD.md`（本Labは親リポジトリのみの変更。子gitlinkは変更しない）
