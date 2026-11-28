# MILESTONE: Motion Trail Overlay（ビューポート軌跡表示） (2026-11-29)

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・2026-11-29 実コード照合済み）
**関連:** `docs/planned/MILESTONE_MOTION_DOCTOR_2026-11-29.md`, `docs/technical/HOT_PATH_RULES.md`, `docs/WIDGET_MAP.md`, `docs/design/composition-viewport/README.md`

## 1. 目的

モーションデザインのプロット中に、**そのレイヤーがどう動いてきたか**を編集中に見せる。

現状、軌跡は「最終フレームの位置」しか分からない。キーの間の加速度・跳ね・戻りが見えないため、「動き方の破綻」（Motion Doctor の検出対象）が制作中に見えない。軌跡をオーバーレイで描画すれば、**問題の部位を目視で確認してからキーを直す**というループが生まれる。

本 mile は**編集支援オーバーレイのみ**を実装する。レンダリング結果には一切含めない。

## 2. 現状（2026-11-29 実コード照合で確定した事実）

### 2.1 既に存在するもの

**オーバーレイは `ArtifactIRenderer` 経由で描画される（QPainter ではない）**

- `Artifact/include/Widgets/Render/ArtifactCompositionRenderOverlay.ixx` に 20 種以上の overlay 関数が並ぶ。例:
  - `drawVisualDensityOverlay` `:30` / `drawSelectionOverlay` `:45` / `drawShapeVertexOverlay` `:69` / `drawColliderEditOverlay` `:87` / `drawSelectionFrameOverlay` `:109` / `draw3DSelectionWireframeOverlay` `:120` / `drawTrackerPinOverlay` `:130` / `drawCameraSelectionOverlay` `:140` / `drawAudioWaveformOverlay` `:178` / `drawAudioSpectrumOverlay` `:184` / `drawPaintLayerOnionSkinOverlay` `:189` / `drawViewportSnapHintOverlay` `:194` / `drawViewportInfoOverlay` `:165` / `drawViewportStatusChipOverlay` `:172`
- 描画は `renderer->drawSolidRect(...)` / `renderer->drawOverlayPanel(...)` 等の **DTO / GPU 系 API** を呼ぶ（`:243-246`）。したがって AGENTS.md の「`QPainter` による新規描画・合成は禁止」に素直に遵守できる。
- `drawPaintLayerOnionSkinOverlay(renderer, paintLayer, comp, overlayW, overlayH, frameCount, opacityPercent)`（`:189-193`）は、**過去 N フレームを onion skin として重ねる既存パターン**。本 mile はその「位置履歴」を軌跡として描くSibling 機能。

**位置履歴の評価に必要な API は既存**

- `Artifact/include/Layer/ArtifactAbstractLayer.ixx:823` `getProperty(name)` → `SharedPtr<ArtifactCore::AbstractProperty>`
- `ArtifactCore/include/Property/AbstractProperty.ixx:379` `interpolateValue(const RationalTime& time)` → 任意時刻の値
- `ArtifactCore/include/Time/RationalTime.ixx` — `fromFrameCount(int64_t frames, int64_t fps)` / `toFrameCount(fps)` / `toSeconds()`
- 变换プロパティパス: `transform.position.x` / `transform.position.y`（`Artifact/src/Widgets/Timeline/ArtifactTimelineKeyframeModel.cpp:145-149`）
- レイヤーの位置は `ArtifactAbstractLayer` の `position()` 系でも取れるが、**キーがimation している状態ではプロパティ評価**を通さないと過期値になるため、`interpolateValue` を使う

**近接する既存機能（別物）**

- `Artifact/include/Effects/Rasterizer/MotionTrailEffect.ixx` — レンダリング効果としての軌跡（trail length / decay / velocity scale）。本 mile の編集支援 overlay とは別系統
- `Artifact/include/Effects/Rasterizer/LightTrailsEffect.ixx` — ライトトレイル
- `Artifact/src/Render/ArtifactMotionBlurPass.cpp` — モーションブラー

### 2.2 欠けているもの（本 mile の実装対象）

1. **位置履歴の overlay が無い。** Viewport の overlay 群に「軌跡」を描く関数が存在しない（`drawPaintLayerOnionSkinOverlay` は Onion skin であって軌跡ではない）。
2. **どのレイヤーを対象にするかの指定が無い。** 選択中レイヤーの他、「この軌跡を見る」の UI が無い。
3. **軌跡の寿命・色・表示密度の指定が無い。**
4. **3D レイヤー・カメラ移動への対応が未定義。**

## 3. 設計

### 3.1 描画関数（案）

