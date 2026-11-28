# MILESTONE: Collapse Transformations / Continuously Rasterize（2.5D ネスト基盤） (2026-11-28)

**最終更新:** 2026-11-28
**ステータス:** Not Started（設計のみ）
**関連:** `docs/analysis/THREED_AE_E3D_C4D_GAP_IMPROVEMENT_2026-09-11.md`, `docs/analysis/AE_PLUGIN_COMPARISON_MEMO_2026-08-20.md`, `docs/planned/MILESTONE_3D_COMPOSITING_2026-07-08.md`

## 1. 目的

プリコンポーズ（子コンポ）を 2.5D シーンの一部として親カメラに参加させる。
現状は子コンポを `QImage` または平面 GPU カードとして親へ渡すため、ネスト境界で 3D の奥行き・遮蔽・視差が切れる。Collapse Transformations と Continuously Rasterize を導入し、子コンポ内の 3D レイヤー・カメラ的奥行きを親コンポのカメラで評価できるようにする。

これは単独の見た目機能ではなく、2.5D 制作フロー（シーンを分割して作る／カメラワークを共有する）の土台である。

## 2. 現状（静的事実）

- `Artifact/src/Widgets/Render/ArtifactCompositionRenderController.cpp:10783` 付近で、`is3D()` のプリコンポレイヤーは `precompGpuResolver` 経由で `draw3DTexturedCard()` に渡される。つまり子コンポは「1枚のテクスチャ付き平面カード」。
- 同じ箇所のフォールバックは `childComp->getThumbnailAtFrame()` で `QImage` を作り、2D サーフェスとして描画する。
- `ArtifactCompositionRenderController.cpp:11464` の `renderPrecomp2DGpuOutput()` は高速経路として存在するが、子レイヤーに `is3D()`、マスク、`BLEND_NORMAL` 以外、ラスタライザエフェクト、ネストした Composition Layer があると即座に `nullptr` を返す。
- 子コンポの exposure / Master Properties の override scope（`beginExposedPropertyOverrideScope`）は既に実装済みで、時刻 remap も `getSourceFrameAtCompFrame()` で解決される。
- `ArtifactCompositionLayer` は `sourceComposition()` と exposed property API を持つが、collapse / continuously rasterize に相当するフラグは確認できない。
- 3D カード経路自体（Image / SVG / Text / Video / Shape / Stroke / Precomp GPU output）は `MILESTONE_3D_COMPOSITING_2026-07-08.md` の Phase 1E〜1K で接続済み。共有 depth attachment も一部実装済み。
- `drawLayerForCompositionView()` の公開シグネチャ（`Artifact/src/Render/ArtifactCompositionViewDrawing.cpp:131`）に、呼び出し側から追加の transform を上書きする引数はない。Render Controller 側には内部オーバーロードがあり、precomp 内描画では変換ポインタを渡している箇所がある。

## 3. 用語と期待挙動

| 設定 | 子コンポの扱い | 親カメラ | 親 depth |
|---|---|---|---|
| Collapse OFF / Rasterize OFF | 現在の平面カード（または QImage） | カードとして追従 | カード1枚分 |
| Collapse ON | 子レイヤーを親空間へ展開 | 子 3D レイヤーに直接作用 | 親シーンと共有 |
| Continuously Rasterize ON | 親の投影・解像度で毎フレーム再評価 | 変化に追従 | 変化に追従 |

AE 互換の意味論を基準にするが、完全一致より「2.5D で破綻しない」ことを優先する。

## 4. スコープ

### 4.1 対象

- `ArtifactCompositionLayer` に次の永続フラグを追加
  - `collapseTransformations`（bool）
  - `continuouslyRasterize`（bool、collapse OFF でも有効）
- Inspector / レイヤー右クリック / タイムラインスイッチからの切替（既存のレイヤースイッチ UI 経路を再利用）
- フラグ変更の Undo / Redo（既存の `SetLayerProperty...` 系コマンド経路。新規 signal/slot は追加しない）
- Collapse ON 時の描画経路
  - 子レイヤーを親レンダーターゲットへ直接描画
  - 親カメラの view / projection を使用
  - 親の depth attachment を共有
  - 子レイヤー変換にプリコンポレイヤーの global transform を前置
  - 子コンポの露出プロパティ override scope と時刻 remap を維持
- Continuously Rasterize 時の解像度決定
  - 親ビューポートに対する実効スケールから子のラスタライズ解像度を算出
  - 最小／最大解像度クランプと、拡大時のぼけを避けるサンプリング
- 非対応構成の明示フォールバック（下記 4.3）

### 4.2 非対象

- 汎用 3D シーングラフ / RenderGraph の再設計
- 子コンポ内の調整レイヤー意味論の完全 AE 互換
- 3D モーションブラーや DOF の collapse 連携品質の最終確定（既存 pass の入力が正しく渡ることを確認する範囲に留める）
- 動画デコード経路の変更

### 4.3 フォールバック契約（重要）

Collapse ON でも、次の構成は安全側に倒す。判定は 1 か所に集約し、描画途中で部分的に混在させない。

- プリコンポレイヤー自身にマスク／ラスタライザエフェクト／`BLEND_NORMAL` 以外のブレンドがある → 平面カードへフォールバック（警告をステータスに出す）
- 子コンポ内に調整レイヤーがある → Phase 1 ではフォールバック。Phase 4 で「子スタック内に閉じて適用」を実装
- 子コンポ内に別の Collapse プリコンポがある → 再帰を許可するが深さ上限を設ける（既定 8）
- 子コンポにタイム remap と Collapse が同時指定 → 許可するが、評価フレームは `getSourceFrameAtCompFrame()` の結果を単一の真実とする

