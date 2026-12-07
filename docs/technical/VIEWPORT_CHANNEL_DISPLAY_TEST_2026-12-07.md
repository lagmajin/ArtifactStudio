# Composition Viewport チャンネル分割表示テスト

**最終更新:** 2026-12-07

## 目的

マルチパスレンダリングでパス／チャンネルに分けた表示が Composition Viewport（VP）に
ちゃんと出るかを、目視ではなく機械判定で確認する。

対象ハーネスは既存の `ArtifactCompositionViewportChannelTest`
（`tests/Artifact/CompositionViewportChannelTestMain.cpp`、opt-in、
CMake option `ARTIFACT_BUILD_COMPOSITION_VIEWPORT_CHANNEL_TEST`）で、
全31表示モード（RGB / R / G / B / Alpha / RGBA、Depth、Emission、Object ID、
Material ID、Albedo、Normal、Velocity、Position、UV の合成＋単成分、
Unpremultiplied / Luminance / Matte）を MCP stdio で切り替えられる。
従来は `viewport.capture` の目視確認が中心で、自動の合否判定が無かった
（`docs/done/MILESTONE_COMPOSITION_VIEWPORT_CHANNEL_TEST_2026-10-18.md`）。

## 自動判定ドライバ

実装: [`tools/test_viewport_channel_display.py`](../../tools/test_viewport_channel_display.py)
期待値ロジックの単体テスト: [`tools/test_viewport_channel_display_expectations.py`](../../tools/test_viewport_channel_display_expectations.py)

```powershell
python tools/test_viewport_channel_display.py `
    --server out/build/x64-Debug/bin/Debug/ArtifactCompositionViewportChannelTest.exe
python tools/test_viewport_channel_display.py --server <exe> --modes R,G,Depth --capture
python tools/test_viewport_channel_display.py --server <exe> --record baseline.json
python tools/test_viewport_channel_display.py --server <exe> --baseline baseline.json
python tools/test_viewport_channel_display_expectations.py   # GUI不要の単体テスト
```

ビルドと exe の起動はユーザーの明示指示があるまで行わない（AGENTS.md）。
Python 単体テストは GUI 無しで実行可能。

## 判定信号と経路

`viewport.inspectPixels` の3信号を使う。製品側に表示経路が2系統あることが前提:

| 信号 | 内容 |
|---|---|
| `presented` | beauty 読戻し。表示モードに依存せず不変のはず（表示専用変換が beauty を汚さない） |
| `channelDisplay` | GPU 表示サーフェス読戻し。GPU 経路モードでのみ有効 |
| `sourceAov` | ソース AOV 読戻し。CPU フォールバック経路の入力 |

- **GPU 経路**: `finalizeGpuRenderToViewport` が表示サーフェスを生成するモード
  （R/G/B/Alpha、各 AOV の合成＋単成分、Unpremultiplied/Luminance/Matte）。
  Emission は `emissionSRV` 割当て（無ければ CPU フォールバック）。
- **CPU 経路**: GPU サーフェスが無く `readbackViewportChannelImage` が読戻し画像を
  合成空間へ描くモード（Depth、Object ID、Material ID、RGBA）。
  この経路は `channelDisplay` の無効自体が契約であり、表示内容は入力 AOV の
  一様性で判定する。Depth の疑似カラーは単調写像のため入力が一様でなければ
  表示も一様にはならない。Object/Material ID は通常読戻しが `[0, 1]` クランプで
  ID payload を失うため、available のみを必須条件とする。

## 期待値の根拠（fixture 構造連動）

fixture は RGBA カラーチャート（ランプ＋透明ブロック）と 3D 球
（`tests/models/light_composition_icosphere.obj`）で、AOV モードではチャートを隠す。
一様が正常なモードは「要求しない」分類にした:

- Velocity 系: 静止フレームのため 0 が正常（再生中確認は別途）
- UV/U/V: fixture OBJ に `vt` が無いため黒（一様）であり得る
- Albedo 系: 単一マテリアルのため一様であり得る
- Emission: 発光マテリアルが無いため黒が正常

逆に、球の Normal / Position とチャート系（R/G/B/Alpha/Unpremultiplied/
Luminance/Matte）は fixture 上必ず変化するため一様を不合格とする。

## 既知問題（2026-10-18 時点の目視記録、再確認未実施）

- Alpha: VP 全体が白くアルファランプが見えない
- Depth: OBJ 単体でも一様なマゼンタ
- Normal: OBJ 単体でも一様な淡色
- UV: 黒（ただし上記のとおり fixture に UV が無いこと自体が原因の可能性）

ドライバは上記のモード名に既知問題タグを付け、失敗時にその理由を表示する。

## 状態

- 2026-12-07: ドライバ＋単体テストを実装。単体テスト15件パス。
- 2026-12-07: ユーザー許可を得てビルドを試行したが、HEAD（ArtifactCore
  `e28a1110`）の分割ターゲット依存不整合により Ninja / VS ジェネレータとも
  `ArtifactCompositionViewportChannelTest` のビルド完了に至らなかった。
  exe のビルド・実機実行、ベースライン記録は未実施。詳細は `Insight.md` の
  2026-12-07 項目（ビルド前提不足と分割ターゲット依存の不整合）を参照。
  なお試行過程で `ArtifactCore/CMakeLists.txt` に2件の修正を作業ツリーへ
  適用した（MeshImporter 所有者解決、OBJECT_DEPENDS の蓄積化）。コミットは
  していない。

## 関連

- `docs/done/MILESTONE_COMPOSITION_VIEWPORT_CHANNEL_TEST_2026-10-18.md`
- `Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerChannelPresentation.cpp`（CPU 経路）
- `Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerGpuPresentation.cpp`（GPU 経路）
- `tests/Artifact/Model3DLightCompositionIntegrationTest.cpp`（Red 表示が beauty を汚さない契約テスト）
