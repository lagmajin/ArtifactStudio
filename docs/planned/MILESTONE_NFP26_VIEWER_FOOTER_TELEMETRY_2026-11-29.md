# MILESTONE: Composition Viewer フッターの実データ接続（#26）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §2.2
**優先度:** 効果 中 / コスト M

## 1. 目的

Layer Solo のフッターに表示されたままの `FPS: N/A` / `Mem: N/A` / `XY: -,-` / `Res: -` を、既に実装済みの setter 経由で実際の値に置き換える。

## 2. 現状（静的事実）

- `Artifact/include/Widgets/Render/ArtifactCompositionViewerFooter.ixx:23-29`: `setZoomLevel()` / `setMouseCoordinates()` / `setFPS()` / `setMemoryUsage()` / `setSelectedLayerInfo()` / `setResolutionInfo()` を公開。
- `Artifact/src/Widgets/Render/ArtifactCompositionViewerFooter.cpp:298-363`: 6 つの実装が存在。
- 同 `:147-153`: ラベルは固定プレースホルダ（N/A 等）のまま。
- `Artifact/src/Widgets/Render/ArtifactLayerEditorPanel.cpp:69-81`: `setRamPreviewStats()` のみを接続。
- 既存ドキュメント（`IMPLEMENTATION_PLAN_MULTI_VIEWPORT_2026-06-27.md:223` 等）はマルチペイン同期の文脈で言及するのみ。
- `Artifact/src/AppMain.cpp:8895-8937`: 同じ情報を計算している箇所が既に存在。

## 3. スコープ

### 対象

- 6 つの setter を既存データ源へ接続（新規シグナル／スロット禁止）
-  zoom は renderWidget の現在値、マウス座標は viewport 座標、FPS / Memory は既存計測、解像度はコンポ設定
- 複数ペインでは active pane の値を表示

### 非対象

- フッターのレイアウト／色の変更（QtCSS 追加禁止）
- 新しい計測処理の導入

## 4. 実装フェーズ

### Phase 1: データ源の確定

1. 6 項目それぞれの既存取得元を列挙
2. active pane の判定を既存サービスへ合わせる
3. 取得不能時の表示を N/A のまま維持

### Phase 2: 接続

1. `ArtifactLayerEditorPanel` の既存更新経路に setter 呼び出しを追加
2. マウス座標は既存の viewport イベント経由で渡す（新規イベント接続なし）
3. 更新頻度を抑え、文字列生成をフレームごとに繰り返さない

### Phase 3: 検証

1. ズーム操作がフッターに反映される
2. 再生中に FPS / メモリが更新される
3. ペイン切替で表示が入れ替わる

## 5. 受入条件

- [ ] 6 項目すべてが実値を表示する
- [ ] 未取得時は N/A に戻る
- [ ] 既存 `setRamPreviewStats()` が回帰しない
- [ ] ホットパスで文字列を生成しない

## 6. リスク

- 6 つの更新タイミングがバラバラだと表示がチラつく
- マルチペインで active でない pane の値が混ざる

## 7. 見積

Phase 1: 4h / Phase 2: 6–8h / Phase 3: 3h → 合計 13–15h

## 8. 未検証・要確認

- `AppMain.cpp:8895-8937` の計算がどのウィジェットへ渡されているか
- マウス座標の既存イベント経路
