# MILESTONE: コンポジション特徴ベクトルの実利用（#32）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元提案:** `docs/analysis/NEW_FEATURE_PROPOSALS_2026-11-29.md` §2.2
**優先度:** 効果 中 / コスト M

## 1. 目的

既に実装されている「コンポジションを数値ベクトル化する」API を、テンプレート類似検索／AI ツールの入力として実際に使えるようにする。JSON を ad-hoc に読む代替手段を置き換える。

## 2. 現状（静的事実）

- `Artifact/include/Composition/MetadataVectorizer.ixx:46-92`: `vectorizeMetadata()` / `vectorizeMetadataWithSize()` / `extractMetadataComponents()` を公開。
- `Artifact/src/Composition/MetadataVectorizer.cpp:87-167`: 再生時間・FPS・サイズ・レイヤー数・キー数・複雑さの実特徴を計算。
- `Artifact/` 全体で `import Composition.MetadataVectorizer;` の利用箇所がゼロ。
- `docs/analysis/MISSING_MODULES_2026-08-01.md:20` はクラス存在を記録するのみ。
- `MILESTONE_AI_TOOLING_EXPANSION_2026-04-21.md` / `MILESTONE_AI_MCP_TOOL_BRIDGE_2026-04-10.md` は AI 配管で、特徴ベクトルは扱わない。

## 3. スコープ

### 対象

- 既存ベクトライザを呼ぶ薄いサービス API（新規シグナル禁止）
- 類似度計算（コサイン等）と上位 N 件の取得
- AI ツール／MCP ブリッジからの参照手段

### 非対象

- 新しい埋め込みモデルの導入
- コンポジション検索 UI の拡張（#13 と別）

## 4. 実装フェーズ

### Phase 1: 契約の確定

1. ベクトルの次元順・正規化を 1 か所で定義（現在の実装に合わせる）
2. 特徴が欠けるコンポ（空／読み込み中）の扱いを明文化
3. 既存ベクトライザの出力が変わらないこと

### Phase 2: 類似検索

1. ベクトル間の類似度を計算する純粋関数を追加
2. プロジェクト内コンポを走査して上位 N 件を返す
3. 走査はコールドパスで行い、フレーム中はキャッシュを読む

### Phase 3: 検証

1. 同一コンポの類似度が 1.0
2. FPS だけ違うコンポが近い値になる
3. 1000 コンポで許容時間内

## 5. 受入条件

- [ ] ベクトライザが本番から呼ばれる
- [ ] 類似度が計算できる
- [ ] 空コンポでクラッシュしない
- [ ] ホットパスでベクトルを再計算しない

## 6. リスク

- 特徴のスケール差（時間 vs レイヤー数）で距離が偏る
- ベクトル定義を変えると既存の保存データと不一致になる（現状未保存なので影響小）

## 7. 見積

Phase 1: 3h / Phase 2: 8–12h / Phase 3: 4h → 合計 15–19h

## 8. 未検証・要確認

- `vectorizeMetadataWithSize()` がどの尺寸を正規化に使うか
- AI ツール側の既存入力形式（JSON か構造体か）
