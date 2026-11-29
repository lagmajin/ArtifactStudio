# MILESTONE: 失敗フレームの元シーケンスへの再描画（VPO09）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/VP_OFFLINE_RENDER_NEW_IDEAS_2026-11-29.md` §2.3
**優先度:** 効果 高 / コスト M

## 1. 目的

「検出された失敗フレームを再描画」が元の出力シーケンスの欠損を本当に埋めるようにする。現在は別名ジョブへ書き出され、成功しても納品物が未完成のまま。

## 2. 現状（静的事実）

- `Artifact/src/Render/ArtifactRenderQueueService.cpp:7592-7597`: `rerenderFailedFrames()` がジョブを `FrameRangeMode::SelectedFrames` にして Pending へ戻す。
- 同 `:6654-6708`: `expandSelectedFrameRanges()` が `rangeJob.outputPath` を `<base>_f<start>-<end><suffix>` へ書き換える。
- 同 `:1641-1657`: `FailedFrameDetector::generateFramePath()` は末尾の `_<digits>` を外すが、writer（`:10286-10291`）は `completeBaseName()` をそのまま使う。
- 同 `:1608-1625`: 検証は `QImage` で、EXR / DPX / HDR を開けず、真っ黒な正しいフレームも失敗と判定する。
- `MILESTONE_OUT_OF_PROCESS_RENDER_CRASH_RECOVERY_2026-11-20.md` は farm 用チェックポイントで、`useFarm=false` の再描画は扱わない。

## 3. スコープ

### 対象

- 失敗フレーム再描画が元の outputPath と frame padding を使うように修正
- 検出と writer のファイル名生成を 1 か所で共有
- EXR / DPX / HDR を開ける検証経路（QImage 依存を外す）

### 非対象

- farm 用チェックポイントの再設計
- 新しい画像デコーダの追加（既存 Core reader を利用）

## 4. 実装フェーズ

### Phase 1: パス契約

1. `generateFramePath()` と writer の命名を 1 関数へ集約
2. 再描画ジョブでは outputPath の suffix を付けないオプションを追加
3. 既存の手動 SelectedFrames ジョブは従来表示を維持

### Phase 2: 検証

1. 読み込み可能な形式は Core reader で検証
2. 形式が読めない場合は「未検証」として扱い、失敗と決めつけない
3. 真っ黒フレームを不正に失敗扱いしない

### Phase 3: 検証実行

1. 意図的に 3 フレームを壊して再描画し、元ファイルが埋まる
2. EXR シーケンスで誤検出が出ない
3. 通常の全フレーム描画が回帰しない

## 5. 受入条件

- [ ] 再描画結果が元シーケンスへ入る
- [ ] 検出と writer の名前が一致
- [ ] EXR / DPX / HDR で誤検出しない
- [ ] ホットパスで画像をデコードしない（ジョブ境界のみ）

## 6. リスク

- 元ファイルを直接上書きするため、誤判定で正しいフレームを壊す
- バックアップをどう扱うかでディスク使用量が変わる

## 7. 見積

Phase 1: 6–8h / Phase 2: 10–14h / Phase 3: 6h → 合計 22–28h

## 8. 未検証・要確認

- 既存 Core の EXR / DPX reader を検証に流用できるか
- 上書き前にバックアップを残す要件があるか
