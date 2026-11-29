# MILESTONE: Python API のレイヤー種別拡張（#24）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §2.2
**優先度:** 効果 中 / コスト M

## 1. 目的

スクリプトからエディタと同じレイヤー種別を作れるようにする。現状は `solid` / `text` / `null` の 3 種のみで、画像・シェイプ・音声・3D・コンポジションをスクリプト化できない。

## 2. 現状（静的事実）

- `Artifact/src/Export/Python/ArtifactPythonAPI.cpp:208-215`: `_native_create_layer()` は `solid` / `text` / `null` のみを受け付け、それ以外は `"ERROR: unsupported layer type"` を返す。
- `ArtifactProjectService` は image / shape / audio / 3D / composition の init params を公開している。
- `Artifact/src/Export/Python/ArtifactPythonHookManager.cpp:595-632`: workspace bridge も `addTextLayer` / `addSolidLayer` / `createNoiseLayer` のみ。
- `docs/technical/ARTIFACT_PYTHON_API_GUIDE.md:49` は 3 種制限を現状として記載。`MILESTONE_PYTHON_API_SCRIPTING_2026-03-30.md` 等は拡張を計画していない。

## 3. スコープ

### 対象

- `_native_create_layer()` の受付種別拡張（image / shape / audio / 3D / composition）
- 各 init params の必須引数をスクリプト引数へマッピング
- フィル名／Error の契約維持

### 非対象

- 新しいスクリプト言語／ランタイムの導入
- レイヤーのプロパティ全般のスクリプト公開

## 4. 実装フェーズ

### Phase 1: 受付の一般化

1. 既存 `ArtifactLayerFactory` / init params を呼ぶ共通関数を追加
2. 3 種は既存経路を維持し、回帰を防ぐ
3. 未対応種別は従来の Error 文字列を維持

### Phase 2: 引数マッピング

1. image はアセット ID／パス、shape はパス、audio はアセット ID を受け取る
2. composition は source composition ID を受け取る
3. 必須引数不足時に明確な Error を返す

### Phase 3: 検証

1. 各種別がスクリプトから作れる
2. 3 種の既存スクリプトが動く
3. 保存／再読込でレイヤーが残る

## 5. 受入条件

- [ ] 5 種追加で計 8 種が作れる
- [ ] 既存 3 種の挙動が変わらない
- [ ] エラー契約が維持される
- [ ] スクリプト実行が UI スレッドをブロックしすぎない

## 6. リスク

- 3D / composition レイヤーは追加引数が多く、API が複雑化する
- アセット ID の解決タイミングが早すぎると未登録アセットになる

## 7. 見積

Phase 1: 4h / Phase 2: 10–14h / Phase 3: 5h → 合計 19–23h

## 8. 未検証・要確認

- `ArtifactPythonAPI_GUIDE.md` の API 契約更新が必要
- workspace bridge の 3 関数をどう拡張するか（別 API を追加するか）
