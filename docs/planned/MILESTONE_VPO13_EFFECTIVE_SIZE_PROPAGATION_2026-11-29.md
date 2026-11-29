# MILESTONE: 実解像度のエンコーダ／HTML への伝播（VPO13）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/VP_OFFLINE_RENDER_NEW_IDEAS_2026-11-29.md` §2.3
**優先度:** 効果 中 / コスト M

## 1. 目的

解像度プリセット（Half/Third/Quarter）や ROI クロップを指定したとき、動画と HTML プレイヤーが実際のフレームサイズと一致するようにする。

## 2. 現状（静的事実）

- `Artifact/src/Render/ArtifactRenderQueueService.cpp:10833-10836`: `effectiveJob` がジョブをコピーするが `resolutionWidth/Height` を更新しない。
- 同 `:10960-10992`: `effectiveOutputSize()` がコンポサイズ・crop rect・resolutionPreset から実サイズを計算する。
- 同 `:10940-10944`: 動画 backend は未修正の `job` から作られる（`backendJob = job`）。
- `Artifact/src/Render/ArtifactRenderQueueEncoder.cpp:839-840,982-983`: native / pipe encoder が未修正フィールドから幅高を設定。
- `ArtifactRenderQueueService.cpp:11119-11124`: HTML player も元の `job.resolutionWidth/Height` を宣言。
- `docs/spec/SPEC_RENDER_QUEUE_SELECTIVE_2026-07-31.md:173-182` は `applyResolutionPreset()` を規定するが実装が無い。`MILESTONE_TEXT_ANIMATOR_COMPLEX_SCRIPT_VERTICAL_2026-06-12.md:10` は `Custom` に逃がす回避策。

## 3. スコープ

### 対象

- `applyResolutionPreset()` を実装し、effectiveJob へ実サイズを書き戻す
- 動画 backend／encoder／HTML player が effectiveJob を使う
- フレーム側とメタデータ側のサイズ一致を検証

### 非対象

- 新しい解像度プリセット
- クロップ UI の変更

## 4. 実装フェーズ

### Phase 1: 書き戻し

1. `effectiveOutputSize()` の結果を `effectiveJob` に反映
2. job の `resolutionPreset` は保持したまま、実サイズを別フィールドで持つ
3. Custom 指定時は従来どおり

### Phase 2: 伝播

1. backend / encoder / HTML の 3 箇所を effectiveJob へ切り替え
2. メタデータの fps / timecode も同じジョブから取得
3. 既存 spec との差分を文書化

### Phase 3: 検証

1. Half 指定で 1920x1080 → 960x540 の動画が出る
2. HTML player の宣言が 960x540
3. クロップ時もフレームと一致

## 5. 受入条件

- [ ] 実サイズが全経路で一致
- [ ] Custom が回帰しない
- [ ] メタデータがフレームと一致
- [ ] ジョブ JSON に追加情報が保存される

## 6. リスク

- `resolutionPreset` と実サイズの二重管理で食い違う
- 既存の HTML テンプレートが固定サイズを期待している

## 7. 見積

Phase 1: 4h / Phase 2: 8–12h / Phase 3: 5h → 合計 17–21h

## 8. 未検証・要確認

- `SPEC_RENDER_QUEUE_SELECTIVE_2026-07-31.md` の `applyResolutionPreset()` 契約をそのまま実装してよいか
- 既存 HTML player のテンプレート位置
