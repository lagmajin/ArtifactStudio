# MILESTONE: オフライン 3D プリコンポの GPU resolver（VPO17）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/VP_OFFLINE_RENDER_NEW_IDEAS_2026-11-29.md` §2.4
**優先度:** 効果 中 / コスト M

## 1. 目的

プレビューで使っている 3D プリコンポの GPU resolver をオフライン描画でも使い、サムネイル QImage への回り道をなくす。

## 2. 現状（静的事実）

- プレビュー `Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerGpuPasses.cpp:1473-1481,1500`: resolver クロージャを `drawLayerForCompositionView()` へ渡す。
- `Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerLayerDrawing.cpp:3152-3166`: `is3D()` プリコンポに GPU card を描画。
- 同 `:3178-3192`: 無い場合は `childComp->getThumbnailAtFrame()` の QImage へフォールバック。
- オフライン `Artifact/src/Render/ArtifactRenderQueueService.cpp:7923-7927`: exported overload（`Artifact/src/Render/ArtifactCompositionViewDrawing.cpp:131-141`）を呼び、resolver 引数が無い。
- `MILESTONE_COLLAPSE_TRANSFORMATIONS_2026-11-28.md` は現状の resolver/thumbnail を Collapse フラグの前提として説明するだけで、Render Queue への export は計画していない。

## 3. スコープ

### 対象

- `drawLayerForCompositionView()` の exported overload に resolver を追加（既定 nullptr で互換）
- オフライン用の resolver を Render Queue 側で構築
- 子コンポの GPU surface を親 Render Target へ接続
- resolver が無い場合の QImage フォールバックを維持

### 非対象

- Collapse Transformations フラグ（`MILESTONE_COLLAPSE_TRANSFORMATIONS_2026-11-28.md` の範囲）
- 子コンポのカメラ意味論の変更

## 4. 実装フェーズ

### Phase 1: API

1. exported overload に resolver 引数を追加（呼び出し側を移行）
2. 既定 nullptr で既存動作を維持
3. GPU surface の寿命をフレーム境界で定義

### Phase 2: オフライン resolver

1. Render Queue で子コンポをオフスクリーン描画する resolver を実装
2. 3D プリコンポで GPU card を描画
3. 失敗時は従来のサムネイルへ戻す

### Phase 3: 検証

1. 3D プリコンポ入りのコンポが preview と近い
2. QImage ダウンロードが減る
3. 子コンポが無い場合は回帰しない

## 5. 受入条件

- [ ] オフラインでも resolver が渡る
- [ ] GPU 経路で描画される
- [ ] フォールバックが維持される
- [ ] フレーム中に QImage を作らない

## 6. リスク

- オフライン renderer の Render Target 切替が増え、深度状態が壊れる
- 子コンポのオフスクリーン RT が親と競合する

## 7. 見積

Phase 1: 5h / Phase 2: 14–20h / Phase 3: 8h → 合計 27–33h

## 8. 未検証・要確認

- resolver が返す SRV の形式（float / UNORM）と親パスの期待
- Collapse マイルストーンと実装順をどう揃えるか
