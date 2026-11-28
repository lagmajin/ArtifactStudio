# MILESTONE: Camera Focus Rig（フォーカスターゲット／ラックフォーカス） (2026-11-28)

**最終更新:** 2026-11-28
**ステータス:** Not Started（設計のみ）
**関連:** `docs/planned/MILESTONE_CAMERA_PROJECTION_2026-03-31.md`, `docs/planned/MILESTONE_CAMERA_ENHANCEMENT_DOF_2026-07-09.md`, `docs/planned/MILESTONE_PICK_WHIP_UI_2026-06-02.md`, `docs/planned/MILESTONE_DOF_PROFESSIONAL_EFFECT_RND_2026-11-10.md`

## 1. 目的

カメラのピント合わせを「数値を手で追う作業」から「対象に追従するリグ」へ変える。
2.5D モーショングラフィックスでは、手前のタイポグラフィから奥の商品へピントを送る（ラックフォーカス）演出が定番だが、現状は `Focus Distance` を毎フレーム手調整する必要がある。

本マイルストーンは、**フォーカス対象レイヤー**と**レンズプリセット**を追加し、既存の DOF パスへ正しい距離を渡すところまでを対象とする。

## 2. 現状（静的事実）

- `Artifact/include/Layer/ArtifactCameraLayer.ixx:33-50` に `CameraDOFParameters`（`focusDistance`, `apertureSize`, `focalLength`, `cocScale`, `maxCoc`）がある。
- `focusDistance` / `aperture` / `depthOfField` / `focalLength` / `projectionMode` / `pointOfInterest` / `isActiveCamera` は API として存在する（同ヘッダ）。
- `Artifact/src/Layer/ArtifactCameraLayer.cpp:242` の `depthOfFieldParameters()` が `focusDistance` を `max(0.001f, ...)` して返す。
- プロパティは `Camera Options/Focus Distance`（`ArtifactCameraLayer.cpp` の `setLayerPropertyValue`）、単位は px。DOF 有効化は `Camera Options/Depth of Field`。
- DOF 実行は `ArtifactCompositionRenderController.cpp:46890` 付近。`activeCamera->depthOfFieldParameters()` を `DepthOfFieldSettings` に写し、`ArtifactDepthOfFieldPass` に渡している。
- `CreateCameraLayerDialog` と `ArtifactCompositionEditor.cpp:4465` / `ArtifactLayerMenu.cpp:2969` が作成時に `setFocusDistance()` を呼ぶ。
- 3D ヒット点へのフォーカス（Alt+ダブルクリック）は実装済みと記録されている（`docs/analysis/THREED_AE_E3D_C4D_GAP_IMPROVEMENT_2026-09-11.md`）。
- 親子付けの pick-whip 操作は `Artifact/src/Widgets/Timeline/ArtifactLayerPanelWidget.cpp:5432` 付近に既存実装がある（source layer id + hover row + drag）。
- プロパティ行の汎用 Pick-Whip UI は未実装（`MILESTONE_PICK_WHIP_UI_2026-06-02.md` の 2026-08-15 監査）。本件はそれを一般化せず、カメラのフォーカス対象に限定する。
- カメラは 2 ノード（POI）・active / priority・stereo を持つ。

## 3. スコープ

### 3.1 データモデル

`ArtifactCameraLayer` に次を追加する（保存対象）。

| フィールド | 型 | 既定 | 意味 |
|---|---|---|---|
| `focusTargetLayerId` | LayerID | Nil | ピントを合わせるレイヤー |
| `autoFocusEnabled` | bool | false | ON の間、`focusDistance` を対象から算出 |
| `focusOffset` | px | 0 | 対象距離への加算（前ピン／後ピン） |
| `focusTargetMode` | enum | LayerOrigin | `LayerOrigin` / `ClickedPoint`（クリックフォーカスで保存した点） |
| `focusTargetPoint` | Vec3 | 0 | `ClickedPoint` 用。カメラ親空間の点 |
| `focusFollowSpeed` | 0–100 | 100 | 0=即時、100=即時、中間=平滑（任意） |

- `autoFocusEnabled == false` のとき、既存の手動 `focusDistance` とキーフレームは完全に従来どおり。
- `autoFocusEnabled == true` のとき、評価時に距離を算出して `depthOfFieldParameters()` にだけ反映する。 authored `focusDistance` は上書きしない（手動へ戻したときに元の値が復元される）。
- 距離は**カメラ前方軸への射影（view-space depth）**で計算する。深度バッファが view 深度で比較されるため、ユークリッド距離ではなく射影を使う。
  `d = clamp(dot(targetWorld - cameraWorld, cameraForward), near, far) + focusOffset`
- 対象が削除済み／Nil／非有限のときは手動距離へフォールバックし、警告状態を列挙値で保持する。

### 3.2 操作導線

1. **タイムラインからの割当**: カメラレイヤーのフォーカス行から、タイムラインの対象レイヤー行へドラッグ（既存の親 pick-whip のパターンを再利用。新しいグローバル signal は追加しない）。
2. **ビューポートからの割当**: 既存の Alt+ダブルクリック フォーカスを「対象レイヤー＋ヒット点」として保存できるようにする（`focusTargetMode = ClickedPoint`）。
3. **Inspector**: `Auto Focus`、`Focus Target`（読み取り専用名）、`Focus Offset`、`Follow Speed` を `Camera Options` グループに追加。
4. **解除**: 対象名のクリア／右クリックメニュー。解除時は手動距離へ戻る。

### 3.3 レンズプリセット

