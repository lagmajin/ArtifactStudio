# MILESTONE: 2.5D Scene Builder（カードスタック自動生成） (2026-11-28)

**最終更新:** 2026-11-28
**ステータス:** Not Started（設計・評価計画のみ）
**関連:** `docs/planned/MILESTONE_DEPTH_MAP_AI_RD_2026-11-16.md`, `docs/planned/MILESTONE_3D_COMPOSITING_2026-07-08.md`, `docs/planned/MILESTONE_SINGLE_IMAGE_LAYERIZATION_2026-08-17.md`, `docs/technical/IMAGE_EFFECT_RND_EVALUATION_RULES.md`

## 1. 目的

平面の絵（1 枚画像、またはレイヤー付きアート）から、**カメラで動かせる 2.5D カードスタック**を短時間で作る。
モーショングラフィックスでは「ロゴ＋背景＋前景装飾を少しずつ違う奥行きに置き、カメラをドリーさせる」だけで立体感が出る。現状は 1 枚ずつ 3D 化・Z 設定・マスク作成を手作業で行う必要がある。

本マイルストーンは、**ビルダー（生成 UI と生成結果の整合性）**を主対象とし、深度マップ生成そのものは既存 R&D の範囲に留める。

## 2. 現状（静的事実）

- 3D カード描画は `ArtifactCompositionRenderController.cpp` の 3D 合成経路で、Image / SVG / Text / Video / Shape / Stroke / Precomp が接続済み（`MILESTONE_3D_COMPOSITING_2026-07-08.md` Phase 1E〜1K）。
- レイヤーの 3D 化は `ArtifactAbstractLayer::setIs3D()`、位置は `setPosition3D()` / `position3D()`（`Artifact/include/Layer/ArtifactAbstractLayer.ixx:484` 付近）。
- レイヤー追加は `ArtifactProjectService::addLayerToCurrentComposition(...)`（`Artifact/include/Service/ArtifactProjectService.ixx:128-136`）。
- 複数レイヤー操作を 1 Undo にまとめる `MacroUndoCommand` が存在する（`Artifact/include/Undo/UndoManager.ixx`）。
- 深度マップからのメッシュ生成 `ArtifactCore::DepthMeshGenerator` が存在する（`ArtifactCore/include/Geometry/DepthMeshGenerator.ixx`）。64×64 既定、`depthScale` / `invertDepth`、四角形ポリゴン。
- 深度マップ型は `Image.DepthMap`（`DepthMeshGenerator` が import）。
- 静止画の深度推定は `experiments/DepthMapLab` で rd0–rd2 完了。候補は Depth Anything V2 Small int8 + `p1_99` 正規化、後処理なし。rd3（2 本目モデル比較・受入条件）は未着手。製品統合は未承認。
- レイヤー局所の 2.5D レンズ（透視スケール＋DOF）は `layer.2_5d.*` として実装済み（`Artifact/src/Layer/ArtifactAbstractLayerPropertyGroups.cpp:242` 以降）。
- 平面画像の深度変位に使える既存エフェクトとして `DisplacementMapEffect` がある（`Artifact/include/Effects/Distort/DisplacementMapEffect.ixx`）。ただしスクリーン空間変位であり、カメラ視差を生む幾何ではない。

## 3. 提供する 2 つの入力経路

| 入力 | 生成方法 | 用途 |
|---|---|---|
| Layered Art | 既存レイヤー（PSD 取込や手動レイヤー）を 1 枚ずつ 3D カード化 | ロゴ／UI／タイポグラフィの量産。深度推定不要 |
| Flat + Depth | 1 枚画像＋深度マップから奥行き帯または深度メッシュを生成 | 写真・イラストのパララックス |

両方とも「カメラリグ（任意でカメラ＋注視 Null）を同時に作る」オプションを持つ。

## 4. スコープ

### 4.1 ビルダー UI（新規ダイアログ 1 つ）

入力:

- Source: 選択中の画像レイヤー、またはレイヤーグループ
- Depth map: なし／既存アセット／後で指定（Flat の場合）
- Plane count: 2–32（Layered ではレイヤー数に従う）
- Depth range: near/far（px）
- Spacing: Linear / Exponential / Manual
- Card mode: Locked / Billboard（カメラ正対）
- Edge overlap: 0–16px（帯マスクの継ぎ目対策）
- Camera: 作成しない／既存を使う／ドリー・トラック・オービットのプリセット付きで作成
- Preview: 生成前に Z 配置とカメラ移動の簡易プレビュー（低解像度・重い処理はしない）

出力:

