# マイルストーン: Image Sequence Workflow Completion

**ステータス:** In Progress

> 開始日: 2026-07-27
> 状態: Implementation complete (runtime verification pending)

**最終更新:** 2026-10-02

## 目的

静止画・連番画像を、Asset BrowserからCompositionへの投入まで一貫した素材として扱えるようにする。動画デコード対応には依存せず、連番画像の編集・確認・再リンク・プレビューの完成度を優先する。

## 現状

- 連番候補の検出と欠番によるグループ分割を実装済み。
- `ImageSequenceSource` に限定サイズのフレームキャッシュを追加済み。
- Asset Browser側にはsequenceの代表フレーム、開始フレーム、桁数、構成パスを保持する既存経路がある。
- Asset Browser上の明示的な展開、sequence単位の状態表示、preview導線は実装済み（下記の静的監査を参照）。

## Update 2026-08-15

- `ArtifactImageLayer::draw()` から `ImageSequenceSource::frameAt()` へ現在時刻を渡す経路、bounded frame cache、欠番を誤補間しない frame lookup、解像度不一致時の拒否を現行コードで再確認。
- Asset Browser の sequence 単位の展開・状態集計・relink/import 表示と、Composition 投入時の `sequencePaths`／`sequenceFrameRate` 保存経路も確認できる。
- 実素材での欠番・missing・relink・source 差し替え、保存／再読込、scrub 時の cache 挙動は未検証。実装完了・runtime verification pending の判定を維持する。

## Update 2026-10-02

- `ArtifactProjectHealthChecker` now walks every saved `FootageItem::sequencePaths` entry and reports missing sequence frame paths individually as `MissingAsset` health issues.
- Runtime verification of missing-frame health issues remains pending; do not mark the sequence milestone's runtime acceptance complete.

### 2026-07-27 Progress

> 注意: 本節の実装は Artifact / ArtifactCore の `codex/cpu-render-main-sync`（リモート `origin/codex/2026-07-27`）で行われ、**2026-07-28 に main へマージ済み**（コンフリクトなし、Artifact +82 / ArtifactCore +55 コミット）。

- Asset Browserのダブルクリック導線を実装。
- フォルダはブラウズ移動し、sequence／ファイルはメタデータ・プレビュー選択を更新する。
- importは明示操作に限定し、閲覧と適用の混同を避ける。
- 欠番、padding、フレーム範囲をsequence行と情報面へ表示する。
- sequence選択時は全フレームをimport対象へ展開する。
- context menuのimport操作名にフレーム数を表示する。
- frame cacheはbounded LRUで保持し、ファイル差し替えを更新時刻・サイズで検出する。
- cache hit / miss取得と明示クリアのAPIをArtifactCoreへ追加する。
- sequence行をコンテキストメニューから展開／折りたたみでき、個別フレーム行を確認できる。
- 展開したフレームの選択・ドラッグ・importは親sequence全体の関係を維持する。
- キャッシュ保持数・上限の診断 API と、seek時の次フレーム先読みを追加する。
- `ImageSequenceSource` でも代表フレームの padding を sequence 識別条件にする。
- `ImageSequenceSource::metadata()` から実フレーム範囲と欠番数を取得可能にする。
- source frame number と sequence index の相互参照、および欠番を誤補間しない seek API を追加する。

### 2026-07-27 Progress (main)

- Asset Browserの preview / import / relink の状態表示を共通化した。
  - `AssetStatusSummary`（favorite/imported/unused=全フレーム、missing=1フレームでも）を単一ヘルパーに集約。
  - sequence行・standalone行のマーカー生成と状態フィルタ判定を同一ヘルパー経由に統一。
  - 情報面（preview ペイン）を sequence 集計対応にし、フレーム数・開始フレーム・padding を表示。従来は先頭フレーム単体の状態のみで行マーカーと矛盾していた。
  - Source Uses の集計にも sequencePaths を渡すよう統一。
  - import（Add to Project）と relink の成功後に情報面を再同期するようにした。
  - 欠損ファイル選択時も同じ状態表示書式で Missing を提示する。