`CreateCameraLayerDialog` とカメラ Inspector にプリセットを追加する。

| プリセット | 焦点距離 | 既定 FOV 目安 | 既定 F 値 |
|---|---|---|---|
| Wide 24mm | 24 | 広い | 5.6 |
| Standard 35mm | 35 | 標準 | 4.0 |
| Portrait 50mm | 50 | 標準 | 2.8 |
| Tele 85mm | 85 | 狭い | 2.0 |

プリセットは `focalLength` と `aperture` の初期値を設定するだけ。既存の `useManualFov` / FOV 計算を壊さない。

### 3.4 非対象

- プロパティ行の汎用 Pick-Whip UI（別マイルストーン）
- オートフォーカスの探索（コントラスト検出・ヒステリシス・ハンティング）
- 被写体ごとの CoC 分離、レンズ収差、ボケ形状の新規実装（DOF R&D 側）
- カメラシェイク／ステレオの変更

## 4. 実装方針

### Phase 1: データモデルと手動互換

1. フィールド追加、`toJson` / `fromJsonProperties`、property path、Inspector 表示
2. `autoFocusEnabled == false` の既存経路が変わらないことを単体テストで固定
3. 対象 Nil／削除／非有限のフォールバックを実装
4. Undo/Redo は既存のプロパティ設定コマンド経路に乗せる

受入: 既存シーンの DOF 結果が回帰しない。保存／再読込で往復する。

### Phase 2: 距離評価

1. 対象レイヤーの world transform から評価点を取得（`LayerOrigin` は原点、`ClickedPoint` は保存点）
2. カメラの world position / forward を取得し、view-space depth を計算
3. `focusOffset`、near/far クランプ、非有限ガード
4. `depthOfFieldParameters()` の返却時だけ auto 値を適用（毎フレームの文字列生成・大容量確保をしない）
5. 親子付きレイヤー、カメラ自体が親子付けされているケース、3D カード／Model3D を fixture にする

受入:
- 対象を親子付けしても距離が破綻しない
- カメラを動かしても対象との距離が維持される
- 対象が画面外でも距離は正しい
- Orthographic でも depth が正しく渡る
- 対象削除時に手動値へ戻り、NaN が出ない

### Phase 3: 割当 UI

1. タイムラインのフォーカス行ドラッグ（既存 parent pick-whip の状態機械を再利用）
2. Alt+ダブルクリックの結果を `ClickedPoint` として保存
3. 解除 UI
4. 割当変更を 1 Undo にまとめる

受入:
- ドラッグ中のハイライト／キャンセル（Esc）／無効ドロップが既存 pick-whip と同じ挙動
- フォーカス行から別パネルへ誤爆しない
- Undo/Redo で対象とモードが戻る

### Phase 4: プリセットとラックフォーカス

1. レンズプリセットをダイアログ／Inspector へ
2. `Focus Target` のアニメーション（対象レイヤーの切替キー）または `Focus Offset` キーでラックフォーカスを表現
3. 2 対象間の補間が必要な場合の最小仕様を検討（Phase 4 では「対象切替はカット」とし、補間は `Focus Offset` キーで行う）

受入:
- プリセット適用で FOV と F 値が期待どおり
- 対象切替＋オフセットキーで、手前→奥のピント移動がプレビュー／レンダーで一致
- 保存／再読込後も同じ

## 5. 受入条件（Definition of Done）

- [ ] `autoFocusEnabled` OFF で既存 DOF が完全互換
- [ ] ON で対象レイヤーにピントが合い、カメラ移動・対象移動に追従
- [ ] view-space depth で計算され、深度バッファの焦点面と一致
- [ ] 対象削除・Nil・非有限で手動フォールバック
- [ ] タイムライン／ビューポート／Inspector の 3 導線が同じ状態を編集
- [ ] Undo/Redo、保存／再読込
- [ ] マルチカメラで active camera のみ評価
- [ ] レンズプリセットが既存 FOV 計算を壊さない
- [ ] ホットパスで文字列・コンテナの新規確保がない
- [ ] D3D12 / Vulkan で DOF 画像が一致（許容差付き）

## 6. リスク

- `focusDistance` は authored 値と評価値の二重管理になりやすい。**保存値は authored のまま**、評価時だけ差し替える契約をコードコメントとテストで固定する。
- 深度バッファの depth とカメラ空間距離の単位（px）が混在しやすい。変換は `ArtifactDepthOfFieldPass` の契約に合わせ、1 か所で行う。
- 2D レイヤーを対象にした場合の Z の扱い（Z=0 とみなす）を仕様化しないと、ユーザーごとに期待がぶれる。
- 既存の親 pick-whip 状態機械を再利用する際、カメラ行とレイヤー行でドラッグ元の意味が異なる。状態を混在させない。

## 7. 見積

| Phase | 目安 |
|---|---|
| 1 データモデル・互換 | 4–6h |
| 2 距離評価 | 6–10h |
| 3 割当 UI | 8–14h |
| 4 プリセット・ラック | 6–10h |
| 合計 | 24–40h |

## 8. 未検証・要確認

- `getGlobalTransform4x4()` から camera forward を安定して取り出す既存ヘルパーの有無
- Alt+ダブルクリックのフォーカス実装が「距離だけ」か「ヒット点も保持」か（ソース未確認）
- `ArtifactLayerPanelWidget` の pick-whip 状態機械をカメラ行へ拡張する際の所有権（Timeline と Inspector のどちらがドラッグを開始するか）
- Orthographic カメラで DOF を有効にした場合の期待挙動（製品判断が必要）
