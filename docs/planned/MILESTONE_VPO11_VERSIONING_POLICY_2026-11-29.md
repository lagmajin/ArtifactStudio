# MILESTONE: 全開始経路で統一した非上書きポリシー（VPO11）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/VP_OFFLINE_RENDER_NEW_IDEAS_2026-11-29.md` §2.3
**優先度:** 効果 高 / コスト S

## 1. 目的

同じジョブを「すべて描画」と「選択ジョブを描画」で始めたとき、片方だけ上書き／`_vNNN` が変わる挙動をなくす。

## 2. 現状（静的事実）

- `Artifact/include/Render/ArtifactRenderQueueJob.ixx:117-119`: `autoVersionOutput` を宣言し、「ジョブがこれに従う必要がある」とコメント。
- `Artifact/src/Render/ArtifactRenderQueueService.cpp:1515-1534`: `versionedOutputPath()` の呼び出しは外部レンダラ経路（`:4220-4221`）の 1 か所だけ。
- 同 `:1718-1757`: `ArtifactRenderQueueManager::startAllJobs()` が別の version walk を持つ（Render-All 専用）。
- 同 `:6021-6038`: 選択ジョブ開始は `Rendering` へ遷移させたうえで `selectiveRun_ = true` で `startAllJobs()` を呼び、version walk を通らない。
- 同 `:11305-11388` / `:11503-11658`: `autoVersionOutput` が JSON に保存／復元されていない。

## 3. スコープ

### 対象

- 全 start 経路で 1 つの `resolveOutputPath()` を呼ぶ
- `autoVersionOutput` の保存／復元
- 外部レンダラ経路の重複 version walk を共通関数へ統合

### 非対象

- ファイル名テンプレートの新構文
- RenderMatrixDialog の UI 再設計

## 4. 実装フェーズ

### Phase 1: 共通化

1. `versionedOutputPath()` を 1 か所の解決関数へ集約
2. startAll / selective / external の 3 経路から呼ぶ
3. 既存の `autoVersionOutput = false` は従来どおり上書き

### Phase 2: 保存

1. ジョブ JSON に flag を追加（欠損時は false）
2. 再キュー／復元で値が残ること
3. 既存プロジェクトの履歴が開ける

### Phase 3: 検証

1. 3 経路で同じファイル名が選ばれる
2. flag が再読込で残る
3. 既存出力が誤って上書きされない

## 5. 受入条件

- [ ] 経路差が消える
- [ ] flag が保存／復元される
- [ ] 既定で既存と同じファイル名
- [ ] ホットパスでディレクトリ走査を繰り返さない

## 6. リスク

- version walk を統合すると外部レンダラ固有の命名規則を壊す
- 既に `_v001` が存在するプロジェクトで採番が変わる

## 7. 見積

Phase 1: 3h / Phase 2: 3h / Phase 3: 2h → 合計 8h

## 8. 未検証・要確認

- `selectiveRun_` が version 判定に使われていた意図があるか
- `docs/design/export-destination-picker/README.md` の衝突ポリシーとの整合
