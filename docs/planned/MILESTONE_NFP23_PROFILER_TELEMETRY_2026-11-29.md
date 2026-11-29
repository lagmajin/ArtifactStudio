# MILESTONE: パフォーマンスプロファイラのテレメトリ実測接続（#23）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §2.2
**優先度:** 効果 中 / コスト L

## 1. 目的

出荷済みの Performance Profiler ドックで「未接続」表示になっている VRAM / Decode Cache / Generated Frames を、実際のオーナーから取得した値へ置き換える。

## 2. 現状（静的事実）

- `Artifact/src/Widgets/ArtifactPerformanceProfilerWidget.cpp:481-487`: VRAM / decoder カウンタが「オーナーが共通 snapshot API を出していない」旨をコメントで説明。
- 同 `:546-551`: `VRAM` / `Decode Cache` / `Generated Frames` を「未接続」として描画。
- 同 `:583`: 5 本のバーのうち 3 本に "Telemetry not connected" を描画。
- 同 `:596`: 同じ制限を UI 文言として表示。
- ドック登録は `Artifact/src/AppMain.cpp:7813-7821` に存在する（＝ユーザーが実際に開ける）。
- 既存ドキュメントには、これら 3 指標を本ウィジェットへ渡す計画なし。

## 3. スコープ

### 対象

- 3 指標の共通 snapshot 型と取得 API
- GPU texture cache / decoder / frame generator の各オーナーを snapshot  provider へ接続
- ウィジェット側の「未接続」プレースホルダを実測値表示へ変更

### 非対象

- 新しいプロファイリング用 GPU クエリの導入
- プロファイラ UI のレイアウト変更（既存行を流用）

## 4. 実装フェーズ

### Phase 1: snapshot 契約

1. 3 指標を保持する値型を定義（値型・固定容量、ホットパスでは参照のみ）
2. オーナーごとの getter を既存 API 経由で追加（新規 signals 禁止）
3. 取得できない場合は従来の「未接続」を維持

### Phase 2: 接続

1. ウィジェットが snapshot を読むように変更
2. 更新頻度をフレーム外（例: 500ms）に制限し、ホットパスへ影響しない
3. 単位・丸め・桁数を統一

### Phase 3: 検証

1. 実測値が既存デバッグ出力と一致
2. オーナーが無い環境で「未接続」に戻る
3. UI が 60fps 再生中も遅延しない

## 5. 受入条件

- [ ] 3 行が実測値を表示する
- [ ] 取得不能時に安全にプレースホルダへ戻る
- [ ] フレーム中にアロケーション／文字列整形がない
- [ ] 既存 2 行（Process RAM 等）が回帰しない

## 6. リスク

- snapshot 取得がロックを伴うとホットパスをブロックする
- オーナーの寿命がウィジェットより短く、ダングリング参照になる

## 7. 見積

Phase 1: 8–12h / Phase 2: 10–16h / Phase 3: 6h → 合計 24–34h

## 8. 未検証・要確認

- VRAM 使用量の正しい取得元（Diligent device か texture cache manager か）
- Decode Cache のヒット／ミス定義
