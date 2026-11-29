# MILESTONE: テンプレートパラメータの書き戻し（#17）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §3-17
**優先度:** 効果 高 / コスト M

## 1. 目的

Inspector のテンプレートパラメータ欄で入力した変更が捨てられず、テンプレートドキュメント／レイヤーへ保存されるようにする。

## 2. 現状（静的事実）

- `Artifact/src/Widgets/ArtifactTemplateParametersWidget.cpp:24-26`: ツリーを編集可能に設定。
- 同 `:58-75` / `:84-87`: 編集後の `parameters()` / `document()` を返す getter を実装。
- `Artifact/src/Widgets/ArtifactInspectorWidget.cpp:1989-2019`: `setParameters()` / `setDocument()` を呼ぶだけで、getter を読む箇所が無い。
- 結果としてユーザー入力が次の refresh で失われる。
- `MILESTONE_MOTION_GRAPHICS_TEMPLATE_2026-06-01.md:96` は表示・編集が済みと記述し、書き戻し経路の欠落は指摘していない。

## 3. スコープ

### 対象

- Inspector から `parameters()` / `document()` を読み、既存のテンプレート更新サービスへ反映
- 編集を 1 Undo にまとめる
- 保存／再読込で値が往復する

### 非対象

- テンプレート自体の新規作成 UI
- レイヤーコンポーネント由来プロパティの一般公開（AGENTS.md の禁止事項）

## 4. 実装フェーズ

### Phase 1: 変更検出

1. 編集前の値をスナップショットとして保持
2. 編集完了（フォーカス離脱／Enter）時に getter を読む
3. 値が変わったときだけ service 更新を呼ぶ

### Phase 2: 反映と Undo

1. 既存のテンプレート更新コマンドへ渡す（新規 signals は禁止）
2. 変更を 1 Undo にまとめる
3. refresh 時に書き戻した値が表示される

### Phase 3: 検証

1. パラメータ変更→保存→再読込で値が残る
2. Undo / Redo が往復する
3. 変更していないときに不要な更新が走らない

## 5. 受入条件

- [ ] Inspector の編集がドキュメントへ反映される
- [ ] 保存／再読込で値が残る
- [ ] 1 Undo で戻る
- [ ] 不要な更新が発生しない
- [ ] QtCSS / `QColorDialog` を追加していない

## 6. リスク

- `document()` が所有権付きポインタを返す場合、寿命を誤ると use-after-free
- 編集途中の入力を即座に書き戻すと、途中値が Undo スタックを汚す

## 7. 見積

Phase 1: 3h / Phase 2: 5–7h / Phase 3: 3h → 合計 11–13h

## 8. 未検証・要確認

- `document()` の戻り値型と所有権
- 既存テンプレート更新コマンド／サービスの名前
