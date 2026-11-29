# MILESTONE: 定規単位と原点モードの描画反映（VPO02）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/VP_OFFLINE_RENDER_NEW_IDEAS_2026-11-29.md` §2.1
**優先度:** 効果 中 / コスト S

## 1. 目的

既に型と setter がある「パーセント単位」「原点モード」を、実際の定規描画と UI へ反映する。現在は状態だけが更新され、表示は `px` 固定。

## 2. 現状（静的事実）

- `Artifact/include/Widgets/Render/ArtifactCompositionRenderController.ixx:283-284,345-348`: `ViewportRulerUnit { Pixels, Percent }` と `ViewportOriginMode { TopLeft, Center, BottomLeft }`、setter/getter を宣言。
- `Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerViewportSettings.cpp:89-113`: setter は状態更新とキャッシュ無効化のみ。
- `Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerOverlays.cpp:3112-3117`: 描画は `QStringLiteral("px")` と VP 由来の原点をハードコード。
- `ArtifactViewMenu.cpp:1181,2233-2234`: 定規の表示／非表示だけを切り替え、単位・原点の呼び出し箇所ゼロ。
- `SPEC_VIEWPORT_RULER_SCALE_OVERLAY_2026-07-31.md` は将来の拡張可能な定規マネージャを提案するが、既存 2 enum の配線は未計画。

## 3. スコープ

### 対象

- Percent 選択時に座標をコンポサイズで割って表示
- 3 つの原点モードで目盛り起点を切り替え
- 既存 VP メニューに単位／原点の選択を追加

### 非対象

- mm/cm などの新単位（SPEC の将来計画）
- 定規マネージャの再設計

## 4. 実装フェーズ

### Phase 1: 描画

1. 定規描画で現在の unit/origin を読む
2. Percent は `x / compWidth * 100` で計算し、ラベルに `%` を付ける
3. 原点ごとの基準点と符号を 1 か所で定義

### Phase 2: UI と保存

1. 既存メニューに 2 つの列挙選択を追加（新規 signals 禁止）
2. 既存設定へ保存／再読込
3. 既定は Pixels / TopLeft で従来表示を維持

### Phase 3: 検証

1. Percent で 50% が中心に出る
2. Center 原点で中央から +/- が出る
3. 既定値で画像が変わらない

## 5. 受入条件

- [ ] 2 enum が描画に反映される
- [ ] UI から変更できる
- [ ] 保存／再読込が往復する
- [ ] フレーム中に文字列生成を増やさない

## 6. リスク

- 原点変更でマウス座標表示との対応が壊れる
- Percent の丸めで目盛りが揺れる

## 7. 見積

Phase 1: 3h / Phase 2: 3h / Phase 3: 2h → 合計 8h

## 8. 未検証・要確認

- 現在のマウス座標表示がどの原点を前提にしているか
- 既存の定規オーバーレイが renderer DTO 経由かどうか
