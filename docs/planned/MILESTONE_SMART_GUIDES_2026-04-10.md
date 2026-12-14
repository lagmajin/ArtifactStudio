# スマートガイドシステムの実装

**ステータス:** In Progress

**最終更新:** 2026-08-15
**マイルストーン**: M-CO-4 Smart Guides System
**作成日**: 2026-04-10
**見積もり**: 10-12h
**優先度**: Low (細かいUX改善)

## 2026-08-15 現行コード照合

- ✅ `TransformGizmo` に他レイヤーの bounds／edge／center、composition の基準、spacing を使う `SnapGuideSet` と snap 判定があり、移動／リサイズへ接続されている。
- ✅ `CompositionRenderController` は show／snap-to-guides 状態、検出線、projected snap guide を保持し、viewport overlay へ描画する。距離系 spacing guide も存在する。
- ✅ ViewMenu／Composition Editor／Toolbar からガイド表示とスナップを切り替えられ、ショートカット、設定保存、view preset への保存／復元経路がある。
- ⚠️ 現行実装で確認できる主対象は bounds／center／edge／spacing と composition guide で、旧案にある全ターゲット（grid、custom guide、safe area）やターゲット別色／持続時間／感度設定が統一設定として揃っていることは確認できない。
- ⏳ ドラッグ中の予測線・距離／角度ラベルの全操作、詳細設定 UI、高DPI／大量レイヤー性能、runtime スナップ精度 QA は未完了。

## 概要

After Effects のスマートガイド機能を再現し、レイヤー配置時の自動ガイド表示で精密な位置調整を支援。
デザインツールのような直感的な配置を可能にする。

## 機能仕様

### ガイド検出
**自動検出ターゲット:**
- 他のレイヤーの端/中心線
- コンポジションの端/中心線
- グリッド線
- ガイド線 (カスタム)
- セーフエリア

### スマート表示
**状況に応じたガイド:**
- ドラッグ中の予測線表示
- 距離/角度の数値表示
- 色の自動調整 (ターゲット別)
- スナップ範囲の視覚化

### 設定オプション
**詳細制御:**
- ガイドの表示色設定
- 検出感度の調整
- ターゲット種別のON/OFF
- ガイドの持続時間

### 実装要件
- 既存トランスフォームシステム拡張
- リアルタイムパフォーマンス
- 設定保存
- 高DPI対応

### 実装場所
- `Artifact/src/Core/Guides/ArtifactSmartGuidesManager.cpp` (新規)
- UI統合: コンポジションエディタ

## 技術的考慮
- ガイド検出のアルゴリズム
- 描画パフォーマンス
- メモリ使用量の最適化

## AEとの差別化
- より詳細なガイド設定
- 視覚的フィードバックの充実
- パフォーマンスの最適化

## テストケース
- 各種ターゲットへのガイド表示
- スナップ精度の確認
- パフォーマンス劣化の測定
- 設定変更の反映
