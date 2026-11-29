# MILESTONE: オーディオからキーフレームへの焼き込み（#11）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §3-11
**優先度:** 効果 高 / コスト M

## 1. 目的

AE の「Convert Audio to Keyframes」相当を、既存の Core API をタイムラインへ接続するだけで実現する。ライブな音声バインディングなしで、編集可能なオーディオ駆動アニメーションが作れる。

## 2. 現状（静的事実）

- `ArtifactCore/src/Animation/KeyframeEditingTools.cpp:248-318`: `audioToKeyframes()` が `AudioSegment` の RMS / peak をキーフレーム列へ変換。
- 宣言: `ArtifactCore/include/Animation/KeyframeEditingTools.ixx:71-79`。
- `Artifact/` に `import Animation.KeyframeEditingTools;` が無く、タイムライン／アニメーションメニューからの呼び出しも無い。
- `MILESTONE_BEHAVIOR_DRIVEN_PROPERTY_MOTION_2026-07-05.md` はライブ音声バインディングで、焼き込みは別機能。

## 3. スコープ

### 対象

- オーディオレイヤーを選択して実行するメニュー／コンテキスト操作
- RMS / peak、スムージング、しきい値スケールの設定
- 生成結果を既存のキーフレーム編集経路（コピー／ペースト／Undo）へ載せる

### 非対象

- リアルタイム音声リアクティブ（`MILESTONE_BEHAVIOR_DRIVEN_PROPERTY_MOTION_2026-07-05.md` の範囲）
- ビート検出自体（`MILESTONE_AUTO_SUGGESTION_2026-06-02.md` の範囲）

## 4. 実装フェーズ

### Phase 1: サービス経由の公開

1. `ArtifactProjectService` または既存のアニメーションサービスから `audioToKeyframes()` を呼ぶ薄い API を追加
2. オーディオレイヤーと対象プロパティを引数で受ける
3. 生成結果を 1 Undo にまとめる（既存 MacroUndoCommand を再利用）

### Phase 2: UI

1. タイムライン／アニメーションメニューに「オーディオをキーフレームへ変換」を追加
2. 設定ダイアログは既存ダイアログ基盤のみ（QtCSS 追加なし）
3. 新規シグナル／スロットは追加せず既存コマンド経路を使う

### Phase 3: 検証

1. 短い WAV でキーが生成される
2. Undo / Redo、保存／再読込が往復する
3. オーディオが無いレイヤーでクラッシュしない

## 5. 受入条件

- [ ] メニューから実行してキーフレームが作られる
- [ ] RMS / peak の選択が結果に反映される
- [ ] 1 Undo で戻る
- [ ] オーディオレイヤー以外を選んでも安全に拒否される
- [ ] ホットパスで音声デコードを毎フレーム走らせない（実行時のみ）

## 6. リスク

- 長い音声でキー数が膨大になり、タイムライン描画が遅くなる
- サンプルレートとコンポ FPS の換算を誤ると位相がずれる

## 7. 見積

Phase 1: 4–6h / Phase 2: 6–10h / Phase 3: 4h → 合計 14–20h

## 8. 未検証・要確認

- `AudioSegment` をアプリ側でどう取得するか（アセット ID からの解決）
- キー間引き（しきい値以上のみ採用）の既定値
