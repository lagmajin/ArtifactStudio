# テキストレイヤーのオートサイズ調整の実装

**ステータス:** In Progress

**最終更新:** 2026-08-16
**マイルストーン**: M-TX-1 Text Layer Auto-Size Adjustment
**作成日**: 2026-04-10
**最終更新**: 2026-08-15
**見積もり**: 5-7h
**優先度**: Low (細かいUX改善)

## 概要

After Effects のテキストレイヤーで、文字数変更時に自動的にバウンディングボックスを調整する。
テキスト編集時の手動調整の手間を減らす。

## Update 2026-08-15

- `ArtifactTextLayer` には `text.layoutMode`、`text.maxWidth`、`text.boxHeight` があり、`maxWidth = 0`／`boxHeight = 0` を自動幅・自動高さとして扱う説明と、glyph bounds／source size の計算経路を確認できる。
- Text Property 側への layout mode、最大幅、高さ、wrap、alignment などの表示・保存経路は実装済み。文字内容や font size、source-text keyframe も既存の property／JSON 経路に接続されている。
- ただし仕様にある `Off / Width / Height / Width and Height` の明示的 Auto-Size モード、アンカー固定方向、`Scale to Fit / Scale to Fill`、最小／最大サイズ制限、変更時の専用 undo／runtime 受入は現行コード上で未確認。現状は「自動幅／固定幅・自動高さ」のレイアウト設定が中心で、マイルストーン全体は部分実装。

## 機能仕様

### オートサイズモード
**新規プロパティ追加:**
- `Auto-Size`: テキスト変更時に自動的にサイズ調整
- 設定値: `Off`, `Width`, `Height`, `Width and Height`

**動作例:**
```
元のテキスト: "Hello" (幅: 100px)
テキスト変更: "Hello World" → 自動的に幅: 150px に拡張
```

### アンカーポイント考慮
- 左上固定: 右方向に拡張
- 中央固定: 両方向に拡張
- 右下固定: 左方向に拡張

### スケーリングモード
- `Scale to Fit`: 指定サイズ内に収まるよう自動スケーリング
- `Scale to Fill`: 指定サイズを埋めるようスケーリング
- 最小/最大サイズ制限

### 実装要件
- テキスト変更時のリアルタイム適用
- プロパティパネルのUI追加
- undo/redo 対応
- 既存テキストレイヤーへの後付け適用

### 実装場所
- `Artifact/src/Layers/Text/ArtifactTextLayer.cppm` (拡張)
- UI: プロパティパネルのテキストセクション

## 技術的考慮
- フォントメトリクスの計算
- 複数行テキスト対応
- パフォーマンス: テキスト変更時の負荷軽減

## AEとの差別化
- より詳細なサイズ調整オプション
- アンカーポイントを考慮した調整
- スケーリングモードの追加

## テストケース
- 各種テキスト変更での自動調整
- アンカーポイント別の動作確認
- 複数行テキストの処理
- undo/redo の動作