- context menu import の sequence 全フレーム展開を main にも実装（操作名にフレーム数表示、`findAssetItemByPath` でフレーム行→親 sequence を解決）。
- codex ブランチのマージ時に main の共通ヘルパーと branch のフレーム診断（Missing Frames / Unreadable / Size Mismatch マーカー、Relink/Import 失敗警告）を統合。

### 2026-07-28 Progress (main)

sequence を Composition へ投入した際にフレームパスごとに単体レイヤーへ分解され、シーケンス関係が失われるギャップを解消した（完了条件 4 項目の実装対応。ビルド・実機検証は未実施）。

- 非同期インポート（`importAssetsFromPathsAsync`）に連番検出・素材登録・代表パス集約を追加（`registerImportedAssets`）。従来はファイルコピーのみで footage 登録がなく、全ドロップ経路でシーケンスが N 枚の個別画像に展開されていた。
- `ArtifactImageInitParams` に `sequencePaths` / `sequenceFrameRate` を追加。
- `ArtifactImageLayer` に `setImageSequence` / `sequenceFramePaths` / `isImageSequence` / `sequenceFrameRate` を追加し、レイヤー JSON（`image.sequencePaths` / `image.sequenceFrameRate`）へ永続化。再読込時は sourcePath 復元より先にシーケンス情報を復元する。
- `ArtifactLayerFactory` は sequencePaths が 2 件以上のとき `setImageSequence`（代表フレーム読込）へルーティング。
- `addLayerToCurrentComposition` で登録済み sequence footage（sequencePaths 一致も探索）から InitParams へシーケンス情報を一元注入。ドロップ元 3 箇所（CompositionEditor / TimelineTrackPainterView / LayerPanel）の個別変更は不要。
- CompositionEditor の `enqueueDroppedAssets` を集約済み importedPaths 基準の列挙に変更し、シーケンスの再展開（代表パスへの N 重レイヤー生成）を防止。
- フレーム時刻に応じたシーケンス再生（`ImageSequenceSource` 連携の draw 経路）はフォローアップ（Insight.md 参照）。現状は代表フレーム（先頭）の静止表示＋シーケンス関係の保持・永続化まで。

### 2026-07-29 Progress (main)

- `ArtifactImageLayer::draw()` がシーケンスレイヤーの現在フレームを `ImageSequenceSource` へ渡し、時刻に応じたフレームを描画するようにした。
- `ImageSequenceSource` の bounded frame cache を再利用し、フレーム切替時は `QImage` と `ImageF32x4_RGBA` の現在フレームだけを更新する。
- シーケンス開始時の source open と frame rate 設定を lazy に行い、通常の単一画像レイヤー経路は変更していない。
- 保存／再読込、欠番、bounded cache の runtime 検証は未実施のため、完了マークではなく実装完了・検証 pending とする。

## Phase 1: Sequence Item Presentation

- sequenceを1行または1タイルの論理アセットとして表示する。
- 代表フレーム、フレーム範囲、欠番状態、桁数を表示する。
- 展開時に個別フレームを確認できる導線を追加する。
- standalone imageとsequenceの見た目・操作責務を混同しない。

## Phase 2: Sequence-Aware Workflow

- sequence単位でimport、relink、previewを実行する。
- 個別フレームを選択した場合も、sequence全体との関係を失わない。
- 欠番、読込失敗、サイズ不一致をsequence単位で診断する。
- 既存のAsset Browser / Project View責務を越えてComposition編集を持ち込まない。

## Phase 3: Preview and Cache Hardening

- frame cacheのhit/missと容量を診断可能にする。
- 同一パス差し替え時に古いフレームを再利用しない。
- scrub時の近傍フレーム先読みはbounded cacheの範囲で行う。
- 画像本体のQImage化は入出力・Qt境界に限定し、合成本流へ拡張しない。

## 完了条件

- Asset Browserでsequenceが単一素材として認識できる。
- 展開して個別フレームを確認できる。
- 欠番・読込失敗・relink状態をsequence単位で把握できる。
- sequenceをCompositionへ投入し、再読込後もフレーム範囲と素材関係が維持される。
- キャッシュが無制限に増えず、同一フレームの不要な再読込を抑制できる。

