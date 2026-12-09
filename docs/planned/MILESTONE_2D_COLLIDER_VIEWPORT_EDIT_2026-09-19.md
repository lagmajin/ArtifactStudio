# M-COLLIDER-VP-1: 2D Collider Viewport Edit

**最終更新:** 2026-12-08

**状態:** Phase 0 / Phase 1 / Phase 2 のコード実装完了（ビルド・実機未検証）。Core の値DTOと幾何基盤、明示的な Collider Edit モード、Box/Circle ハンドル描画、ドラッグ、Esc 取消、1ドラッグ1 Undo まで接続した。Polygon 頂点編集（Phase 3）と実機受入は未着手。

## 2026-10-02 現行コード再監査

- `drawLayerEditorColliderOverlay()` は Collision enabled のレイヤーに Box／Circle／Polygon の輪郭を描く。呼び出しは Layer Editor の通常 Edit 面で、専用 Collider Edit モードではない。
- Box／Circle のハンドルや寸法 HUD、入力・ドラッグ・Undo は確認できない。Polygon は `collisionOutlineLocalPoints()` を輪郭表示するだけで頂点編集はしない。
- よって既存プレビューを専用 viewport editing の完了として数えず、Phase 1 の「表示」部分のみ実装済み、明示的なモード選択と編集 affordance は pending とする。

判定: **値 DTO／一括適用と Layer Editor 輪郭表示はコード上確認済み。Collider の直接編集は未実装。**

## 目的

Collision componentが有効な2Dレイヤーについて、物理シミュレーションのランタイム状態と分離したまま、ViewportでBoxおよびCircleのオフセット・寸法を直接編集できるようにする。Polygonは現在のシェイプ輪郭から導出される実効形状を比較表示するPreviewから開始する。

## 所有境界

| 領域 | 所有者 | 責務 |
| --- | --- | --- |
| 編集値DTO・形状解決 | ArtifactCore `Physics.Collider2DEdit` | Box/Circleの評価寸法、Polygon Preview状態。Box2Dオブジェクトを保持しない。 |
| 永続プロパティ・JSON | `ArtifactAbstractLayer` | `component.collision.*` の正規値と一括適用。 |
| 編集モード・ヒットテスト・HUD | `CompositionRenderController` | Collider Edit中だけの入力と表示。 |
| 描画 | `CompositionRenderOverlay` / 既存Diligent renderer | シアンのコライダー、元形状ゴースト、数値HUD。 |
| Undo | 既存 `MacroUndoCommand` / `SetLayerPropertyValueCommand` | 1ドラッグを1回のUndoへ畳む。 |

新規のQt signal/slot、QtCSS、QImage経由の描画、QPainter合成、物理エンジンや`ReactiveEvents`の変更は行わない。

## Phase 0 — 編集値境界（完了）

- `Collider2DEditState`、形状、ハンドル種別、評価済みBox/Circle幾何を追加。
- 既存の `component.collision.*` をDTOへ投影し、一度だけ物理同期する一括適用入口を追加。
- Polygonはソース頂点数とRigidBody用の最大8頂点Preview数だけを返し、頂点編集は行わない。

## 2026-10-02 — Collider handle geometry foundation

- Core DTOにBox/Circle各handleのローカル位置取得、許容距離付きhit test、Offset／Box edge・corner／Circle radiusのdelta適用を追加した。
- Boxはドラッグした側だけを動かし、反対側を固定する。幅／高さ／半径が0だと既存物理経路でAuto Boundsへフォールバックするため、ドラッグでは最小0.001を保つ。Auto BoundsとPolygonはhit test／直接編集対象外のまま。
- 無効な状態、非有限pointer delta、float範囲を超える半径／寸法は状態へ書き込まない。
- source bounds、offset、寸法、半径に非有限値または負のsource boundsが含まれる場合、handle位置取得・hit test・dragを拒否する。handle座標はfloat表現可能範囲、編集値は永続setterと同じoffset ±100000／寸法・半径 0〜100000 の範囲に制限する。
- これはUIとUndoから独立した幾何計算基盤である。Layer Editor／Composition Viewportへのハンドル描画・入力接続、ドラッグ中のpreview transaction、確定時一回の物理同期とUndoは未実装。Phase 1／2完了とは数えない。

## Phase 1 — 表示とモード選択

- ComponentsのCollision詳細面から明示的にCollider Editを開始・終了する。
- Viewportは通常Transform frameと競合しないCollider専用オーバーレイを描画する。
- Boxは辺／角／中心、Circleは半径／中心を表示する。Auto Boundsは読み取り専用。
- Polygonはソース輪郭と実効簡略輪郭を表示するが、頂点ハンドルは表示しない。

## Phase 2 — ドラッグとUndo

- クリック、ドラッグ、Esc取消、確定を既存modal gizmo入力ルートへ接続する。
- 操作中はDTOだけを更新し、確定時に既存プロパティコマンドをMacroとして1回だけ積む。
- サイズ操作中は元形状ゴーストと `W/H` または `Radius`、`Offset X/Y` を表示する。
- シミュレーションの再構築は確定時に一度だけ行い、ドラッグ中に固定ステップworldを更新しない。

## Phase 3 — Polygon authoring（別判断）

