# MILESTONE: Color Constraints の評価・保存接続（#33）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §2.2
**優先度:** 効果 中 / コスト M

## 1. 目的

Color Science パネルの「Color Constraints」表を、編集できるが何も効かない装飾から、実際に評価・保存されるカラー QA ルールへ変える。

## 2. 現状（静的事実）

- `Artifact/src/Widgets/Color/ArtifactColorSciencePanel.cpp:1278-1296`: 5 列の Color Constraints 表（Enforce 列を含む）を構築。
- 同 `:1283`: UI 文言で `Rules are kept in-memory for now.` と明記。
- 同 `:1317-1362`: `colorRules_` の生成／同期。`:1615-1634`: add / remove / edit が vector を変更するのみ。
- 同 `:1636-1648`: “Snap to palette” は結果ラベルを書くだけで、画像へ反映されない。
- `ColorScienceManager` / レンダ経路にルールの消费者は存在しない。
- `docs/` 全体で `Color Constraints` / `colorRules` / `Snap Color` は 0 件（`MILESTONE_SCOPES_2026-06-16.md` はパネルを列挙するのみ）。

## 3. スコープ

### 対象

- ルールの保存形式（プロジェクト／コンポジションの既存 JSON 経路）
- ルール評価（対象色と operator / value の比較）と結果の可視化
- Enforce が有効なルールのみ適用

### 非対象

- 新しい色空間／LUT の実装
- 画像処理アルゴリズムの変更（評価と表示に留める）
- QtCSS / `QColorDialog` の新規使用

## 4. 実装フェーズ

### Phase 1: データ契約

1. ルールを既存の保存対象へ載せる（新規メタデータ機構を作らない）
2. 読み込み時に UI 表へ復元
3. 既定ではルール空・Enforce 無効

### Phase 2: 評価

1. ルール評価を純粋関数として追加（色は `FloatColor` 系の既存型）
2. 評価結果をパネル内の既存結果ラベル／既存ウィジェットへ表示
3. ルールが無い場合に何もしない

### Phase 3: 検証

1. ルールを追加して保存→再読込で残る
2. 違反する色にフラグが出る
3. Enforce オフでは評価されない

## 5. 受入条件

- [ ] ルールが保存／再読込される
- [ ] Enforce が有効なルールだけ評価される
- [ ] 既存のカラーサイエンス機能が回帰しない
- [ ] 新規シグナル／スロット、QtCSS、`QColorDialog` なし

## 6. リスク

- 保存先をどのレイヤー／プロジェクトに置くかで意味が変わる（グローバルかコンポ固有か）
- ルール評価をフレーム中に走らせるとコストがかかる

## 7. 見積

Phase 1: 4h / Phase 2: 8–12h / Phase 3: 4h → 合計 16–20h

## 8. 未検証・要確認

- 「Snap to palette」を実際の色変更に昇格させるか（今回は評価表示のみ）
- ルールの operator 一覧と意味
