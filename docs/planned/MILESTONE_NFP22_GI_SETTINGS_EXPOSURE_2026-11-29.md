# MILESTONE: GI 設定 API の公開と有効化（#22）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §2.2
**優先度:** 効果 高 / コスト S

## 1. 目的

既にコンパイル済みの SSGI / AO チェーンを、ユーザー設定から実際に有効化できるようにする。現状は setter が呼ばれず、常に Off のまま。

## 2. 現状（静的事実）

- `Artifact/include/Render/ArtifactIRenderer.ixx:123-138`: `GlobalIlluminationSettings::enabled` 既定 `false`。
- 同 `:305`: `setGlobalIlluminationSettings()` を宣言。
- `Artifact/src/Render/ArtifactIRenderer.cpp:7961-7978`: setter を実装。`:8037-8040`: `!settings.enabled` なら `selectedMode = Off` に固定。
- プレビューは `Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerFrameExecution.cpp:2354-2362` で状態・設定を読むのみ。
- `Artifact/` 全体で `setGlobalIlluminationSettings()` の呼び出し箇所は存在しない（定義と宣言のみ）。
- `MILESTONE_ADAPTIVE_SUBSYSTEM_LOD_2026-07-27.md:332-349` は適応予算、`DESIGN_3D_IBL_SHADOW_ENHANCEMENT_2026-11-13.md:79,176` は配管の可能性を示すのみ。

## 3. スコープ

### 対象

- 既存 setter をアプリ設定／レンダー設定から呼ぶ経路
- 有効／無効、モード、品質の保存／再読込
- プレビューとRender Queue で同じ設定を使うこと

### 非対象

- GI アルゴリズム自体の変更（#21 で扱う）
- 適応 LOD の実装

## 4. 実装フェーズ

### Phase 1: 呼び出しの追加

1. 既存のレンダー設定変更経路（新規 signals 禁止）から setter を呼ぶ
2. 既定値は `enabled = false` を維持し、既存画像を変えない
3. コンポ／シーン切替時に設定が再適用されること

### Phase 2: 設定 UI

1. 既存の設定画面に GI の有効／モード／品質を追加（QtCSS 禁止）
2. 保存／再読込の往復
3. 無効時にパスが dispatch されないことを確認

### Phase 3: 検証

1. 有効化で AO / GI が出る
2. 無効化で従来画像
3. プレビューと最終出力で設定が一致

## 5. 受入条件

- [ ] setter が本番経路から呼ばれる
- [ ] 既定値で既存出力が変わらない
- [ ] 有効化で GI が可視化される
- [ ] 保存／再読込が往復する
- [ ] フレーム中に設定を読み直さない

## 6. リスク

- GI を有効にした瞬間に未検証の compute が走り、見た目が大きく変わる
- Render Queue 側で同じ設定が渡らず、プレビューと出力が食い違う

## 7. 見積

Phase 1: 2h / Phase 2: 4–6h / Phase 3: 3h → 合計 9–11h

## 8. 未検証・要確認

- 設定変更を扱う既存サービス名
- `recommendedGlobalIlluminationSettings()` が利用可能か
