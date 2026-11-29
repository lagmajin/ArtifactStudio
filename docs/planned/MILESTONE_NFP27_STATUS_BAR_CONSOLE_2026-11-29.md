# MILESTONE: ステータスバー Console 項目の配線（#27）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §2.2
**優先度:** 効果 中 / コスト S

## 1. 目的

ログのエラー／警告数を、プロジェクト名表示を壊さずにステータスバーの Console 項目へ表示する。

## 2. 現状（静的事実）

- `Artifact/src/Widgets/ArtifactStatusBar.cpp:311`: `setConsoleSummary(errors, warnings)` を実装し、`Item::Console` のラベルを更新する。
- `Artifact/src/AppMain.cpp:7706-7708`: 「Console 項目が配線されるまで既存 project text を使う」というコメント付きで `setProjectText("Logs: xE yW")` を呼ぶ。
- 同 `:7826-7833`: 実際の `LogAddedEvent` / `LogsClearedEvent` がその project text を上書きする。
- 結果として Console ラベルは `LOGS: 0E 0W` のままで、プロジェクト表示がログで汚れる。
- `MILESTONE_STATUSBAR_DESIGN_AUDIT_2026-07-04.md` は一般的な error indicator に触れるが、この誤配線は指摘していない。

## 3. スコープ

### 対象

- `setConsoleSummary()` を既存ログイベント経路から呼ぶ
- `setProjectText()` を本来のプロジェクト／コンポ情報表示へ戻す
- ログクリア時に 0 へ戻す

### 非対象

- ステータスバーの項目追加／並べ替え
- ログ出力側の変更

## 4. 実装フェーズ

### Phase 1: 呼び出しの差し替え

1. `AppMain.cpp:7706-7708` の `setProjectText()` を `setConsoleSummary()` へ変更
2. 既存イベントハンドラ（`:7826-7833`）からも同じ setter を呼ぶ
3. コメントを実状に合わせて更新

### Phase 2: 表示の整理

1. `setProjectText()` はプロジェクト名／コンポ名のみに戻す
2. カウント更新をフレーム中に文字列整形しない（イベント時のみ）
3. クリア時に 0E 0W へ戻ること

### Phase 3: 検証

1. エラーを 1 件出して Console が 1E 0W になる
2. ログクリアで 0E 0W に戻る
3. プロジェクト名がログに上書きされない

## 5. 受入条件

- [ ] Console 項目が実カウントを表示する
- [ ] プロジェクト表示が維持される
- [ ] クリア時にリセットされる
- [ ] 新規シグナル／スロットなし

## 6. リスク

- 既存の project text を期待するコード／テストがある
- イベントが高頻度で飛ぶと文字列整形が増える

## 7. 見積

Phase 1: 1–2h / Phase 2: 2h / Phase 3: 1h → 合計 4–5h

## 8. 未検証・要確認

- `setProjectText()` の他の呼び出し箇所
- ログカウントの更新がどのスレッドで行われるか
