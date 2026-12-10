# MILESTONE: Python API のレイヤー種別拡張（#24）

**最終更新:** 2026-12-10
**ステータス:** In Progress（実装済み・runtime 検証待ち）
**実装状況:** 引数 mapping 実装済み。build／runtime 検証待ち。
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §2.2
**優先度:** 効果 中 / コスト M

## 1. 目的

スクリプトからエディタと同じレイヤー種別を作れるようにする。現状は `solid` / `text` / `null` の 3 種のみで、画像・シェイプ・音声・3D・コンポジションをスクリプト化できない。

## 2. 現状（静的事実）

- `Artifact/src/Export/Python/ArtifactPythonAPI.cpp`: `_native_create_layer()` が native layer 構築を行い、公開 wrapper は `Artifact/src/Export/Python/artifact_api.py` から読み込む。
- `ArtifactProjectService` は image / shape / audio / 3D / composition の init params を公開している。
- `Artifact/src/Export/Python/ArtifactPythonHookManager.cpp`: workspace bridge は `addTextLayer` / `addSolidLayer` / `createNoiseLayer` を別 API として公開している。

## 3. スコープ

### 対象

- `_native_create_layer()` の受付種別拡張（image / shape / audio / 3D / composition）
- 各 init params の必須引数をスクリプト引数へマッピング
- フィル名／Error の契約維持
- 公開 wrapper を外部 `.py` file に置き、引数整形を C++ 再コンパイルから分離

### 非対象

- 新しいスクリプト言語／ランタイムの導入
- レイヤーのプロパティ全般のスクリプト公開

## 4. 実装フェーズ

### Phase 1: 受付の一般化（実装済み・runtime 未検証）

1. 既存 `ArtifactProjectService` / init params を呼ぶ共通の追加結果確認を追加
2. `solid` / `text` / `null` は既存 init params 経路を維持
3. 未対応種別は従来の `ERROR: unsupported layer type` を維持
4. 公開 wrapper を `artifact_api.py` へ移し、build runtime と optional deploy directory へ copy する rules を追加

### Phase 2: 引数マッピング（実装済み・runtime 未検証）

1. `image` / `audio` は file path または登録済み Footage の `assetId`／item ID を受け取る
2. `shape` / `svg` は SVG path を受け取る
3. `3d` / `model3d` は model path／Footage ID、または `geometry` を受け取る
4. `composition` / `precomp` は source composition ID を受け取り、既存 service の循環検査を通す
5. 必須引数不足、source 不在、geometry 不正時に明確な native Error を返す

### Phase 3: 検証

1. 追加した各種別がスクリプトから作れる
2. `solid` / `text` / `null` の既存スクリプトが動く
3. 保存／再読込でレイヤーと source が残る
4. source 読み込み時間と composition の循環拒否を確認する

## 5. 受入条件

- [x] image / shape / audio / 3D / composition の 5 種追加を実装
- [x] 既存 3 種の既存 init params 経路を維持
- [x] 未対応種別の Error 文字列を維持し、新種の不足引数を個別診断
- [ ] build、script 実行、保存／再読込で runtime を確認
- [ ] source 読み込みの UI 応答性を計測

## 6. リスク

- 3D / composition レイヤーは追加引数が多く、API が複雑化する
- アセット ID の解決タイミングが早すぎると未登録アセットになる

## 7. 見積

Phase 1: 4h / Phase 2: 10–14h / Phase 3: 5h → 合計 19–23h

## 8. 実装契約と未検証点

- 公開 API: `create_layer(name, layer_type="solid", source=None, geometry=None, composition_id=None)`
- `source` は image／audio／3D では file path または project Footage ID、shape では SVG path を使う。composition の ID は `composition_id` または `source` で指定できる。
- 3D 固定形状名は `plane` / `box` / `cube` / `sphere` / `cylinder` / `cone` / `torus` / `capsule` / `pyramid`。
- composition 追加は `ArtifactProjectService::addCompositionLayerToCurrentComposition()` を利用するため、self-reference と循環は拒否される。
- workspace bridge は別 API として扱い、この範囲では変更しない。
- build、既存 Python script、各種別作成、保存／再読込は未実行。
- 同期的な image／audio／3D source 読込の実時間と UI 応答性は未計測。
