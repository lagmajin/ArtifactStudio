# MILESTONE: 3D FBX ボーン／ゴースト表示（#31）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §2.2
**優先度:** 効果 中 / コスト L

## 1. 目的

3D モデルを読み込んだコンポジションで、スキニングに使われているボーンを実際に可視化し、DCC のような X-Ray／ゴースト表示でリグを確認できるようにする。

## 2. 現状（静的事実）

- `experiments/BoneVisualizerLab/BoneGeometryBuilder.cpp:29-37,66`: 八面体のボーンジオメトリを生成。
- `experiments/BoneVisualizerLab/BoneViewportWidget.cpp:303-327`: Normal / X-Ray / 2 パス（GL_GREATER + GL_LEQUAL）によるゴースト表示を実装。
- `Artifact/src/Widgets/Render/ArtifactCompositionRenderController.cpp:452-454`: 2D の RigBone / RigControl / RigSkin のデバッグ線のみ。
- `Artifact/src/Widgets/Render/Artifact3DModelViewer.cpp:500-505`: 3D ボーンはスキニング行列としてのみ使われ、描画されない。
- `MILESTONE_RIG2D_BONE_KEYFRAME_ANIMATION_2026-07-25.md` は 2D リグ、`MILESTONE_FBX_ANIMATION_VIEWER_TEST_2026-10-14.md:93-98` はボーン数のテストで、可視化は未計画。

## 3. スコープ

### 対象

- ボーンジオメトリ生成を ArtifactCore の既存 Mesh 契約へ移植（実験コードの直接持ち込み禁止）
- Composition Viewport のオーバーレイ描写（renderer の DTO / GPU API 経由、QPainter 禁止）
- Normal / X-Ray / ゴーストのモードと可視化オンオフ

### 非対象

- ボーンの対話的編集（選択・変形）
- 新しいスキニング／アニメーションの計算
- プロトタイプの WebGL 描画コードの製品化

## 4. 実装フェーズ

### Phase 1: ジオメトリ

1. 実験の八面体生成を既存 `Mesh` 型へ書き直す
2. ボーン行列からワールド座標への変換を 1 か所で定義
3. ボーン数が多い場合の簡略化（閾値以上は点のみ）

### Phase 2: オーバーレイ配線

1. 既存 `ArtifactCompositionRenderOverlay` 系に関数を追加（新規 QPainter 禁止）
2. 深度テストの有無で X-Ray / 通常表示を切替
3. ゴーストは 2 パスで前後を描き分ける

### Phase 3: 検証

1. FBX 読み込み済みモデルでボーンが見える
2. モード切替で見え方が変わる
3. ボーンが無いモデルで何も描かれない

## 5. 受入条件

- [ ] 3D ボーンがオーバーレイに描画される
- [ ] 3 モードが動作する
- [ ] レンダリング結果（書き出し画像）には含まれない
- [ ] 新規 `QPainter` / QtCSS なし
- [ ] ホットパスでメッシュを再生成しない

## 6. リスク

- 3D シーンの共有 depth attachment とオーバーレイ深度の関係を誤ると、X-Ray が反転する
- ボーン数が多いモデルで描画コストが跳ねる

## 7. 見積

Phase 1: 10–14h / Phase 2: 16–24h / Phase 3: 8h → 合計 34–46h

## 8. 未検証・要確認

- `Artifact3DModelViewer.cpp:500-505` の行列がワールド座標かローカル座標か
- `DESIGN_VIEWPORT_SHADING_MODES_XRAY_2026-11-13.md` の既存 X-Ray 契約を再利用できるか