## 非対象

- 動画デコーダー、動画コンテナ、音声同期。
- 全フレームの無制限メモリ保持。
- Asset BrowserへのComposition編集責務の移植。

## 次の実装単位

1. 実素材でのキャッシュhit/miss/保持数確認を行う（キャッシュ実装はマージ済みのため main で検証可能。ビルド確認が前提）。
2. `detectSequences` の設計差分の確認: マージで `MissingFramePolicy` が廃止され常時ギャップ分割になったが、別セッションの WIP（`MissingFramePolicy` 温存案）が未統合のまま残っている。方針の一本化が必要。
3. 2026-07-28 実装分のビルド確認と実機検証（sequence ドロップ → 1 レイヤー生成 → 保存・再読込でシーケンス関係維持）。
4. ~~`ArtifactImageLayer` の draw 経路を `ImageSequenceSource` と接続し、フレーム時刻に応じたフレーム切替を実装する~~ **実装済み**（runtime 検証 pending）。

## 2026-07-29 静的完了マーク

- [x] Asset Browser で sequence を単一素材として表示
- [x] 展開して個別フレームを確認
- [x] 欠番・読込失敗・relink 状態を sequence 単位で表示
- [x] Composition 投入時の sequence 関係を保存・再読込
- [x] bounded cache と時刻依存の frame switching

判定: **実装完了 / runtime・実ファイル検証 pending**。ビルド・実機確認後に `docs/done/` へ移動する。

2026-07-29 audit: `ArtifactImageLayer::draw()` の `currentFrame()` → `ImageSequenceSource::frameAt()` 切替接続と、先頭フレームによる初期サイズ確定を再確認。コードコメントも実装状態に合わせて更新した。

追加監査: source version 更新時と sequence 外の単独画像へ切り替える時に、sequence reader と cached frame index をリセットする状態整合性処理を追加。
代表フレームの再読込でも cached frame index を無効化し、破棄済み cache を有効扱いしないようにした。
欠損／不正画像への切替時も prefetch generation を進め、旧画像の非同期結果が placeholder を上書きしないようにした。
sequence 内の不正パスでも sequence reader と cached frame index を破棄し、旧 reader の再利用を防止する。
frame index 範囲外／`frameAt()` 失敗時も直前フレームを残さず、missing-image fallback へ遷移するようにした。
フレーム解像度が sequence の代表フレームと異なる場合も cache へ取り込まず、UV／crop の不整合を防ぐ。
`setImageSequence()` の入力も空白 path を除外し、順序を維持した重複除去を行う。
frame rate も finite かつ正の値だけを採用し、無限値／非数値相当を 0 に正規化する。
JSON 復元経路でも path の trim／重複除去と frame rate の同一正規化を適用する。
`setFromQImage()` による編集結果への置換でも sequence reader／cached index を破棄する。
同時に prefetch generation を進め、編集中の QImage を旧ファイル decode が上書きしないようにした。
JSON 再読込時も prefetch generation を進め、sequence reader／cached frame／decoded buffer を破棄し、同一 source path で別 sequence を復元しても旧フレームを再利用しないようにした。
同一 source path の復元でも prefetch を再起動し、cache 破棄後に stale な `prefetchDone_` が placeholder を固定しないようにした。

## 2026-08-15 現行コード監査

- Asset Browser の sequence 検出・展開・状態集計・import/relink 導線、`ArtifactImageLayer` の sequencePaths／frame rate 永続化、`ImageSequenceSource::frameAt()` による時刻依存描画を確認した。
- bounded frame cache、seek 周辺の先読み、欠番・解像度不一致・不正パス時の cache／reader 無効化も実装されている。旧来の「代表フレームだけ表示」は現状には当たらない。
- 実素材を使った欠番・relink・保存／再読込・cache hit/miss と、Composition 投入後の実フレーム切替はコード上の経路までで、runtime parity は未検証。ビルド・テストは実施していない。

判定: **Image Sequence workflow の実装は完了。実素材を用いた runtime／保存復元／cache 検証のみ pending。**
