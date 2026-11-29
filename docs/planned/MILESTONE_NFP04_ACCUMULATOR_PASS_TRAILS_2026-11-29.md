# MILESTONE: AccumulatorPass の実利用（トレイル／長時間露光）（#04）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §3-4
**優先度:** 効果 中 / コスト S

## 1. 目的

既に完成している GPU フィードバック compute パスを、レイヤーの軌跡／残像／長時間露光として実際に呼べるようにする。新規シェーダ開発なしで演出の幅が広がる。

## 2. 現状（静的事実）

- `Artifact/src/Render/ArtifactAccumulatorPass.cpp:19-34`: `InputGain` / `Feedback` / `Decay` / `BlendMode` を持つ HLSL compute を埋め込み。
- 同 `:46-61`: バッファ・PSO を構築。
- 同 `:64-70`: `apply()` を実装。
- `Artifact/` 全体を grep すると、`include/Render/ArtifactAccumulatorPass.ixx` の宣言と CMake 登録（`cmake/ArtifactSources.cmake:405,1139`）以外に参照なし。
- `docs/` 全体で `AccumulatorPass` は `.cppm`→`.cpp` 移行記録（`MILESTONE_CPPM_IMPLEMENTATION_TO_CPP_CLANG_SCCACHE_2026-10-21.md:3544-3546`）のみ。

## 3. スコープ

### 対象

- `AccumulatorPass::apply()` の呼び出し経路（プレビュー GPU パス）
- `Feedback` / `Decay` / `InputGain` のレイヤープロパティ公開
- リセット（履歴クリア）操作

### 非対象

- シェーダ／PSO の新規開発
- オフライン Render Queue での時間積分（まずプレビューで契約を確定）

## 4. 実装フェーズ

### Phase 1: 最小配線

1. 既存の 3D/2D 合成後に `apply()` を 1 回呼ぶ経路を追加
2. 現状フレームと前フレームの SRV を接続
3. 既定パラメータは「効果なし（Feedback=0）」とし、既存出力を変えない

### Phase 2: プロパティ公開

1. レイヤー／コンポジションの既存プロパティグループに 3 値を追加
2. リセットは既存の無効化 API 経路を再利用（新規シグナル禁止）
3. 保存／再読込の往復

### Phase 3: 検証

1. 静止カメラで残像が出ないこと
2. 移動レイヤーで軌跡が出ること
3. 長時間再生で累積が発散しないこと

## 5. 受入条件

- [ ] `apply()` が本番描画から呼ばれる
- [ ] 既定値で既存画像が変わらない
- [ ] プロパティ変更がリアルタイムに反映される
- [ ] リセットで履歴が消える
- [ ] フレーム中のテクスチャ再確保がない

## 6. リスク

- フィードバックバッファの ping-pong を誤ると前フレームが上書きされる
- 値の範囲を誤ると数フレームで白飛び／発散する

## 7. 見積

Phase 1: 4–6h / Phase 2: 5–8h / Phase 3: 4h → 合計 13–18h

## 8. 未検証・要確認

- `initialize()` の呼び出し箇所も現在存在しない可能性（要確認）
- 既存 `MILESTONE_MOTION_TRAIL_OVERLAY_2026-11-29.md` は編集オーバーレイであり、本件はレンダリング結果なので重複しない