- 各カードは独立した `ArtifactImageLayer`（または Phase B の深度カード）
- 3D 有効、Z 設定済み、必要なら帯マスク済み
- 任意でカメラ＋ Null
- 1 つの Undo で全生成を戻せる
- 再編集用パラメータの保存（下記 4.4）

### 4.2 Phase A: 奥行き帯マルチプレーン（既存機能のみ）

1. 深度マップを N 帯に分割し、各帯の alpha マスクをコールドパスで生成
2. 帯ごとに画像レイヤーを作り、`setIs3D(true)` と `setPosition3D(z)` を設定
3. 帯の境界は `Edge overlap` 分だけ前後へ広げ、半透明の継ぎ目を避ける
4. カメラを作る場合、`CreateCameraLayerDialog` 相当の既存経路を使う

利点: レンダラ変更なしで最短に価値が出る。
欠点: 帯境界で「紙芝居」感、斜め視点で隙間、テクスチャ伸び。Phase B の比較 baseline になる。

### 4.3 Phase B: 深度変位カード（連続深度）

1. `DepthMeshGenerator` で格子メッシュを生成（解像度は 32–256 で指定）
2. 画像テクスチャを UV 付きで貼る 3D 描画経路を追加
   - 既存の `draw3DTexturedCard` は平面クアッドなので、UV 付きメッシュ版が必要
   - 画像の GPU キャッシュ SRV を再利用し、QImage 本流化しない
3. `depthScale` / `invertDepth` / グリッド解像度をレイヤープロパティとして公開
4. 深度 0 付近のテクスチャ伸びを抑えるため、深度の平滑化オプション（コールドパスで深度マップへ適用）

Phase B を本命とする。Phase A は「深度マップが無い／荒くてよい」案件のフォールバックとして残す。

### 4.4 再編集性

- 生成時に「ビルダー設定」を保持する必要がある。候補:
  - 生成グループ／Null レイヤーの JSON に `builder` ブロックを保存
  - 各カードに `sourceLayerId` / `depthMapAssetId` / `bandIndex` を保存
- 既存の汎用メタデータ格納 API の有無を Phase 1 で確認する。無ければ**新しい汎用メタデータ機構を追加せず**、各レイヤーの既存 JSON フィールドとして最小限を保存する。
- 再実行（Rebuild）は既存レイヤーを置換し、1 Undo にまとめる。

### 4.5 非対象

- 深度推定モデルの新規実装・重み配布（DepthMapLab の範囲）
- 隠れた背景の生成／インペイント（`MILESTONE_SINGLE_IMAGE_LAYERIZATION` 側）
- 動画の時間方向深度（DepthMapLab rd3 以降）
- 被写体の自動セグメンテーション
- 3D モデルの自動生成

## 5. 実装方針

### Phase 1: 契約と Phase A

1. 生成パラメータ型（純粋な値型）と、生成結果 ID 一覧を返すサービス関数を追加
2. 深度帯マスク生成（CPU、コールドパス限定）
3. `addLayerToCurrentComposition` を使ったカード生成、Z 配置、グループ化
4. `MacroUndoCommand` で 1 Undo
5. ダイアログ（既存のダイアログ基盤、QtCSS 追加なし）
6. 保存／再読込で見た目が再現されること

### Phase 2: Phase B（深度変位カード）

1. 深度マップの正規化・平滑化（コールドパス）
2. `DepthMeshGenerator` の格子解像度・depthScale をプロパティ化
3. UV 付きテクスチャメッシュ描画を 3D 経路へ追加（共有 depth 契約に参加）
4. Billboard モード（カメラ正対）を Phase 2 では「カメラ回転の逆行列を適用」で実現
5. Phase A との切替と、生成後の比較

### Phase 3: カメラリグとプリセット

1. ドリー／トラック／オービットの最小プリセット（キーフレーム 2 点）
2. 注視 Null とカメラの 2 ノード設定（既存 POI を利用）
3. カメラ移動プレビュー

## 6. 画像評価計画（実装前に固定）

`docs/technical/IMAGE_EFFECT_RND_EVALUATION_RULES.md` に従う。候補比較の前に閾値を確定する。

### 6.1 目的と比較対象

- 目的: 平面画像から作った 2.5D が、カメラ移動時に「不自然な伸び・継ぎ目・穴・ちらつき」を出さないこと
- baseline:
  - 手作業で 3 枚のカードに分けたリファレンス合成（同一深度帯・同一カメラ）
  - Phase A の出力
  - Phase B の出力
- 正解として扱える範囲: 幾何とカメラが既知の合成 fixture のみ。実写画像は目視評価に使い、物理的正解とはしない

### 6.2 素材

