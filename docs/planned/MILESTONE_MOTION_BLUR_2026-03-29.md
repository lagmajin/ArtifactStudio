> **SUPERSEDED** — 2026-08-04: 統合先 [MILESTONE_PHYSICAL_MOTION_BLUR_2026-06-07.md](MILESTONE_PHYSICAL_MOTION_BLUR_2026-06-07.md)

# Milestone: Motion Blur (2026-03-29)

**最終更新:** 2026-11-10

**Status:** Partial (CPU effect、3D velocity/AOV、GPU MotionBlurPass、global toggle、composition 適用起点を実装。layer transform multi-sample、2D velocity規約、runtime出力検証は未完了)
**Goal:** レイヤーにモーションブラーを適用。高速移動オブジェクトの残像効果。

---

## 現状

| 機能 | 状態 |
|------|------|
| Transform の前後フレーム差分 | ❌ 未実装 |
| モーションブラー計算 | ❌ 未実装 |
| ブラー合成シェーダー | ⚠️ Gaussian はあるがモーション方向なし |
| タイムサンプリング | ❌ 未実装 |

---

## Architecture

```
MotionBlurPass
  ├── 1. 前フレームと現在フレームの Transform 差分を計算
  │     └── velocity = (currentPos - prevPos) / deltaTime
  ├── 2. 速度ベクトルからブラー方向・強度を決定
  │     ├── angle = atan2(velocity.y, velocity.x)
  │     └── magnitude = length(velocity) * shutterAngle
  ├── 3. 方向性ブラーを適用
  │     ├── Multi-pass directional blur (directional kernel)
  │     └── サンプル数 = shutterSamples (3, 8, 16, 32)
  └── 4. 結果をコンポジットに合成
```

---

## Implementation

### パラメータ:
- `shutterAngle` (0.0 ~ 1.0) — シャッター角度。0.5 = 180度
- `shutterPhase` (-0.5 ~ 0.5) — シャッターフェーズ
- `shutterSamples` (1 ~ 32) — サンプル数
- `adaptiveSampleLimit` — アダプティブサンプリング上限

### 描画フロー:
```
for each layer with motionBlur enabled:
  1. prevTransform = layer->globalTransformAt(frame - 1)
  2. currTransform = layer->globalTransformAt(frame)
  3. velocity = computeVelocity(prevTransform, currTransform)
  4. for s in 0..shutterSamples:
       t = (s / shutterSamples) * shutterAngle + shutterPhase
       sampleTransform = lerp(prevTransform, currTransform, t)
       render layer at sampleTransform
       accumulate into blur buffer
  5. blurBuffer /= shutterSamples
```

### GPU 実装:
- 方向性ブラー Compute シェーダー
- サンプリングは平均化（box blur）またはガウシアン重み

---

## 見積

| タスク | 見積 |
|--------|------|
| Transform 差分計算 | 2h |
| 方向性ブラー Compute シェーダー | 3h |
| マルチサンプル描画ループ | 3h |
| パラメータ UI | 1h |

**総見積: ~9h**

---

## Deliverables

| ファイル | 内容 |
|---------|------|
| `Artifact/shaders/MotionBlurCS.hlsl` | 方向性ブラー CS |
| `ArtifactCore/include/Graphics/MotionBlurPass.ixx` | モーションブラー処理 |
| `ArtifactCore/src/Graphics/MotionBlurPass.cppm` | 実装 |

---

## 関連ファイル

| ファイル | 行 | 内容 |
|---|---|---|
| `ArtifactCore/include/Transform/AnimatableTransform3D.ixx` | - | Transform データ |
| `Artifact/src/Render/PrimitiveRenderer2D.cpp` | 1207 | drawSpriteTransformed |
| `Artifact/src/Widgets/Render/ArtifactCompositionRenderController.cpp` | 1362 | レンダーループ |

## 2026-07-25 実装監査

### 判定

設計文書の「Not Started」は現状と一致しない。Motion Blur の CPU effect と 3D velocity AOV / resolve 基盤は存在するが、文書が想定する layer 単位の transform sampling による本格的な motion blur pass は未完了。

### 実装確認

- `ArtifactMotionBlur` に Directional / Radial / Zoom / Velocity / Camera / Transform の処理と preset がある。
- Render pipeline は velocity texture / SRV / resolve、Velocity.X / Velocity.Y AOV、mesh velocity-only pass を持つ。render queue も 3D motion と active 3D camera motion を扱う説明を持つ。
- したがって 3D velocity の出力・確認基盤は実装済みで、単純な CPU motion blur の資産も存在する。

### 未完了・要確認

- 前フレーム／現在フレームの各 layer transform を使った multi-sample render loop、shutter angle / phase / samples の composition-level 適用は確認できない。
- 2D layer vectors、camera / object velocity の合成規約、GPU directional blur pass、実際の blur 出力は runtime 未確認。
- 文書上は「Not Started」ではなく「部分実装・composition integration 待ち」と扱う。
