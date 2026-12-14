# プラグインシステム Milestone

**最終更新:** 2026-08-16

**作成日:** 2026-03-28  
**ステータス:** 計画中  
**関連コンポーネント:** Effect System, Layer System, Tool System, Scripting

## Update 2026-08-15

- `ArtifactPluginLoader`／`PluginLayerFactory` は DLL の検出・API／export 検証、layer plugin の登録入口を持つ。`ArtifactPluginSandbox` は subprocess、heartbeat、crash／restart／fail callback を提供する。
- `WorkspaceAutomation` と Python hook／ScriptRuntime には、レイヤー・エフェクト・keyframe・render queue・template 等を操作する API があり、当初計画の scripting／batch 基盤は大きく進んでいる。
- 一方、標準化された effect plugin の実処理／自動 UI、custom tool／toolbar 登録、format plugin の共通契約、署名／quarantine／ABI compatibility、OS 権限制限、install／dependency／update manager は未完了または未確認。
- 判定: **loader／layer plugin／sandbox／scripting の基盤は部分実装。完成した第三者向け plugin ecosystem と runtime compatibility は未達。ビルド・外部 plugin 実機検証は未実施。**

---

## 概要

サードパーティ製のプラグインを可能にする拡張システムを実装する。

---

## 機能要件

### ★★★ 必須機能

#### 1. エフェクトプラグイン

- カスタムエフェクトの読み込み
- パラメータ UI の自動生成
- プレビュー機能

**工数:** 12-16 時間

#### 2. レイヤープラグイン

- カスタムレイヤータイプの追加
- 描画処理の拡張
- プロパティの追加

**工数:** 10-14 時間

#### 3. スクリプティング API

- Python/JavaScript API
- マクロ記録
- バッチ処理

**工数:** 16-20 時間

### ★★ 重要機能

#### 4. ツールプラグイン

- カスタムツールの追加
- ショートカット登録
- ツールバー統合

**工数:** 8-10 時間

#### 5. ファーマットプラグイン

- カスタットファイル形式のインポート/エクスポート
- コーデックの追加
- メタデータの拡張

**工数:** 10-12 時間

### ★ 推奨機能

#### 6. プラグインマネージャー

- インストール/アンインストール
- 依存関係管理
- 更新チェック

**工数:** 8-10 時間

#### 7. マーケットプレイス

- プラグインの共有
- レビュー/評価
- 検索機能

**工数:** 12-16 時間

---

## 優先度別実装計画

### P0（必須）

| 項目 | 工数 | 優先度 |
|------|------|--------|
| **エフェクトプラグイン** | 12-16h | 🔴 高 |
| **スクリプティング API** | 16-20h | 🔴 高 |

### P1（重要）

| 項目 | 工数 | 優先度 |
|------|------|--------|
| **レイヤープラグイン** | 10-14h | 🟡 中 |
| **ツールプラグイン** | 8-10h | 🟡 中 |

### P2（推奨）

| 項目 | 工数 | 優先度 |
|------|------|--------|
| **フォーマットプラグイン** | 10-12h | 🟢 低 |
| **プラグインマネージャー** | 8-10h | 🟢 低 |
| **マーケットプレイス** | 12-16h | 🟢 低 |

**合計工数:** 76-98 時間

---

## Phase 構成

### Phase 1: エフェクトプラグイン基盤

- 目的:
  - サードパーティ製エフェクトを可能に

- 作業項目:
  - プラグインインターフェース定義
  - DLL/共有ライブラリの読み込み
  - パラメータシリアライズ

- 完了条件:
  - 外部エフェクトを読み込み可能
  - パラメータ UI が自動生成

- 実装案:
  ```cpp
  // プラグインインターフェース
  class IEffectPlugin {
  public:
      virtual QString name() const = 0;
      virtual QString version() const = 0;
      virtual QList<EffectParameter> parameters() const = 0;
      virtual void process(QImage& image, const QMap<QString, QVariant>& params) = 0;
  };
  
  // プラグインの読み込み
  QPluginLoader loader(path);
  QObject* plugin = loader.instance();
  IEffectPlugin* effect = qobject_cast<IEffectPlugin*>(plugin);
  
  if (effect) {
      // パラメータ UI を自動生成
      for (const auto& param : effect->parameters()) {
          createWidget(param);
      }
  }
  ```

