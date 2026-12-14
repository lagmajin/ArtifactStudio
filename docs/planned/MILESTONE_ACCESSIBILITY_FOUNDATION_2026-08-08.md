# Accessibility Foundation (2026-08-08)

**ステータス:** In Progress

**最終更新:** 2026-09-21
**状態:** 設定・UI・一部入力統合に加え、各 menu の標準 QAction セマンティクス（Phase 7 初期実装）を追加。Composition Viewport の常設操作にキーボード活性化、大ターゲット、主要状態のアクセシブル通知を追加。ビューポート拡大鏡（Phase 5）を実装（静的・実機受入れは未完了）。

## Update 2026-09-21 (Phase 7 initial implementation)

QAction は QWidget ではないため、setAccessibleName() /
setAccessibleDescription() を持たない。この誤った API 使用を menu 群から除去し、
標準 action の情報経路へ移行した。

- action 名は既存の QAction::text() を正とする。メニュー表示・キーボード mnemonic・
  支援技術が解釈する標準 action 名を二重管理しない。
- action の操作説明は、既存の toolTip() を優先して statusTip() へ補完する。
  説明が未設定の action は mnemonic を除いた表示名を status hint に使う。
- メニューを開く時に再帰的に補完するため、live field 一覧のように遅延構築する submenu
  も同じ契約に従う。既存の明示的な status tip は上書きしない。

この段階では QAction 継承や独自 QAccessibleInterface は導入しない。継承だけでは
支援技術へ metadata を公開できず、独自 interface は widget/menu item の role、状態、
親子関係、実行 action まで個別に保守する必要があるためである。

## Update 2026-09-21 (Phase 5)

ビューポート拡大鏡（Phase 5）を実装した。既存の `Accessibility/ViewportMagnifierEnabled` /
`Accessibility/ViewportMagnifierScale` 設定を、`CompositionRenderController` の描画側で消費する。

- オーバーレイパス末尾で合成済み straight-alpha テクスチャ（`lastPresentedReadbackSRV_`）を
  拡大オフセット描画し、`setViewportRect` のハードウェア scissor でルーペ矩形にクリップする。
  GPU readback は行わず、新規テクスチャ・新規 signal/slot・新規ファイルも追加しない。
- 倍率は 2〜8x。ルーペ上のホイールで変更し設定へ永続化する。
- 配置は右下固定インセットとカーソル追従の 2 モード。
- View メニュー「オーバーレイ > 拡大鏡を表示」と `Alt+Z`（`ShortcutId::ViewToggleMagnifier`）でトグル。
- 倍率ラベルとフォントはメンバにキャッシュし、フレーム毎の文字列／フォント生成を行わない。

既知の制限: ルーペのソースは合成済みコンポジション画像であり、オーバーレイパスで描かれる
ギズモ／選択枠／マスク頂点オーバーレイ／HUD はルーペ内に含まれない。オーバーレイ込みの拡大は
バックバッファのオフスクリーンコピー、または実倍率を掛ける Zoom Peek モードで対応可能（未実装）。

実機確認（フォーカス順、スクリーンリーダー読み上げ、高 DPI でのルーペ位置、狭幅レイアウト）は未実施。

## Update 2026-09-20 (Phase 2)

Composition Viewport で、表示レイアウト、編集ツール、Workspace mode、
viewport display、transform gizmo、再生状態、composition の解像度／fps が変化した時に、
対象ウィジェットの accessible description を更新し、アクセシビリティが有効な環境では
`QAccessible::DescriptionChanged` を通知する。フレームごとの timecode 更新は通知対象に
含めず、読み上げキューの過剰な更新を避ける。

Timeline 右上の transport controls も、独自の mouse release 専用 callback を
`QToolButton` の標準活性化経路へ統合した。Start / Previous / Play-Pause / Next / End は
すべて `ArtifactPlaybackService` を通し、keyboard／assistive technology の実行と
UI 間のframe同期が別経路にならないようにする。

## Update 2026-09-20

Composition Viewport の常設操作について、独自ボタンのマウス専用コールバックを
Qt 標準のボタン活性化経路へ統合した。これによりマウスクリックに加え、標準の
キーボード活性化と支援技術からのボタン実行が同じ処理を通る。Viewport layout、
Cleanup、Workspace mode、下部 layout、transport controls をフォーカス可能にし、
accessible name／description を追加した。

`preferLargeTargets` 有効時は、Composition Viewport の上下バー、主要ボタン、
アイコン、timecode、status strip の寸法へ `Accessibility::scaledSize()` を適用する。
設定無効時の既存寸法は維持する。描画領域、ギズモ仕様、レンダリング経路、
ショートカット定義は変更していない。実機でのフォーカス順、スクリーンリーダー、
大ターゲット時の狭幅レイアウト検証は未実施。

