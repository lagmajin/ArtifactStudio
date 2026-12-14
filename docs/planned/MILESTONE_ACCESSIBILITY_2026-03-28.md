> **SUPERSEDED** — 2026-08-04: 統合先 [MILESTONE_ACCESSIBILITY_AND_LEFT_HANDED_UI_2026-06-28.md](MILESTONE_ACCESSIBILITY_AND_LEFT_HANDED_UI_2026-06-28.md)

# アクセシビリティ改善 Milestone

**最終更新:** 2026-11-10

**作成日:** 2026-03-28  
**ステータス:** 部分実装（キーボードフォーカス基盤・スクリーンリーダーラベルは主要UIへ適用、全操作検証待ち）  
実装追加: TimelineとComposition ViewをStrongFocusおよびAccessible Name/Description対応。
実装追加: Property EditorにQt標準QFocusFrameを追加し、キーボードフォーカスを可視化。
実装追加: TimelineにもQt標準QFocusFrameを追加し、フォーカス表示を統一。
実装追加: Curve EditorにAccessible Name/Descriptionを設定。
実装追加: Contents ViewerにAccessible Name/Descriptionを設定。
実装追加: Project ViewにAccessible Name/Descriptionを設定。
実装追加: Asset BrowserをStrongFocusおよびAccessible Name/Description対応。
実装追加: InspectorにAccessible Name/Descriptionを設定。
実装追加: Composition EditorにAccessible Name/Descriptionを設定。
実装追加: 3D Model ViewにAccessible Name/Descriptionを設定。
実装追加: Timeline Layer PanelにAccessible Name/Descriptionを設定。
実装追加: Tool Options BarにAccessible Name/Descriptionを設定。
**関連コンポーネント:** 全 UI コンポーネント

---

## 概要

全てのユーザーが利用可能なアクセシビリティ機能を実装する。

---

## 機能要件

### ★★★ 必須機能

#### 1. キーボードナビゲーション

- 全操作のキーボード対応
- フォーカスの可視化
- ショートカットのカスタマイズ

**工数:** 12-16 時間

#### 2. スクリーンリーダー対応

- UI 要素の説明
- 状態の音声通知
- 適切なラベル付け

**工数:** 10-14 時間

#### 3. ハイコントラストテーマ

- 高コントラストモード
- 色覚多様性対応
- フォントサイズ調整

**工数:** 8-10 時間

### ★★ 重要機能

#### 4. 音声操作

- 音声コマンド
- 音声フィードバック
- ハンズフリー操作

**工数:** 16-20 時間

#### 5. 操作補助

- マウス操作の代替
- 振戦補正
- ドラッグの代替操作

**工数:** 10-12 時間

### ★ 推奨機能

#### 6. 学習支援

- インタラクティブチュートリアル
- ツールチップの拡充
- ショートカットの視覚化

**工数:** 8-10 時間

---

## 優先度別実装計画

### P0（必須）

| 項目 | 工数 | 優先度 |
|------|------|--------|
| **キーボードナビゲーション** | 12-16h | 🔴 高 |
| **スクリーンリーダー** | 10-14h | 🔴 高 |

### P1（重要）

| 項目 | 工数 | 優先度 |
|------|------|--------|
| **ハイコントラスト** | 8-10h | 🟡 中 |
| **操作補助** | 10-12h | 🟡 中 |

### P2（推奨）

| 項目 | 工数 | 優先度 |
|------|------|--------|
| **音声操作** | 16-20h | 🟢 低 |
| **学習支援** | 8-10h | 🟢 低 |

**合計工数:** 64-82 時間

---

## Phase 構成

### Phase 1: キーボードナビゲーション

- 目的:
  - マウス不使用で全操作を可能に

- 作業項目:
  - Tab キーでのフォーカス移動
  - ショートカットの統一
  - フォーカスインジケーター

- 完了条件:
  - 全操作がキーボードで可能
  - 現在のフォーカスが明確

- 実装案:
  ```cpp
  // フォーカスインジケーター
  void ArtifactPropertyWidget::focusInEvent(QFocusEvent* event) {
      setStyleSheet("border: 2px solid #0078D4;");  // 明確な枠線
      QToolTip::showText(mapToGlobal(rect().center()), 
                         toolTip(), this);
  }
  
  // ショートカット登録
  QShortcut* shortcut = new QShortcut(QKeySequence("Ctrl+S"), this);
  connect(shortcut, &QShortcut::activated, this, &ArtifactPropertyWidget::save);
  ```

### Phase 2: スクリーンリーダー対応

- 目的:
  - 視覚障害者が利用可能に

- 作業項目:
  - 適切なラベル付け
  - 状態変化の通知
  - 見出し構造の整備

