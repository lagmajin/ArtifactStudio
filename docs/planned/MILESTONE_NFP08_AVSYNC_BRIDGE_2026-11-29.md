# MILESTONE: AVSyncBridge の再生サービス接続（#08）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §3-8
**優先度:** 効果 高 / コスト M

## 1. 目的

既に実装されている音声／映像のドリフト補正を実際の再生へ接続し、長時間再生の音ズレを自動修正する。

## 2. 現状（静的事実）

- `Artifact/src/AVSync/AVSyncBridge.cpp:43`: 構築、`:56`: `syncFrame()`、`:87`: `setDriftCompensationEnabled()`、`:104`: しきい値、`:121`: 平滑係数を実装。
- 同 `:67-68`: `AudioClockProvider::reportAudioTime()` / `reportVideoTime()` を呼ぶ。
- `Artifact/` 全体を grep すると、利用箇所はモジュール宣言（`include/AVSync/AVSyncBridge.ixx:18-25`）と CMake 登録（`cmake/ArtifactSources.cmake:69,813`）のみ。
- `Artifact/src/Service/ArtifactPlaybackService.cpp:919-933`: 生の clock lambda を controller / engine へ渡すだけで、Bridge は使わない。
- `docs/bugs/AUDIO_PLAYBACK_SYSTEM_ISSUES_2026-03-27.md:115,230` は一般的な要望で、孤立の指摘は無い。

## 3. スコープ

### 対象

- `ArtifactPlaybackService` から `AVSyncBridge` を生成し、再生開始／停止のライフサイクルに載せる
- 既存 clock lambda を Bridge 経由へ置き換え
- ドリフト補正の有効／しきい値／平滑係数を設定から渡す

### 非対象

- 新しいクロック源の追加
- 音声再生エンジン自体の変更
- オフライン書き出しの A/V 同期（`MILESTONE_UNIFIED_AUDIO_VIDEO_RENDER_OUTPUT_2026-03-28.md` の範囲）

## 4. 実装フェーズ

### Phase 1: 接続

1. `ArtifactPlaybackService` の再生開始で Bridge を生成
2. 既存の audio/video time 報告を Bridge へ集約
3. `syncFrame()` の戻り値を再生位置補正へ反映

### Phase 2: 設定の露出

1. 既存の再生／オーディオ設定に 3 値を追加（新規シグナル禁止）
2. 保存／再読込の往復
3. 既定値では現状と同じ挙動にする

### Phase 3: 検証

1. 長時間再生（10 分以上）でドリフトが収束すること
2. シーク直後に過剰補正が出ないこと
3. 補正 Off で従来どおり

## 5. 受入条件

- [ ] `syncFrame()` が本番再生から呼ばれる
- [ ] ドリフトがしきい値内に収まる
- [ ] シーク／一時停止／再開で発振しない
- [ ] 補正 Off の挙動が従来どおり
- [ ] フレーム中に文字列・コンテナを生成しない

## 6. リスク

- 報告元が 2 系統あるため、どちらを基準にするかを誤ると逆方向へ補正する
- 既存 clock lambda を残したまま二重報告になる可能性

## 7. 見積

Phase 1: 8–12h / Phase 2: 4–6h / Phase 3: 6h → 合計 18–24h

## 8. 未検証・要確認

- `AudioClockProvider` の実体が再生サービス内で一意か
- `syncFrame()` の戻り値（microseconds）をどの再生位置へ反映するか。再生サービス側の既定挙動も要確認
