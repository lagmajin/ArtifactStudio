# LightTransport2DLab Phase 1 参照実行記録

**最終更新:** 2026-12-14

実行環境: Windows / Python 3.14.5（純Python標準ライブラリのみ）。ArtifactStudio本体のCMakeビルドは未実行。GPU性能の根拠ではない（CPU参照実装の自己整合性検証）。

## 単体検証（区間代数）

```
python experiments/LightTransport2DLab/reference/test_interval_algebra.py
Ran 9 tests ... OK
```

検証内容: 恒等元（左右）、結合性（ランダム200組）、非可換性の存在、Beer区間分割等価（半分×2＝全体、1e-12以内）、不透明区間の後方遮断、木リダクション＝逐次結合（n=1,2,3,7,64,257）、prefix scanの中間値一致（50区間）、切断誤差≤理論バウンド。

## 参照シーン実行（96×96）

```
python experiments/LightTransport2DLab/reference/run_reference.py --size 96 --output experiments/LightTransport2DLab/captures/reference
```

| シーン | mean | max | 非有限値 | CPU秒（参考のみ） |
|---|---:|---:|---:|---:|
| wall_shadow | 6.2108 | 24.0 | 0 | 0.55 |
| two_color | 8.1325 | 32.4721 | 0 | 1.17 |
| absorbing_slab | 6.3368 | 24.0 | 0 | 0.81 |
| pixel_source | 7.7552 | 48.0 | 0 | 0.58 |
| moving_occluder_a | 5.7010 | 24.0 | 0 | 0.64 |
| moving_occluder_b | 6.5638 | 24.0 | 0 | 0.78 |

### 効果固有指標

- 細い壁の影（`wall_shadow`）: 影領域平均 `3.32e-26`（壁手前の照射領域平均 13.71 に対する漏れは実質0。σ=30の壁で `exp(-60)` ドメイン）
- 色吸収スラブ通過後（`absorbing_slab`）: RGB平均 `[0.160, 2.640, 2.640]`（通過前 `[17.81, 17.81, 17.81]` から赤のみ約1/16へ減衰しシアン寄りになることを確認）
- 移動遮蔽物のフレーム間差: MAE 0.8628、最大絶対差 10.165（Temporal再利用の基礎値。本文評価はPhase 5）

### 区間結合の等価性（128レイ × 240区間、解析場サンプル）

- 逐次結合 vs 木リダクション: 最大誤差 `2.89e-15`（float64丸め範囲）
- 逐次結合 vs prefix scan末尾: 最大誤差 `0.0`
- 誤差バウンド付き切断（ε_abs=1e-3）: 観測worst誤差 `5.33e-4` ≤ 1e-3（バウンド内）

## 未検証事項

- HLSL骨格（`shaders/radiance_intervals.hlsl`）は未コンパイル。DXC / Diligent 経路での検証はPhase 4。
- 点光源カーネル `1/(1+(d/d0)²)` はLab参照モデルであり、Jaroszらの2D理論との較正はPhase 2課題（`THEORY.md` §7）。
- 論文再現（RC/HRC）とGPU性能計測は未着手。
