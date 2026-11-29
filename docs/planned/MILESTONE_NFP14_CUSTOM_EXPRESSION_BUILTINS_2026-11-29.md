# MILESTONE: カスタム式関数レジストリの公開（#14）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §3-14
**優先度:** 効果 中 / コスト S

## 1. 目的

スクリプトやプラグインから式評価器へドメイン関数を追加できるようにする。標準関数表を書き換えずに、プロジェクト固有の関数を使えるようにする。

## 2. 現状（静的事実）

- `ArtifactCore/include/Script/Engine/Func/BuiltinManager.ixx:42-61`: `registerFunction()` / `removeFunction()` / `callFunction()` / `listFunctions()` を持つ完全なレジストリ。
- `Artifact/` 全体で `import Script.Builtin.Manager;` の利用箇所がゼロ。
- `ArtifactCore/src/Script/Expression/ExpressionEvaluator.cpp:633-689`: クローズドな標準関数表をハードコードし、レジストリへの橋渡しが無い。
- `MILESTONE_EXPRESSION_ENGINE_COMPLETION_2026-08-08.md` 等は AE 標準関数の完成／互換で、ホスト側の関数追加は未計画。

## 3. スコープ

### 対象

- `ExpressionEvaluator` が `BuiltinManager` を参照して関数を解決する経路
- 登録／解除の API をスクリプト／プラグインから呼べるようにする
- 名前衝突時の優先順位（標準関数 vs カスタム関数）

### 非対象

- 標準関数表の拡充（`MILESTONE_EXPRESSION_STDLIB_COMPATIBILITY_2026-04-18.md` の範囲）
- 式言語の構文変更
- UI からの関数登録画面

## 4. 実装フェーズ

### Phase 1: 橋渡し

1. `ExpressionEvaluator` の関数解決で `BuiltinManager` を参照
2. 標準関数を先に引き、未解決ならカスタムへ（またはその逆を明文化）
3. 未登録関数のエラーをそのまま維持

### Phase 2: 登録 API

1. 既存スクリプト API へ `registerFunction` / `removeFunction` を露出
2. プラグイン初期化時に登録できるエントリを追加（既存フックを利用）
3. 登録内容の寿命をプロジェクト／セッションで定義

### Phase 3: 検証

1. カスタム関数が式から呼べる
2. 解除すると未定義エラーへ戻る
3. 標準関数と同名でも意図した優先順位になる

## 5. 受入条件

- [ ] 式評価器がレジストリを参照する
- [ ] 登録した関数が呼べる
- [ ] 解除が効く
- [ ] 既存の標準関数が回帰しない
- [ ] 関数検索がフレーム中にコンテナを生成しない

## 6. リスク

- 式評価がホットパスで呼ばれるため、関数の動的解決が遅くなる
- 登録関数がプロジェクト保存されず、再読込で消える

## 7. 見積

Phase 1: 4h / Phase 2: 6–8h / Phase 3: 3h → 合計 13–15h

## 8. 未検証・要確認

- `BuiltinManager` の所有権（シングルトンか注入か）
- スクリプト API からの呼び出しが UI スレッドかどうか
