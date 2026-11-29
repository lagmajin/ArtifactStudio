# MILESTONE: RotationTurns の編集露出（#25）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §2.2
**優先度:** 効果 中 / コスト S

## 1. 目的

回転を「765°」ではなく「2 周 + 45°」で読めるようにし、ループするスピンの編集を分かりやすくする。値型は既に存在する。

## 2. 現状（静的事実）

- `ArtifactCore/include/Geometry/RotationTurns.ixx:38-63`: 周回数と角度を持つ値型（合計角度の正規化を含む）を実装。
- `ArtifactCore/include/Animation/AnimatableTransform3D.ixx:36,81-84,112-115`: 回転を素の float（度）としてのみ保持。
- `RotationTurns` の利用箇所はアプリ側に存在しない。
- `MILESTONE_CPPM_IMPLEMENTATION_TO_CPP_CLANG_SCCACHE_2026-10-21.md:744-747`, `MILESTONE_FAST_TEST_SUITES_AND_UI_VISUAL_REGRESSION_2026-10-06.md:234-236`, `MILESTONE_INDEPENDENT_FUNCTION_TESTS_2026-10-16.md:494` はビルド／テスト記録のみ。

## 3. スコープ

### 対象

- レイヤー／キーフレームの回転値を `RotationTurns` として編集する UI
- 既存 float 度との相互変換（読み書きとも同一値）
- 保存／再読込の往復

### 非対象

- 既存の回転アニメーション挙動の変更
- 3D 回転のクォータニオン化

## 4. 実装フェーズ

### Phase 1: 変換契約

1. `RotationTurns` ↔ float 度の変換を 1 か所で定義
2. 負の周回数／360° ちょうどの扱いを確定
3. キーフレーム境界で値が跳ねないことを確認

### Phase 2: UI

1. 既存プロパティ行に「周回数」入力を追加（transform グループのみ、AGENTS.md 準拠）
2. 合計角度を読み取り専用で表示
3. 手入力とスライダーの両方に対応

### Phase 3: 検証

1. 「2 周 + 45°」が 765° として保存される
2. 765° の既存キーが「2 周 + 45°」と表示される
3. Undo / Redo が往復する

## 5. 受入条件

- [ ] 周回数と角度が独立して編集できる
- [ ] 既存 float 値と往復変換できる
- [ ] タイムライン左ペインのグループ追加ルールを守っている
- [ ] 新規シグナル／スロットなし

## 6. リスク

- 360° 境界で「1 周 + 0°」と「0 周 + 360°」が揺れる
- 既存のキーフレーム補間がTotal度を前提としているため、表現だけ変えても値は同じである点を誤解される

## 7. 見積

Phase 1: 2h / Phase 2: 4–6h / Phase 3: 2h → 合計 8–10h

## 8. 未検証・要確認

- タイムライン左ペインに新しい行を追加してよいか（Transform のみの制約に留意）
- 既存のプロパティパス命名規則
