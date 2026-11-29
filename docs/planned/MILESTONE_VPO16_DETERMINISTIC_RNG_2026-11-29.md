# MILESTONE: フレーム／ジョブ key による RNG 決定性（VPO16）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/VP_OFFLINE_RENDER_NEW_IDEAS_2026-11-29.md` §2.4
**優先度:** 効果 高 / コスト M

## 1. 目的

状態を持つノイズ系エフェクトの結果を、プレビュー／RAM キャッシュ／オフライン書き出しで再現できるようにする。同じフレームを何回評価しても同じ絵になる。

## 2. 現状（静的事実）

- `Artifact/src/Effects/Rasterizer/DataMoshEffect.cpp:33`: `std::mt19937 rng_{42}` をメンバとして永続保持。
- 同 `:31`: ブロック列 `blocks_` も永続。`:43-55`: `applyCPU()` ごとにブロックを aging し RNG を消費するため、評価回数で結果が変わる。
- `EffectContext` から再シードする処理は無い。
- 対して `Artifact/src/Effects/Rasterizer/GlitchEffect.cpp:39` は `context_.compositionFrame + seed_` で再シードする。
- オフラインは `ArtifactRenderQueueService.cpp:8896,4369-4371` で新規クローンを評価し、プレビューは `ArtifactCompositionRenderControllerGpuPasses.cpp:1483-1501` で実レイヤーを評価する。
- `RANDOM_HELPER_PROPOSAL_2026-06-16.md` は RNG ヘルパの統一で、エフェクトごとのフレーム状態契約は無い。

## 3. スコープ

### 対象

- `EffectContext` に決定性 key（composition frame / layer id / effect id / seed）を渡す
- 状態保持型エフェクトが key から RNG を再シードする契約
- 既存 `GlitchEffect` の方式を共通ヘルパへ切り出す
- ブロック列などの内部状態も key から再構成可能にする

### 非対象

- 全エフェクトの RNG を一括置換（まず状態保持型から）
- 乱数列の品質向上

## 4. 実装フェーズ

### Phase 1: key 契約

1. 決定性 key の構成を 1 か所で定義（文字列はフレーム外で生成）
2. `EffectContext` に整数の key と seed を追加
3. 既存コンテキスト生成箇所をすべて更新

### Phase 2: エフェクト側

1. `DataMoshEffect` が key から再シードするように変更
2. `blocks_` の初期化を key 依存にする
3. `GlitchEffect` を共通ヘルパへ切り替え

### Phase 3: 検証

1. 同じフレームを 2 回評価して画像が一致
2. 別フレームでは異なる絵になる
3. プレビューとオフラインの画像が一致（許容差付き）

## 5. 受入条件

- [ ] 再評価で結果が変わらない
- [ ] プレビュー／オフラインが一致
- [ ] 影響範囲のエフェクトが一覧化される
- [ ] ホットパスで乱数エンジンを再確保しない

## 6. リスク

- 内部状態を key から再構成すると、時間発展を意図した演出が壊れる
- 既存プロジェクトの見た目が変わる（互換モードが必要になる可能性）

## 7. 見積

Phase 1: 5h / Phase 2: 10–14h / Phase 3: 7h → 合計 22–26h

## 8. 未検証・要確認

- 時間発展を必要とするエフェクトのリスト
- 互換モード（旧挙動）を残すかどうか