```cpp
// 追加先: Artifact/include/Widgets/Render/ArtifactCompositionRenderOverlay.ixx
struct MotionTrailOverlayState {
    int trailFrames = 12;        // 何フレーム遡るか
    int sampleStep = 1;          // N フレームごとにサンプルするか
    float lineWidth = 1.5f;
    FloatColor lineColor{1.0f, 0.65f, 0.0f, 0.9f};
    bool showDirectionMarkers = false;  // 進行方向の矢印
    bool includeScaleTrail = false;     // スケール変化も描くか
};

void drawMotionTrailOverlay(ArtifactIRenderer *renderer,
                             const ArtifactAbstractLayerPtr &layer,
                             const ArtifactCompositionPtr &comp,
                             qint64 currentFrame,
                             const MotionTrailOverlayState &state);
```

- 既存の overlay 群と同じ**「状態 struct を引数で渡す」**書式（`ShapeVertexOverlayState` `:53` / `ColliderEditOverlayState` `:77`）に揃える。
- 線分の描画は `ArtifactIRenderer` の線描画 API を使う。**既存の API のみ**を使い、バッファ経路を新設しない。

### 3.2 位置履歴の算出

1. 対象プロパティ: `transform.position.x` / `transform.position.y`（2D）。3D は `transform.position.z` も。
2. `currentFrame - k * sampleStep`（k = 1..trailFrames）に対して
   `layer->getProperty(path)->interpolateValue(RationalTime::fromFrameCount(frame, fps))` で値を取得
3. 得た点列を**連結線**として描く。現在のプレイヘッド位置を強調（線より太く・明度高）
4. 親レイヤーの子に親変換を適用する必要がある場合がある。親変換の合成方法を Phase 0 で決める（§5 D3）

### 3.3 描画量制御（ホットパス）

- 再生中の毎フレーム再計算は**重い軌跡（数十点 × 複数レイヤー）**では負荷になる。
- 対策案:
  - 軌跡長を固定上限（既定 12 サンプル）に制限
  - `sampleStep` でサンプル間隔を上げる
  - **再生中は軌跡更新を間引く**（例: 4 フレームに 1 回だけ再計算し、その間はキャッシュを使う）— 軌跡は「この動きの概形」を見るには十分
  - キャッシュは**レイヤ単位・固定的容量**（最大点数 × バッファ）で持ち、フレームごとの `new` をしない（`docs/technical/HOT_PATH_RULES.md`）
- カウンタは `ArtifactCore::ArtifactArray` / 固定長バッファで持ち、標準コンテナの新規採用を避ける（AGENTS.md「独自コンテナ優先」）。

### 3.4 UI 導線

- Viewport のツールバーにトグル（「軌跡を表示」）。**`Artifact/design/composition-viewport` の採用範囲は VP 周辺 UI のみ**であり、この追加は既存 VP 周辺 UI への項目追加に留まる（`docs/design/composition-viewport/README.md` の採用ルール遵守。キャンバス内表現の追加ではない）。
- 選択レイヤーのコンテキストメニューからも同じトグル。
- 対象は**選択中レイヤーのみ**を基本とし、複数選択時は選択中のもの全て。`GuideSemanticTag` のような追加セマンティクスは要らない。

## 4. スコープ（Phase 計画）

| Phase | 内容 | 状態 | 主な対象 |
| --- | --- | --- | --- |
| P0 | 仕様確定（親子変換の扱い・線種・再生中の更新方針） | **要ユーザー判断** | §5 |
| P1 | 位置履歴の算出（読み取り専用・2D のみ） | Not Started | 新規 or `Artifact/src/Widgets/Render/` 内の補助関数 |
| P2 | `drawMotionTrailOverlay` 実装（renderer API のみ） | Not Started | `Artifact/include/Widgets/Render/ArtifactCompositionRenderOverlay.ixx` + 実装 |
| P3 | ビューポートへの統合（トグル・設定） | Not Started | `ArtifactCompositionRenderController` / Viewport ツールバー |
| P4 | 3D・親変換・スケール軌跡 | Not Started | カメラ / 親変換の評価経路 |
| P5 | 書き出し用軌跡（レンダリング効果としての軌跡） | Not Started | `MotionTrailEffect` 側。**本 mile のスコープ外**を推奨 |

### P1 — 位置履歴

- 2D のみ。`transform.position.x` / `y` を `interpolateValue` で評価。
- レイヤが `setIs3D()` の場合は P1 では**非対応**（軌跡を平面に投影して描く判断が要るため P4 へ）。
- 親レイヤーの場合、**親変換の合成**が必要。既存の親変換評価経路が既にあるかを P0 で確認し、無い場合は Phase 4 へ送る（P1 では親子関係のあるレイヤーは非表示とするのが安全）。

### P2 — 描画

- `ArtifactIRenderer` の線描画 API のみを使用。`QPainter` / `QImage` は使わない（AGENTS.md）。
- 線分の色は `FloatColor`（`Color.Float`）で指定。線幅は 1px 単位でクランプ。
- 進行方向の矢印は **Phase 2 では実装しない**（矢印は三角形描画が必要で API が要る可能性があるため）。P2 は線のみ。