### Phase 2: スクリプティング API

- 目的:
  - 自動化と拡張を可能に

- 作業項目:
  - Python バインディング
  - アプリケーションオブジェクトの公開
  - マクロ記録

- 完了条件:
  - Python から全操作が可能
  - マクロの記録/再生

- 実装案:
  ```python
  # Python API 例
  import artifact
  
  app = artifact.Application.instance()
  project = app.currentProject()
  comp = project.createComposition("New Comp", 1920, 1080)
  
  layer = comp.addSolidLayer(255, 0, 0, "Red Solid")
  layer.position = (960, 540)
  layer.scale = (100, 100)
  
  # キーフレーム設定
  layer.position.addKeyframe(0, (960, 540))
  layer.position.addKeyframe(30, (960, 400))
  
  # エフェクト追加
  effect = layer.addEffect("Blur")
  effect.amount = 50
  ```

### Phase 3: レイヤープラグイン

- 目的:
  - カスタムレイヤータイプを追加

- 作業項目:
  - レイヤーインターフェース
  - 描画コールバック
  - プロパティ拡張

- 完了条件:
  - カスタムレイヤーを作成可能
  - タイムラインに表示

### Phase 4: ツールプラグイン

- 目的:
  - カスタムツールを追加

- 作業項目:
  - ツールインターフェース
  - マウスイベント処理
  - ツールバー統合

- 完了条件:
  - カスタムツールを利用可能
  - ショートカット登録

### Phase 5: フォーマットプラグイン

- 目的:
  - ファイル形式を拡張

- 作業項目:
  - インポーター/エキスポートインターフェース
  - コーデック登録
  - メタデータ処理

- 完了条件:
  - カスタット形式をインポート/エクスポート

### Phase 6: プラグインマネージャー

- 目的:
  - プラグイン管理を容易に

- 作業項目:
  - インストール UI
  - 依存関係チェック
  - 更新通知

- 完了条件:
  - ワンクリックでインストール
  - 依存関係が自動解決

---

## 技術的課題

### 1. ABI 互換性

**課題:**
- バージョン間の互換性保証

**解決案:**
- 安定した C API
- バージョン番号の埋め込み
- 後方互換性の維持

### 2. セキュリティ

**課題:**
- マルウェアのリスク

**解決案:**
- サンドボックス実行
- 署名の検証
- パーミッション管理

### 3. パフォーマンス

**課題:**
- プラグインのオーバーヘッド

**解決案:**
- ネイティブコードの許可
- バッチ処理の最適化
- キャッシュの活用

---

## 期待される効果

### 拡張性

| 指標 | 現在 | 改善後 |
|------|------|--------|
| **エフェクト数** | 標準のみ | 無制限 |
| **自動化** | 手動 | スクリプト |
| **カスタマイズ** | 限定 | 自由 |

### エコシステム

- サードパーティ製プラグイン
- コミュニティの活性化
- 機能の急速な拡充

---

## 関連ドキュメント

- `docs/planned/MILESTONE_FEATURE_EXPANSION_2026-03-25.md` - 機能拡張
- `docs/planned/MILESTONES_BACKLOG.md` - 全体バックログ

---

## 実装順序の推奨

1. **Phase 1: エフェクトプラグイン** - 需要大
2. **Phase 2: スクリプティング** - 自動化基盤
3. **Phase 3: レイヤープラグイン** - 拡張性向上
4. **Phase 4: ツールプラグイン** - 操作性向上
5. **Phase 5: フォーマット** - 互換性向上
6. **Phase 6: マネージャー** - UX 向上

---

**文書終了**

## 2026-07-25 実装監査

`ArtifactPluginRegistry` の登録・activate/deactivate・category 検索、`ArtifactPluginLoader` の探索・動的ロード、LayerPluginAdapter／PluginLayerFactory、OFX／VST 系の個別ホスト、PluginSandbox の subprocess／heartbeat／crash callback、Script API／hot reload の基盤は確認した。一方、汎用プラグイン契約による effect／layer／tool／format の一貫した自動UI、依存関係解決、インストール／アンインストール／更新、マーケットプレイス、完全なマクロ記録・batch API、実プラグイン互換性は確認できない。したがってプラグイン基盤は部分実装で、当初 milestone の必須・重要・推奨機能は未完了・runtime 未検証とする。