## Update 2026-08-15

現行コードを追加確認した。色覚補正、利き手設定、shortcut再割り当て、accessible name／description、高コントラスト描画、hover依存低減、sticky key／single-hand入力の基盤は存在する。`preferHighContrastHints` は Gizmo、Composition Overlay、Timeline などへ適用されている。

一方、viewport拡大鏡の描画経路、全インタラクティブ要素への大ターゲット適用、font scaleの伝播、sticky／single-handの各操作モード受入れ、animation無効化、波形の無音／clip表示、実機スクリーンリーダー確認は未完了または未検証。設定・部分入力統合は実装済み、描画適用とruntime受入れは pending とする。

## 概要

ArtifactStudio のアクセシビリティ基盤。既存の `AccessibilitySettings`（利き手・色覚異常補正・大ターゲット・高コントラスト・フォントスケール・ホバー依存低減）の**コード適用網羅率を高め**、現状欠落している運動障碍者向けの**スティッキーキー**、**シングルハンドモード**、視覚障碍者向けの**ビューポート拡大鏡**を新設する。

## 現状とギャップ

### 既存の強み

| 機能 | 状態 | 備考 |
|------|------|------|
| 色覚異常補正（3種） | ✅ 実装済み | Brettel-Vienot-Mollon。StatusBar, Timeline で適用 |
| 利き手反転（コンテキストメニュー） | ✅ 実装済み | 3ファイルで適用 |
| ショートカット再割り当て | ✅ 実装済み | `ShortcutBindings` + JSON 設定 |
| スクリーンリーダー基盤 | ✅ 実装済み | `setAccessibleName/Description` が広範に使用。OS 標準 TTS に委譲 |

### 適用ギャップ（設定はあるがコード適用が不十分）

| 設定 | 設定UI | コード適用箇所 |
|------|--------|--------------|
| `preferLargeTargets` | ✅ | `scaledSize()` が数ファイルで使われるが、全てのインタラクティブ要素に未適用 |
| `preferHighContrastHints` | ✅ | TransformGizmo、3D Gizmo、Composition Overlay、Timeline の描画へ適用済み |
| `reduceHoverDependency` | ✅ | Timeline と Timeline Widget の複数経路へ適用。全 UI 網羅は未確認 |
| `fontScalePercent` | ✅ | 汎用的だがシステムフォントへの伝播経路が不透明 |

### 完全に欠落している機能

| カテゴリ | 機能 | 優先度 |
|----------|------|--------|
| 運動 | スティッキーキー（修飾キーのトグル保持） | 🟡 基盤実装済み。各モードの入力受入れ未確認 |
| 運動 | シングルハンドモード（マウスボタン→Ctrl/Shift 割当） | 🟡 XButton の状態追跡まで実装。合成修飾イベントの到達性未確認 |
| 運動 | キーリピート抑制（バウンスキー/スローキー） | 🟡 中（OS設定と重複しうる） |
| 視覚 | ビューポート拡大鏡 | 🔴 設定/UIのみ。描画経路未実装 |
| 視覚 | カスタムカーソル拡大 | 🟡 中 |
| 視覚 | アニメーション無効化設定 | 🟡 中 |
| 聴覚 | 波形絶対値表示 + クリップ/無音区間視覚インジケーター | 🟡 中 |
| 認知 | 簡易モード（パネル折りたたみ + 必要最小限 UI） | 🟢 低（構造変更が大きい） |

## Phase 1: 高コントラストヒントの実適用（実装済み・受入れ待ち）

**目的**: 既存設定 `preferHighContrastHints` を実際の UI に反映させる。主要なギズモ・オーバーレイ・Timeline 描画への適用を確認済み。

**変更箇所**:

| 対象 | 変更 |
|------|------|
| TransformGizmo ハンドル | `preferHighContrastHints` 時に線幅 +30%、色の輝度差 1.2x |
| マスク頂点/ベジェハンドル | ハンドル半径 +3px、線色の彩度最大化 |
| Artifact3DGizmo 軸矢印 | 同様の線幅・色強調 |
| タイムラインカーソル/選択範囲 | カーソル線幅 +1px、選択範囲の縁取り追加 |
| StatusBar 状態インジケーター | すでに `adjustColorForDeficiency` 使用、コントラスト追加 |
| グリッド/ガイド線 | 線幅 +50%、不透明度 min 0.4 |

**実装方針**: `Accessibility::contrastScale()` を各描画パスのスタイル定数に掛ける。新規シグナル不要（静的な設定値の読み取りのみ）。

**ファイル**:
- `Artifact/src/Widgets/Render/TransformGizmo.cpp`
- `Artifact/src/Widgets/Render/Artifact3DGizmo.cpp`
- `Artifact/src/Widgets/Render/ArtifactCompositionRenderOverlay.cpp`
- `Artifact/src/Widgets/Timeline/ArtifactTimelineTrackPainterView.cpp`

