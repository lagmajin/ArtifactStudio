# MILESTONE: SSGI 履歴のカット／シーク時リセット（VPO05）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/VP_OFFLINE_RENDER_NEW_IDEAS_2026-11-29.md` §2.2
**優先度:** 効果 高 / コスト S

## 1. 目的

カメラカット、シーク、レイヤー変更のあとで SSGI の時間履歴をクリアし、前フレームの間接光がゴーストとして残らないようにする。

## 2. 現状（静的事実）

- `Artifact/include/Render/ArtifactRenderLayerPipeline.ixx:274`: `resetScreenSpaceGlobalIlluminationHistory()` を宣言。
- `Artifact/src/Render/ArtifactRenderLayerPipeline.cpp:3399-3403`: `screenSpaceGIHistoryValid_` をクリアする実装。
- 他の無効化はテクスチャ resize/recreation（`:3118,3131`）のみで、本番呼び出しはゼロ。
- `Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerFrameExecution.cpp:4578-4585` は `temporalAccumulation` を有効にして dispatch する。
- `MILESTONE_NFP22_GI_SETTINGS_EXPOSURE_2026-11-29.md` は setter/UI の有効化、`MILESTONE_NFP21` は albedo/emission の話で、履歴リセットは扱わない。

## 3. スコープ

### 対象

- カメラカット検出時にリセットを呼ぶ
- シーク（非連続フレーム移動）時にリセットを呼ぶ
- コンポ／レイヤー構成変更時にリセットを呼ぶ
- リセット理由を列挙値で保持（文字列は UI 側で生成）

### 非対象

- SSGI アルゴリズム／denoise の変更
- GI 設定 UI（NFP22 の範囲）

## 4. 実装フェーズ

### Phase 1: 検出

1. 既存のカメラ／再生状態から「連続性が切れた」判定を 1 か所で行う
2. 新規シグナル／スロットを追加せず、既存のフレーム実行経路から判定
3. 理由 enum を定義

### Phase 2: 呼び出し

1. 判定時に `resetScreenSpaceGlobalIlluminationHistory()` を呼ぶ
2. リセット直後のフレームで履歴が無効であることを確認
3. オフライン Render Queue にも同じ判定を適用（設定の有無を確認）

### Phase 3: 検証

1. カメラをカットした瞬間にゴーストが消える
2. 通常再生では履歴が維持される
3. シーク後に前フレーム色が出ない

## 5. 受入条件

- [ ] 3 トリガでリセットが呼ばれる
- [ ] 通常再生でゴーストが出ない
- [ ] ホットパスで文字列を生成しない
- [ ] GI が無効のときは何もしない

## 6. リスク

- 誤検出で毎フレームリセットされ、GI が畳み込まれない
- Render Queue 側で renderer インスタンスが異なり、リセット対象を取り違える

## 7. 見積

Phase 1: 4h / Phase 2: 3–4h / Phase 3: 3h → 合計 10–11h

## 8. 未検証・要確認

- カメラカットをどう検出するか（active camera ID の変化で足りるか）
- GI が無効なフレームでリセット API を呼んでよいか