- 完了条件:
  - スクリーンリーダーで全情報が読み上げ
  - 状態変化が通知される

- 実装案:
  ```cpp
  // 適切なラベル
  button->setAccessibleName("Save Project");
  button->setAccessibleDescription("Saves the current project to disk");
  
  // 状態変化の通知
  void onProgressChanged(int value) {
      progressBar->setValue(value);
      
      // スクリーンリーダーに通知
      QAccessibleValueChangeEvent event(progressBar, value);
      QAccessible::updateAccessibility(&event);
  }
  ```

### Phase 3: ハイコントラストテーマ

- 目的:
  - 視認性の向上

- 作業項目:
  - ハイコントラスト CSS
  - 色覚多様性パレット
  - フォントサイズスケーリング

- 完了条件:
  - コントラスト比 7:1 以上
  - 色覚多様性でも識別可能

- 実装案:
  ```css
  /* ハイコントラストテーマ */
  [data-theme="high-contrast"] {
      --background: #000000;
      --foreground: #FFFFFF;
      --accent: #FFFF00;
      --link: #00FFFF;
      
      /* コントラスト比 7:1 以上 */
      color: #FFFFFF;
      background-color: #000000;
  }
  
  /* 色覚多様性対応パレット */
  .status-success { background: #0077BB; }  /* 青 */
  .status-error { background: #EE3377; }    /* 赤 */
  .status-warning { background: #EE7733; }  /* 橙 */
  ```

### Phase 4: 操作補助

- 目的:
  - 運動障害への対応

- 作業項目:
  - マウス操作の代替
  - 振戦補正
  - スイッチコントロール

- 完了条件:
  - 代替操作で全機能を利用可能
  - 振戦の影響を最小化

### Phase 5: 音声操作

- 目的:
  - ハンズフリー操作

- 作業項目:
  - 音声コマンド認識
  - 音声フィードバック
  - オフライン音声認識

- 完了条件:
  - 主要操作を音声で可能
  - 結果を音声で通知

### Phase 6: 学習支援

- 目的:
  - 初心者へのサポート

- 作業項目:
  - インタラクティブチュートリアル
  - コンテキストヘルプ
  - ショートカットの視覚化

- 完了条件:
  - 機能の使い方がすぐにわかる
  - ショートカットを記憶しやすい

---

## 技術的課題

### 1. レガシーコードとの互換性

**課題:**
- 既存 UI のアクセシビリティ対応

**解決案:**
- 段階的なリファクタリング
- 後方互換性の維持
- テストの充実

### 2. パフォーマンス

**課題:**
- アクセシビリティ機能のオーバーヘッド

**解決案:**
- 遅延評価
- オプション化
- キャッシュの活用

### 3. 多様なニーズへの対応

**課題:**
- 一人ひとりの異なる要件

**解決案:**
- カスタマイズ性の向上
- プロファイル機能
- ユーザーフィードバックの収集

---

## 期待される効果

### アクセシビリティ

| 指標 | 現在 | 改善後 |
|------|------|--------|
| **キーボード操作** | 一部 | 100% |
| **スクリーンリーダー** | 未対応 | 完全対応 |
| **コントラスト** | 4.5:1 | 7:1+ |

### ユーザー体験

- 障害の有無に関わらず利用可能
- 多様な操作法を選択
- 学習コストの低減

---

## 関連ドキュメント

- `docs/planned/MILESTONE_UI_UX_UNIFICATION_2026-03-28.md` - UI/UX 統一
- `docs/planned/MILESTONES_BACKLOG.md` - 全体バックログ

---

## 実装順序の推奨

1. **Phase 1: キーボードナビゲーション** - 必須
2. **Phase 2: スクリーンリーダー** - 必須
3. **Phase 3: ハイコントラスト** - 視認性向上
4. **Phase 4: 操作補助** - 運動障害対応
5. **Phase 5: 音声操作** - ハンズフリー
6. **Phase 6: 学習支援** - 初心者サポート

---

**文書終了**

## Static audit follow-up (2026-07-25)

- Major widgets now have accessible names/descriptions and focus policy/visualization, with shared accessibility settings covering target size, contrast hints, font scale, color-deficiency assistance, and reduced hover dependency.
- This supports a partial Phase 1-3 foundation, but does not prove the stated “all operations keyboard-accessible” or “all information screen-reader announced” criteria. State-change announcements and complete keyboard traversal were not confirmed repository-wide.
- Voice control, tremor/precision assistance, switch-control alternatives, and learning/tutorial support remain unimplemented or outside the confirmed scope.
- The original CSS example is not adopted: repository rules prohibit adding new QtCSS; palette/style/theme-token approaches remain the valid implementation boundary.
- Runtime focus traversal, screen-reader output, and contrast-ratio verification were not performed.