---

## Phase 2: ホバー依存低減の実適用

**目的**: `reduceHoverDependency()` の適用を Timeline の1箇所から全ホバー情報表示へ拡大。

**変更**:

| 対象 | ホバー依存低減時 |
|------|------------------|
| ツールバーボタン | ツールチップを常時ステータスバーに表示（ホバー不要） |
| タイムラインマーカー情報 | 常時表示（既存1箇所を踏襲） |
| レイヤーパネル | レイヤー名・サムネイルサイズの拡大＋常時プロパティサマリ表示 |
| ビューポート情報オーバーレイ | レイヤー名・フレーム番号を常時オーバーレイ |
| コンテキストメニュー | メニュー項目間隔拡大（`scaledSize` と連動） |

---

## Phase 3: スティッキーキー（入力基盤実装済み）

**目的**: Ctrl/Shift/Alt を押し続けられないユーザー向け。修飾キーを**トグル式**にし、1回押しで ON、もう1回で OFF。

**仕様**:

```
CapsLock ライクな挙動だが、次の通常キー入力で自動解除する方式も選択可能

設定:
  - 有効/無効
  - モード: "ラッチ"（次キーで解除） / "ロック"（手動解除のみ） / "両方"
  - 対象キー: Ctrl / Shift / Alt / Win（個別設定）
  - フィードバック: ステータスバーに修飾キー状態表示 / サウンド（OS 連携）

実装:
  - QApplication::installEventFilter で keyPress/keyRelease をフィルタ
  - トグル状態を ArtifactAppSettings に保持
  - ステータスバーにインジケーター（Phase 2 の常時表示と統合）
```

**ファイル**:
- `Artifact/src/Settings/AccessibilitySettings.cpp` — スティッキーキー設定追加
- `Artifact/src/Widgets/ArtifactStatusBar.cpp` — 修飾キー状態表示
- `Artifact/src/AppMain.cpp` — グローバルイベントフィルタ登録

---

## Phase 4: シングルハンドモード（部分実装）

**目的**: 片手でマウス操作中に修飾キーを押せないユーザー向け。マウスの**サイドボタン**や**右クリック長押し**に Ctrl/Shift を割り当て。

**仕様**:

```
デフォルトバインディング:
  - マウスボタン4（戻る）→ Shift
  - マウスボタン5（進む）→ Ctrl
  - 右ボタン長押し（500ms）→ Alt

ユーザー設定:
  - 全マウスボタン + 修飾キーの組み合わせを ShortcutBindings JSON で設定可能
  - 有効/無効のグローバルトグル（Alt+Shift+M 等）

実装:
  - QWidget::mousePressEvent / mouseReleaseEvent の共通フィルタ
  - マウスボタン押下中は対応する修飾キーを QApplication に注入
  - 元のマウスボタン機能はボタン単独押し（250ms以内離し）で発動、長押しで修飾キー
```

**ファイル**:
- `Artifact/src/AppMain.cpp` — グローバルマウスフィルタ
- `ArtifactCore/src/UI/ShortcutBindings.cpp` — マウスボタンバインディング追加
- `Artifact/src/Settings/AccessibilitySettings.cpp` — シングルハンド設定

---

## Phase 5: ビューポート拡大鏡（実装済み・受入れ待ち）

**目的**: フォントスケールの設定を超えて、ビューポートの任意領域をピクセル単位で拡大表示する。弱視ユーザーが細かいマスク頂点やギズモハンドルを正確に操作するための補助。

**仕様**:

```
起動: ショートカット（デフォルト: Alt+Z）またはツールバーボタン

表示:
  - マウス位置を中心に 200x200px の矩形領域を 2〜8x に拡大
  - 半透明オーバーレイ（ビューポート右下に固定表示）
  - 拡大率はマウスホイールで変更

挙動:
  - 拡大鏡内では通常のクリック・ドラッグ操作が透過的にビューポートに伝播
  - 座標変換: 拡大鏡の位置と拡大率から元のビューポート座標を逆算
  - カラーフィルタ: `adjustColorForDeficiency` を適用した描画も選択可能

実装:
  - CompositionRenderController のオーバーレイ描画パスで実装
  - ビューポートの最終フレームバッファから指定領域をキャプチャし拡大描画
  - Diligent readback は使わず、すでに CPU 側にあるプレビュー画像（ramPreview）を利用
```

**ファイル**:
- `Artifact/src/Widgets/Render/ArtifactCompositionRenderController.cpp`
- `Artifact/src/Widgets/Render/ArtifactCompositionRenderOverlay.cpp`

---

## Phase 6: アニメーション無効化と操作タイムアウト（低優先）