| Fixture | 内容 | 狙い |
|---|---|---|
| `depth_gradient` | 滑らかな深度勾配＋格子テクスチャ | テクスチャ伸び、深度方向の歪み |
| `hard_occlusion` | 前景の人物シルエット＋背景 | 遮蔽境界の穴・にじみ |
| `text_card` | 高コントラスト文字＋背景 | 文字エッジの解像度・継ぎ目 |
| `transparent_edge` | 半透明の煙／葉 | alpha と境界 |
| `hdr_highlight` | 高輝度光源 | HDR クリップと色にじみ |
| `three_planes` | 既知 Z の 3 平面 | 視差量の正解比較 |

出所・利用条件・ハッシュを manifest に記録する。合成 fixture は生成スクリプトと seed を保存する。

### 6.3 画像条件

- 解像度: 1920×1080 と 1280×720（preview）
- 色: linear HDR float で評価し、表示変換を固定
- alpha: premultiplied 入力を明記。背景は黒・白・チェッカーの 3 種
- カメラ: 48 フレームのドリー（近→遠）と 24 フレームの横トラック
- backend: D3D12 / Vulkan
- 出力: 測定用は可逆形式

### 6.4 評価項目と初期ゲート（候補比較前に確定）

| 項目 | 測定 | 初期ゲート案 |
|---|---|---|
| 視差の正しさ | 既知 3 平面の画面位置 vs 理論投影 | 1px 以内（1920×1080） |
| 継ぎ目 | 帯境界マスク周辺の輝度段差、時間差分 | 段差が周囲ノイズの 2σ 以内 |
| 遮蔽境界 | 前景輪郭帯の背景漏れ画素率 | 0.5% 未満（Phase B） |
| テクスチャ伸び | 格子 fixture の局所スケール比 | 指定 depthScale の理論比 ±10% |
| alpha | 半透明縁の背景合成差 | 3 背景で最大 2/255 |
| 時間安定性 | 静止カメラでのフレーム間差、移動時の境界 flicker | 静止 0、移動は事前登録値 |
| 性能 | 生成時間、GPU 時間、VRAM、レイヤー数 | 32 カード / 128² メッシュで予算内 |
| backend parity | D3D12 vs Vulkan の画像差 | 事前登録の許容差 |

数値は fixture 取得後に確定し、確定日と根拠を記録する。目視 crop（全体＋境界＋文字）を必須とする。

## 7. 受入条件（Definition of Done）

- [ ] Layered / Flat+Depth の両経路でカードスタックが生成される
- [ ] 生成が 1 Undo で戻り、Redo で再現する
- [ ] 保存／再読込後も Z・マスク・カメラが一致する
- [ ] Phase A の継ぎ目が許容範囲内
- [ ] Phase B で斜め視点でも穴・伸びが許容範囲内
- [ ] カメラ 48 フレームドリーでちらつきがない
- [ ] D3D12 / Vulkan で画像が一致（許容差付き）
- [ ] 生成時にホットパスで大容量アロケーションをしない
- [ ] QImage を新規本流に追加しない（深度マスク生成はコールドパスの入出力境界に限定）
- [ ] 画像評価計画の必須項目が実施済み、または未検証として明記

## 8. リスク

- 帯分割は原理的に「紙芝居」になる。Phase B を本命に据え、Phase A を最終形と呼ばない。
- 深度マップの境界にじみ（DepthMapLab の既知課題）が、そのままカードの穴・伸びになる。深度の平滑化と境界処理を別途評価する。
- 生成レイヤー数が増えるとタイムラインと VRAM が圧迫される。上限と間引きを設ける。
- 再編集用メタデータの置き場が未確定。汎用メタデータ機構を新設するとスコープが膨らむ。
- Billboard を本格実装すると 3D 変換契約に触れる。Phase 2 では簡易版に留める。

## 9. 見積

| Phase | 目安 |
|---|---|
| 1 Phase A + UI + Undo | 24–40h |
| 2 Phase B（メッシュカード） | 30–50h |
| 3 カメラリグ | 8–14h |
| 画像評価・fixture・証跡 | 12–20h |
| 合計 | 74–124h |

## 10. 未検証・要確認

- UV 付きテクスチャメッシュを既存 3D 経路へ接続する際の PSO / material 契約
- `DepthMeshGenerator` の `Mesh` が UV 属性を持てるか（`position` のみ追加している実装）
- `DepthMap` の near 値の解釈（DepthMapLab の受入条件で言及されている未確定点）
- 生成パラメータを保存する既存の汎用メタデータ API の有無
- 32 カード時のタイムライン表示と選択パフォーマンス