フォールバック理由は毎フレーム文字列生成しない。列挙値で保持し、UI 表示時だけ文字列化する。

## 5. 実装方針

### Phase 1: フラグと契約（挙動を変えない）

1. `ArtifactCompositionLayer` にフラグ、`toJson` / `fromJsonProperties`、property path、Inspector 表示を追加
2. `ArtifactLayerSwitches` 相当の既存 UI にトグルを追加（新規ウィジェットは作らない）
3. 「collapse 可能判定」を返す純関数を追加し、理由 enum を返す
4. 単体テスト: 既定 OFF、保存／再読込、Undo/Redo、不可能構成の理由分類

受入: 既存プリコンポの描画結果が 1 ピクセルも変わらない。

### Phase 2: Collapse ON の 3D 描画経路

1. `drawLayerForCompositionView` に「クリアしない」「追加 transform を前置する」内部オプションを追加（公開 API を広げすぎない。Controller 内の既存オーバーロードを優先）
2. 子レイヤーの `getGlobalTransform4x4()` に `precompLayer->getGlobalTransform4x4()` を乗算
3. 子コンポのカメラレイヤーは「シーンには描かない」。親カメラが無い場合の fallback カメラ契約を明示
4. 共有 depth:
   - 不透明 3D 子レイヤーは depth write
   - 半透明は depth test のみ（既存 3D カード契約を踏襲）
5. 2D のみの子レイヤーは既存の 3D カード経路で描画（collapse で消えないこと）

受入:
- 既知 fixture で、親カメラを動かしたとき子の 3D レイヤーに視差が出る
- 子の手前／奥の遮蔽が正しい
- collapse OFF の見た目と、`collapse ON + 親カメラ = 子カメラ` の見た目が許容差内で一致する
- D3D12 / Vulkan で同一画像（許容差付き）

### Phase 3: Continuously Rasterize

1. 子のレンダー解像度 = 親ビューポート × 実効スケール（投影後のピクセル密度）から決定
2. 上限・下限、奇数サイズ、DPR、プレビュー downscale を考慮
3. 拡大時のサンプラと AA を確定（FXAA へ逃がさない）
4. 解像度変化時のキャッシュ再生成をフレーム内で行わない（コールドパスで再確保）

受入:
- 親カメラで寄ったとき文字／エッジが解像度不足にならない
- 引きで余分な VRAM を消費しない
- 解像度切替時に 1 フレームのちらつき・再確保スパイクがない

### Phase 4: マスク・エフェクト・ネスト

1. プリコンポレイヤー自身のマスク／エフェクトを collapse 結果へ適用する経路（グループ後段として適用）
2. 子の調整レイヤーを子スタック内に閉じて適用
3. ネスト collapse の再帰と深さ上限
4. Master Properties / exposed property の override scope が collapse 経路でも漏れないこと

## 6. 受入条件（Definition of Done）

- [ ] フラグの保存／再読込／Undo/Redo が通る
- [ ] collapse OFF の既存出力が回帰しない（画像差分）
- [ ] collapse ON で親カメラのドリー／トラック／オービットに子 3D が追従する
- [ ] 共有 depth による遮蔽が正しい
- [ ] 2D 子レイヤーが collapse で消えない
- [ ] continuosly rasterize で拡大時に解像度不足が出ない
- [ ] 非対応構成が明示フォールバックし、クラッシュ・部分描画がない
- [ ] D3D12 / Vulkan の画像一致（許容差は fixture ごとに事前登録）
- [ ] ネスト 3 段で露出プロパティ／時刻 remap が漏れない
- [ ] ホットパスで新規の大容量アロケーションがない（`docs/technical/HOT_PATH_RULES.md`）

## 7. リスク

- 「カードではなく子レイヤーを直接描く」ことは、既存のレイヤー描画が前提とする viewport / canvas / pan / zoom の状態に依存する。状態の保存・復元漏れが最大の事故源。
- 子コンポの解像度と親ビューポートの関係が曖昧なまま実装すると、連続ラスタライズが破綻する。先に解像度契約を文書化する。
- 3D カード経路と collapse 経路の二重実装にならないよう、共有できる depth / material / transform 解決は共通化する。
- マスク・エフェクトを「カードに焼く」か「グループ後段」かで結果が変わる。Phase 1 でフォールバックに逃がし、Phase 4 で意味論を固定する。

## 8. 見積

| Phase | 目安 |
|---|---|
| 1 フラグ・契約・テスト | 6–10h |
| 2 collapse 描画 | 18–30h |
| 3 continuously rasterize | 10–18h |
| 4 マスク／エフェクト／ネスト | 16–28h |
| 合計 | 50–86h |

## 9. 未検証・要確認

- `ArtifactCompositionRenderController.cpp` の内部 `drawLayerForCompositionView` オーバーロードが、追加 transform と「クリアしない」を同時に扱えるか（未読箇所あり）
- 子コンポ内の 3D レイヤーが参照する active camera の解決順（親优先か子优先か）は未確定
- 連続ラスタライズの実効スケール算出に使える既存の投影情報（画面ピクセル密度）の有無
- Render Queue（オフライン）経路で collapse が同じ結果になるか