**目的**: 前庭障害・光過敏性てんかんのユーザー向け。

| 項目 | 仕様 |
|------|------|
| UI トランジション無効化 | `QWidget::setUpdatesEnabled` 一括制御。ドックのスライドアニメ等を即時切替に |
| タイムラインスクラブ時プレビュー抑制 | 現状すでに `viewportInteracting_` 中のキャッシュ利用は抑制済み。高速更新の抑止を追加 |
| ツールチップ表示時間延長 | 既存の Qt デフォルト (-1 = システム設定依存) を明示的に 5000ms 以上に設定 |

---

## Phase 7: 標準 QAction セマンティクス（初期実装済み・受入れ待ち）

**目的**: QAction を QWidget API で扱わず、Qt が提供する action metadata を一貫して
利用する。メニュー構造や command dispatch を変えず、支援技術・status bar・ツールチップ
へ渡す文言の正規の所有者を action に保つ。

| 情報 | 正規 API | 方針 |
|---|---|---|
| 操作名 | QAction::text() | 表示名と同じ翻訳済み文字列。重複した accessible-name は保持しない |
| 操作説明 | QAction::toolTip() / statusTip() | 詳細 tooltip を status tip に補完。未指定時は mnemonic 除去済み text |
| キーボード操作 | QAction::shortcut() | 既存の ShortcutBindings だけを定義元とする |
| icon-only 操作 | 表示 widget の setAccessibleName/Description() | QToolButton 等の QWidget 側で設定する |

**初期実装**: Artifact/src/Widgets/Menu/ArtifactLayerMenu.cppm で、Layer menu の
通常 action と遅延生成 submenu action に status hint を補完する。加えて、Edit /
Composition / Animation / View / Render / Time / Option / Help / Script / Test /
Effect menu の QAction 呼び出しを toolTip / statusTip へ移行した。

**完了条件**

- QAction へ QWidget 専用の accessible setter を呼ばない。
- Layer menu の通常 action と遅延生成 submenu action が空の status hint を持たない。
- 既存 action の明示 status tip、shortcut、enabled/checkable 状態、dispatch 経路を変更しない。

**次段階**

1. File / Edit / Composition / Animation / View / Render / Time menu を同じ静的監査へ追加する。
2. icon-only toolbar action は、既存どおり実体 QToolButton へ name/description を設定する。
3. OS スクリーンリーダーで menu item の name、shortcut、disabled/checkable state を確認する。
4. 標準 action metadata で表せない複合 menu item が確認された場合だけ、局所的な
   QWidgetAction + QAccessibleWidget を設計レビュー対象とする。

---

## 実装優先順位

| Phase | 内容 | コスト | 効果範囲 | リスク |
|-------|------|--------|---------|--------|
| 1 | 高コントラスト実適用 | 低（描画定数の変更） | 全ビューポートユーザー | 極小 |
| 2 | ホバー依存低減拡大 | 中（複数ウィジェット） | 全 UI | 小 |
| 3 | スティッキーキー | 中（イベントフィルタ） | 運動障碍者 | 中（他ショートカットとの競合） |
| 4 | シングルハンド | 中（マウスフィルタ） | 運動障碍者 | 中（右クリック長押しの誤爆） |
| 5 | 拡大鏡 | 高（オーバーレイ描画） | 弱視ユーザー | 低 |
| 6 | アニメーション無効化 | 低 | 前庭/光過敏 | 極小 |
| 7 | 標準 QAction セマンティクス | 低 | menu 全体 | 極小 |

## 変更対象ファイル一覧

| ファイル | Phase |
|----------|-------|
| `Artifact/src/Settings/AccessibilitySettings.cpp` | 3, 4 |
| `Artifact/include/Settings/AccessibilitySettings.ixx` | 3, 4 |
| `Artifact/src/AppMain.cpp` | 3, 4 |
| `Artifact/src/Widgets/ArtifactStatusBar.cpp` | 2, 3 |
| `Artifact/src/Widgets/Render/TransformGizmo.cpp` | 1 |
| `Artifact/src/Widgets/Render/Artifact3DGizmo.cpp` | 1 |
| `Artifact/src/Widgets/Render/ArtifactCompositionRenderOverlay.cpp` | 1, 5 |
| `Artifact/src/Widgets/Render/ArtifactCompositionRenderController.cpp` | 5 |
| `Artifact/src/Widgets/Timeline/ArtifactTimelineTrackPainterView.cpp` | 1, 2 |
| `Artifact/src/Widgets/Dialog/ApplicationSettingDialog.cpp` | 3, 4 |
| `ArtifactCore/include/UI/ShortcutBindings.ixx` | 4 |
| `ArtifactCore/src/UI/ShortcutBindings.cpp` | 4 |
