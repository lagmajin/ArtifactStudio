# MILESTONE: 音声解析値の JSON／自動化インターフェース書き出し（DAW26）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/DAW_LIKE_AUDIO_FEASIBILITY_2026-11-29.md` §5
**優先度:** 効果 中 / コスト M

## 1. 目的

画面の一時ラベルにしか出ない LUFS／True Peak／帯域エネルギーを、保存・共有・自動化から読める値にする。

## 2. 現状（静的事実）

- `Artifact/src/Widgets/Viewer/ArtifactContentsViewer.cpp:1273-1341`: 再生チャンクから RMS／peak／low/mid/high とスペクトラムラベルを計算し、`:1495-1501` でチャンクごとに呼ぶ。出力は 1 つの `QLabel` のみでファイル書き出しなし。
- `ArtifactCore/src/Audio/AudioSpectrum.cpp:45-88,118-263`: LUFS／LRA／peak／true peak と正規化を実装するが、シリアライザが無い。
- `Artifact/include/AI/WorkspaceAutomation.ixx:3315-3337` と `Artifact/src/Script/ArtifactPythonHookManager.cpp:290-291`: device／RMS／peak／health の診断のみを公開。
- リポジトリ全体で `lufs` / `truePeak` の JSON キーは存在しない。
- `MILESTONE_BROADCAST_MEDIA_FOUNDATION_2026-08-06.md:57-65` は放送向け測定・正常化で、エディタの解析エクスポートは無い。

## 3. スコープ

### 対象

- 解析結果の値型（peak / RMS / LUFS / LRA / true peak / 7 バンド）と JSON 化
- 既存の Workspace Automation／Python ブリッジ経由で読める API
- ユーザー操作による JSON ファイル保存

### 非対象

- 新しい測定アルゴリズム
- 放送用 QC プロファイル（`MILESTONE_BROADCAST_MEDIA_FOUNDATION_2026-08-06.md` の範囲）

## 4. 実装フェーズ

### Phase 1: 値型と JSON

1. 解析結果を 1 つの値型にまとめる（数値のみ、文字列は UI 側で生成）
2. JSON キー名を 1 か所で定義（`lufs`, `truePeak` 等）
3. 非有限値を null ではなく既定値として扱う

### Phase 2: 公開

1. 既存の自動化ブリッジへ読み取り API を追加
2. Contents Viewer の既存解析経路から値型を渡す
3. ファイル保存は既存の保存ダイアログを流用

### Phase 3: 検証

1. JSON が既知 fixture の測定値と一致
2. 自動化／Python から同じ値が読める
3. 無音で異常値が出ない

## 5. 受入条件

- [ ] 解析値が JSON に出る
- [ ] 自動化から読める
- [ ] 画面表示が回帰しない
- [ ] ホットパスで JSON を生成しない

## 6. リスク

- 測定タイミング（チャンク単位か全体か）で値が変わる
- JSON スキーマを変えると既存自動化スクリプトが壊れる

## 7. 見積

Phase 1: 5h / Phase 2: 10–14h / Phase 3: 5h → 合計 20–24h

## 8. 未検証・要確認

- 既存 Workspace Automation の JSON スキーマ規約
- 解析をオンデマンド実行にするか再生中に蓄積するか
