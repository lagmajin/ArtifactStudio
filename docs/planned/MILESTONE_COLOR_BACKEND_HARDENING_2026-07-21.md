# MILESTONE_COLOR_BACKEND_HARDENING_2026-07-21

**Status:** 部分完了（P0 ✅ / P1 部分完了・runtime shader verification 未完了 / P2 ✅）
**最終更新:** 2026-08-15

### 2026-08-15 現行コード補足

`OCIOConfig` の外部／組み込み Rec.709・Rec.2020／HDR PQ 設定、`ColorSpace` の PQ／HLG transfer、FFmpeg encoder の HDR10／HLG・10bit pixel format、`ColorLuminance` の broadcast-safe 検査は確認できる。ただし、これらは本 milestone の P0〜P2 の完了判定とは分け、preview／export の source-of-truth 統合や実機 shader／HDR 出力確認を未検証のまま維持する。

判定: **バックエンド修正 P0／P2 と preset／基本 GPU LUT は実装済み、任意曲線の runtime shader 検証および color-management の実運用統合は pending。**

## Update 2026-08-15

- `OCIOConfig` の Rec.709／Rec.2020／HDR PQ、`ColorSpace` の PQ／HLG、FFmpeg の HDR10／HLG／10bit、`ColorLuminance` の broadcast-safe 検査を再確認。
- P0 の UB／mutex、`applySettings()` の cache invalidation、preset JSON、FloatColor allocation、Curves の任意 RGB LUT 経路は実装済みと判断。
- GPU 任意曲線の runtime shader 検証、preview／export の color-management source-of-truth 統合、実機 HDR 出力確認は未完了。P0／P2 完了、P1 部分完了の判定を維持する。
**Goal:** カラーコレクションのバックエンドの未定義動作・データ競合・スタブを潰し、UI 層の前に土台を固める。

### 2026-07-25 sequential audit

P0 の UB／mutex 修正、`applySettings()` の cache invalidation、preset JSON、FloatColor の allocation 改善、既存 Curves GPU LUT 経路はコード上確認できる。P1 の GPU shader は任意 RGB curve を 256 点 LUT に送る経路まで存在するが、runtime shader verification は未実施である。したがって文書の P0 完了／P1 部分／P2 完了という状態を維持し、UI 改修や shader 実機検証を完了扱いにはしない。

## 背景

`docs/analysis/REPORT_LATE_STAGE_AND_DCC_GAP_2026-06-16.md` および成熟度分析レポート (p2/p4/p5, 2026-06-03) において、カラー系バックエンドに以下の問題が指摘されている：

- GradingNode union 操作の UB（3 レポート重複）
- ColorNodeGraph / Saturation のデータ競合
- ColorScienceManager の設定反映 no-op
- GradingEngine の preset 保存/読み込み スタブ
- GPU カーブがプリセット限定

## Scope

| # | 優先度 | 項目 | ファイル | 内容 |
|---|--------|------|----------|------|
| 1 | ✅ P0 | GradingNode operator= UB | `Artifact/src/Color/ArtifactColorGradingEngine.cpp` | union active member の型不一致による未定義動作を修正。operator= で破棄→再構築の順序を修正、デストラクタで active member を明示破棄 |
| 2 | ✅ P0 | ColorNodeGraph data race | `Artifact/src/Color/ArtifactColorNodeGraph.cpp` | `ensureOrder()` の遅延構築キャッシュに `mutable std::mutex orderMutex_` 追加、double-checked locking で保護 |
| 3 | ✅ P0 | Saturation mutex 未使用 | `ArtifactCore/src/Color/Sarturation.cpp` | `setSaturation()` / `saturation()` に `std::lock_guard` 追加 |
| 4 | ✅ P1 | applySettings() no-op | `Artifact/src/Color/ArtifactColorScienceManager.cpp` | `conversionCache_` クリア + `settingsChanged()`/`lutChanged()` signal 発行に変更 |
| 5 | ❌ P1 | GPU Curves 任意ポイント対応 | `ArtifactCore/include/Graphics/Shader/HLSL/ColorCorrectionShaders.ixx` | プリセット選択から任意 LUT テーブルアップロードに拡張 |
| 6 | ✅ P1 | Preset save/load スタブ | `Artifact/src/Color/ArtifactColorGradingEngine.cpp` | GradingEngine の preset JSON 保存/読み込み/list を実装 |
| 7 | ✅ P2 | FloatColor ヒープアロケーション | `ArtifactCore/src/Color/FloatColor.cpp` + `.ixx` | pimpl → inline 4-float メンバに変更。全メソッドをヒープアロケーション不要の inline 実装に |
| 8 | ✅ P2 | ColorPaletteManager 精度 | `Artifact/src/Color/ColorPaletteManager.cpp` | 現在のコードは既に `colorToJsonObject()` で float → JSON double の保存パスを使用。旧来の `HexArgb` は読み込み専用のレガシーパス。問題解消済み |

### 2026-07-22 implementation update

- [x] 現行 `CurvesEffect` のGPU LUT経路が任意RGBカーブを256点 textureへアップロードしていることを確認
- [x] 未使用の別shader契約を追加せず、既存compute LUT経路へ一本化
- [ ] runtime shader verification

## Non-goals

- UI 改修（LUT Browser / OCIO / Scopes / Color Correction Rack は別 milestone）
- 新規シグナル&スロットの追加
- ArtifactWidgets / ArtifactCore サブモジュールの単独変更（親リポジトリから bump で扱う）

## 実施順序

1. P0 3 件（即時修正必須）
2. P1 3 件（applySettings → GPU Curves → Preset save/load）
3. P2 2 件（パフォーマンス・精度改善）

## 関連

- `docs/archived/MILESTONE_COLOR_CORRECTION_2026-03-27.md`
- `docs/planned/MILESTONE_COLOR_GRADING_2026-03-29.md`
- `docs/done/MILESTONE_ADVANCED_COLOR_SCIENCE_PIPELINE_2026-03-29.md`
- `docs/done/MILESTONE_SOLID_COLOR_EFFECTS_2026-06-27.md`
- `docs/analysis/ae_maturity_additional_analysis_p2.md` (#32, #37)
- `docs/analysis/ae_maturity_additional_analysis_p4.md` (#13, #24, #25, #28)
- `docs/analysis/ae_maturity_additional_analysis_p5.md` (#41, #45)