### P3 — 統合

- 既存の overlay 呼び出し側（`ArtifactCompositionRenderController`）へ条件付きで追加。
- 設定は composición 単位 or アプリ設定。**既定は OFF**（既存の挙動を変えない）。
- 既存描画経路への影響がないため、**プレビュー／レンダリング結果には出ない**ことを受入条件にする。

### P4 — 3D・親変換

- 3D レイヤーの軌跡はカメラに対して投影する。`draw3DSelectionWireframeOverlay`（`ArtifactCompositionRenderOverlay.ixx:120`）がカメラ view/proj を引数で受け取る既存パターンがあり、**同じ経路が流用できる**。
- 親変換の合成はレイヤー評価経路（`ArtifactLayerRuntimeSupport` あたり）を確認して既存 API を使う。

## 5. 判断が必要な事項

| # | 事項 | 推奨 |
| --- | --- | --- |
| D1 | 軌跡は選択レイヤーのみか、複数か | 選択中レイヤー（複数選択時は全て） |
| D2 | 再生中も追従させるか | **追従させる**が有用。ただし更新を間引く（§3.3）。停止中のみだと「動いた形」が見えない |
| D3 | 親レイヤーの子は扱うか | P1 は非対応、P4 で対応。誤った位置表示を避ける |
| D4 | 線の本数（過去フレーム数） | 既定 12 サンプル。`sampleStep` で調整可 |
| D5 | 3D は P1 から入れるか | P4 へ。投影の正しさの検証コストが高い |

## 6. 受入条件

- 選択したレイヤーが X 方向に動いているとき、ビューポートに**過去位置を結ぶ線**が出る。
- トレイルはレンダリング結果（書き出し画像／動画）には**含まれない**。
- トレイル表示の ON/OFF で合成画像のピクセルが変わらない。
- 再生中にトレイルが追従し、サンプル点数とメモリが一定に保たれる（毎フレーム無制限に増えない）。
- 新規 signal／slot、QtCSS、`QImage` の本流化、`QPainter` 合成、`std::vector` 等の標準コンテナの新規採用を追加しない。
- `ArtifactCore` / `ArtifactWidgets` のソース変更を行わない。
- `Artifact/design/composition-viewport` の採用範囲（VP 周辺 UI のみ）を超えた変更をしない。

## 7. リスクと未解決事項

| # | 項目 | 影響 | 対処 |
| --- | --- | --- | --- |
| R1 | 再生中の毎フレーム再計算 | フレームレート低下 | §3.3 の間引き＋固定長バッファ。実測してから P3 へ |
| R2 | 親変換未対応 | 位置が誤って見える | P1 は親子関係レイヤーを非表示。P4 で対応 |
| R3 | 3D 投影の誤り | 混乱 | P4 に隔離 |
| R4 | 「軌跡」を使う場面と Onion skin の重複 | ユーザ混乱 | 目的を分ける（軌跡=位置の軌跡、Onion skin=過去フレームの合成像）。UI に説明を出す |
| R5 | 線描画 API の制約 | 線 太さ／色の上限 | 既存 renderer API の範囲内に収める。API が不足する場合は P2 で設計レビュー |
| R6 | 既存 overlay 群への追加入力 | 描画順序の都合 | 既存の overlay 呼び出し順を確認し、選択枠の下ategoricalに置く |

## 8. 検証状況

- 2026-11-29: 設計のみ。実コード照合（`ArtifactCompositionRenderOverlay.ixx` の overlay 群と描画 API、`drawPaintLayerOnionSkinOverlay` の onion skin パターン、`AbstractProperty::interpolateValue`、`RationalTime::fromFrameCount`、`transform.position.*` プロパティパス、`MotionTrailEffect` / `LightTrailsEffect` / `ArtifactMotionBlurPass` の別物性）を根拠に記述。
- **未実施**: ビルド、テスト、CMake 実行、module hygiene チェック、実機でのトレイル表示確認。AGENTS.md によりユーザーの明示指示が必要。
- **未検証の前提**: `ArtifactIRenderer` に線描画 API が存在するか（`drawSolidRect` / `drawOverlayPanel` は確認できたが、線分は未確認）、親変換を合成する既存 API の有無。

## 9. 関連文書

- `docs/planned/MILESTONE_MOTION_DOCTOR_2026-11-29.md`（同 mile の検査側。トレイルは可視化側）
- `docs/technical/HOT_PATH_RULES.md` / `docs/WIDGET_MAP.md` / `docs/design/composition-viewport/README.md`
- `Artifact/include/Widgets/Render/ArtifactCompositionRenderOverlay.ixx` / `Artifact/include/Effects/Rasterizer/MotionTrailEffect.ixx`
- `ArtifactCore/include/Property/AbstractProperty.ixx` / `ArtifactCore/include/Time/RationalTime.ixx`