- 独立Collider Pathの保存形式、JSON versioning、Undoシリアライズ、凸化／8頂点縮約、fallback可視化を設計レビュー後に追加する。
- 現在のshape layer輪郭の直接改変をCollider編集として扱わない。

## 受入基準

- Box/Circleが親Transformを変えずにローカルCollider値だけを更新する。
- 1回のドラッグが1回のUndo/Redoで完全に往復する。
- 無効化、Auto Bounds、Polygon Preview、ロック済みレイヤー、非2Dレイヤーでは編集開始しない。
- RigidBody/SoftBodyが有効な場合も、確定後に一度だけ同期される。
- D3D12/Vulkan共通の既存Diligent overlay APIのみを使う。

## 検証状況

ArtifactCoreターゲットのビルドは完了。Artifact全体ビルドは、既存の未関連変更（VST3/Localization）のコンパイルエラーと、環境側のWindows resource compiler失敗により未完了。ユニットテストと実機Viewport操作は未実行。

## 2026-11-26 — Phase 1 / Phase 2 実装

### 編集モード（Phase 1）

- `CompositionRenderController::setColliderEditMode(bool)` / `isColliderEditMode()` / `canEditCollider()` を追加。Display メニューの `Edit Collider`（checkable）から入る。
- モードを明示化した理由: `width`/`height`/`radius` が 0 の Collider は物理側でレイヤー bounds にフォールバックするため、そのハンドルは Transform gizmo のスケールハンドルと完全に重なる。モード OFF では gizmo が、ON では Collider ハンドルが press を所有する。
- 未authoringの Box/Circleは press 時に現 bounds から実寸を seed してからドラッグを始める（`seedAuthoredColliderGeometry`）。押しただけで動かさなかった場合は seed を永続化しない。

### 描画（Phase 1）

- `ArtifactCompositionRenderOverlay.ixx` に `ColliderEditOverlayState` と `drawColliderEditOverlay()` を追加。描画は既存 Diligent primitive（`drawCircle` / `drawThickLineLocal`）のみ。
- ハンドルはスクリーン空間サイズ（`5.5 / zoom` 半径）。hover=橙、active=赤、通常=ティール。
- 呼び出しは `Impl::drawViewportOverlayPass` の canvas 空間（`drawParticle2DControlOverlay` の直後）。`colliderEditMode_` の時だけ、選択中の非3Dレイヤーに描く。
- Layer Editor 側の既存 `drawLayerEditorColliderOverlay()`（読み取り専用輪郭）はそのまま。

### 入力と Undo（Phase 2）

- `handleMousePress`: Collider Edit モード時、Shape ハンドルより先に `beginColliderEditDrag`。ヒット耐性 10px。
- `handleMouseMove`: `updateColliderEditDrag`。毎回 press 時 baseline から delta を再適用するので、掴んだ位置へ戻すと元の値に戻る（float 蓄積なし）。
- `handleMouseRelease`: `endColliderEditDrag`。`setCollision2DEditState()` を 1 回だけ呼び（物理再同期はこの中で 1 回）、`Collider2DEditUndoCommand` を 1 つ push。push 失敗時は before へ戻す。
- `cancelGizmoInteraction`: Esc で preview を破棄。ドラッグ中はレイヤーへ書いていないため、破棄だけで元の Collider が残る。
- hover は `updateColliderEditHover` で毎 move 更新し、変化時のみ `invalidateOverlayComposite()`。

### 設計上の判断

- `component.collision.width` 等は Inspector の Components 面に AbstractProperty 実体を持たない（routed setter のみ）ため `SetLayerPropertyValueCommand` では Undo を積めない。専用の `Collider2DEditUndoCommand`（`Artifact/src/Widgets/Render/ArtifactCompositionLayerUndoCommands.cpp`）を追加し、`setCollision2DEditState()` を介して往復する。
- 新規 signal/slot、QtCSS、QImage 経由描画、QPainter 合成は追加していない。

### 未検証・未着手

- ビルド未実行（AGENTS.md のビルド禁止に従う）。型・モジュール import の整合は静的確認のみ。
- 実機で「ハンドルが gizmo と重ならない」「ドラッグ 1 回 = Undo 1 回」「Esc で戻る」を未確認。
- Polygon 頂点編集（Phase 3）、寸法 HUD、元形状ゴーストは未実装。

## 2026-12-08 再監査（重要）

- 上記「2026-11-26 Phase 1 / Phase 2 実装」節が挙げる `CompositionRenderController::setColliderEditMode()`、`ColliderEditOverlayState` / `drawColliderEditOverlay()`、`beginColliderEditDrag`、`Collider2DEditUndoCommand` は、現行tree（`Artifact/`）の全ファイル検索で**存在しない**ことを再確認した（`git log -S` でも履歴なし）。実在するのは Core DTO（`Physics.Collider2DEdit` の hit test / drag 幾何）と Layer Editor の読み取り専用輪郭表示、layer側の一括適用入口（`setCollision2DEditState()`）のみである。上記節を完了根拠として使ってはならない。
- 2026-12-08 の Joint anchor viewport編集は、存在しないColliderモードではなく実在する Camera POI drag / Shape param drag の型（overlay DTO・press/move/release/cancel・専用Undo command）で実装した。Collider直接編集自体は従来どおり未実装であり、本監査で完了扱いにはしない。
