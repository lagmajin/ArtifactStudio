# MILESTONE: 時間履歴スロットの明示的解放（#03）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §3-3
**優先度:** 効果 高 / コスト S

## 1. 目的

レイヤーの追加・削除・ID 変更時に GPU 時間履歴スロットを解放し、8 回の入替で時間系エフェクトが黙って劣化する問題を解消する。

## 2. 現状（静的事実）

- `Artifact/include/Render/ArtifactRenderLayerPipeline.ixx:292-302`: `invalidateLayerHistory()` / `invalidateAllLayerHistory()` を公開。
- `Artifact/src/Render/ArtifactRenderLayerPipeline.cpp:1391-1392`: `kMaxLayerHistorySlots = 8` で固定。
- 同 `:3454-3479`: レイヤーキーごとにスロットを永続確保し、満杯なら false を返す（bounded backpressure）。
- 同 `:3537-3557`: 解放処理は実装済み。
- 本番の呼び出しは `Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerGpuPasses.cpp:1877`（`layerHistoryView()`）と `:1941`（`recordLayerFrame()`）のみで、無効化呼び出しはゼロ。
- `docs/` 全体で `invalidateLayerHistory|layerHistory_|temporalLayerKey` の記載は 0 件。

## 3. スコープ

### 対象

- レイヤー削除／コンポジション切替／再読み込み時の個別スロット無効化
- スロット枯渇時の診断出力（デバッグカテゴリのみ、ホットパスでは文字列生成しない）
- 既存の 8 スロット上限契約の維持

### 非対象

- プールサイズの拡張
- 時間系エフェクト自体のアルゴリズム変更

## 4. 実装フェーズ

### Phase 1: 呼び出しタイミングの確定

1. レイヤー削除、コンポ切替、プロジェクト再読込の既存イベント経路を列挙
2. 新規シグナル／スロットを追加せず、既存のサービス／コマンド経路から無効化を呼ぶ

### Phase 2: 配線

1. 対象レイヤーのキーで `invalidateLayerHistory()` を呼ぶ
2. コンポ全体破棄時は `invalidateAllLayerHistory()` を呼ぶ
3. 無効化後は次のフレームでスロットが再利用できることを確認

### Phase 3: 検証

1. レイヤーを 10 回追加／削除しても履歴が有効なままであること
2. スロット枯渇時に CPU フォールバックへ落ちないこと

## 5. 受入条件

- [ ] レイヤー削除後にスロットが再利用される
- [ ] 10 回の追加／削除でエフェクト品質が劣化しない
- [ ] コンポ切替時に古い履歴が残らない
- [ ] ホットパスで新規の文字列・コンテナ確保がない

## 6. リスク

- 無効化タイミングが早すぎると、まだ描画中のフレームの履歴を消す
- 既存イベント経路が間接的で、どこから呼ぶかを誤ると配線漏れが残る

## 7. 見積

Phase 1: 3h / Phase 2: 3–5h / Phase 3: 3h → 合計 9–11h

## 8. 未検証・要確認

- レイヤー削除を扱うコマンドが Undo スタック上でどの順序で呼ばれるか
- オフライン Render Queue 経路でも同じ無効化が必要か
