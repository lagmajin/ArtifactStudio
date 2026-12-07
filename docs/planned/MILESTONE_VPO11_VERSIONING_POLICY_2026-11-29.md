# MILESTONE: 全開始経路で統一した非上書きポリシー（VPO11）

**最終更新:** 2026-12-07
**ステータス:** In Progress（実装済み・ビルド／実動確認待ち）
**元分析:** `docs/analysis/VP_OFFLINE_RENDER_NEW_IDEAS_2026-11-29.md` §2.3
**優先度:** 効果 高 / コスト S

## 1. 目的

同じジョブを「すべて描画」と「選択ジョブを描画」で始めたとき、片方だけ上書き／`_vNNN` が変わる挙動をなくす。

## 2. 現状（2026-12-07 静的確認）

- `autoVersionOutput` は通常ジョブ JSON と完了履歴で既に保存／復元されていた。欠損時の既定値は現行モデルに合わせて `true` とする。
- Render-All と選択ジョブ開始は共通の `resolveOutputPath()` で衝突を解決し、同じジョブの実行パスを保持する。
- Retry／再実行は要求パスを維持して Pending に戻り、実際の開始時に同じ resolver を通る。`autoVersionOutput = false` の再実行も、設定どおり同じパスを使う。
- 画像連番は既存の `name_0001.png` 形式と出力先 UI の `[####]` トークンを照合し、トークンは実際のフレーム番号へ置換する。
- 出力先ピッカーも連番フレームを検出してプレビューを次の空き版へ進める。表示中は同じディレクトリの一覧を再利用し、開始時に最新状態を再確認する。
- 外部レンダラ後の動画エンコードは、開始時に確定した `job.outputPath` を使い、完了時の二重採番を行わない。

## 3. スコープ

### 対象

- Render-All／選択開始／Retry の start 経路で 1 つの `resolveOutputPath()` を呼ぶ
- `autoVersionOutput` の保存／復元
- 外部レンダラ経路の重複 version walk を共通関数へ統合

### 非対象

- ファイル名テンプレートの新構文
- RenderMatrixDialog の UI 再設計

## 4. 実装フェーズ

### Phase 1: 共通化

1. `versionedOutputPath()` と Retry の個別採番を 1 か所の解決関数へ集約
2. Render-All / selective start / Retry で同じ解決関数を呼び、external encode は確定済みの job path を使う
3. 既存の `autoVersionOutput = false` は従来どおり上書き

### Phase 2: 保存

1. 既存のジョブ JSON と履歴保存／復元で flag が残ることを維持する（欠損時は現行既定 `true`）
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

- ビルド／実動で All・選択開始・外部レンダラ後の出力先を確認する
- 既存出力と既存連番の両方で上書きが起きないことを確認する
- `docs/design/export-destination-picker/README.md` の衝突ポリシーと実機動作を照合する
