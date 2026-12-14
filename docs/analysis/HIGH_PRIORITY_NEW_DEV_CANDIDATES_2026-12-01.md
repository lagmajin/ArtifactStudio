# 高優先度 新開発候補 6 件（未提案・コード根拠付き）

**最終更新:** 2026-12-05
**ステータス:** Not Started（調査のみ・設計／ビルド／実装は未着手）
**対象:** `Artifact/` / `ArtifactCore/` / `ArtifactWidgets/`
**位置づけ:** 既存 3 提案系列（NFP 33 件・DAW 30 件・VPO 17 件、2026-11-29 生成）と `docs/planned`（約 700 件）の**重複を除外した**新規候補。ここに無いものは既存 mile／提案索引側を参照すること。

---

## 0. 優先度サマリ

| # | 候補 | 種別 | 価値 | スコープ | 信頼度 | 着手可否 |
|---|---|---|---|---|---|---|
| 1 | OFX プラグインの隔離実行（サブプロセス化） | 新規機能 | 高 | L | 高 | 設計レビュー要 |
| 2 | `$F<n>` トークンの時刻追従 | 未配線 | 中〜高 | S〜M | 高 | 即着手可 |
| 3 | 連番の Interpret Footage（fps 変換・time stretch・Once/Loop/Ping-pong） | 未完成 | 高 | M | 中 | 1 経路の事前確認要 |
| 4 | ASIO 実バックエンド | 未実装 | 中 | M | 高 | SDK ライセンス要 |
| 5 | Displacement Map の GPU パス | 未配線 | 中 | M | 中 | 描画契約の確認要 |
| 6 | 提案バックログの重複監査ツール（メタ） | 新規ツール | 中 | S | 高 | 即着手可 |

---

## 1. OFX プラグインの隔離実行（サブプロセス化）

- **種別:** 新規機能（クラッシュ耐性）
- **根拠:** `Artifact/src/Effects/Ofx/ArtifactOfxHost.cpp:290-293` に「Heap corruption は in-process では回復不能。Fen it を封じられるのは plugin isolation 経路のみだが、その経路は未実装」と明記されている。既存のプロセス分離 mile（`docs/planned/MILESTONE_OUT_OF_PROCESS_RENDER_CRASH_RECOVERY_2026-11-20.md:20`）は**守る対象を Render Queue のオフラインジョブに限定**しており、プラグインは対象外。`docs/` 全体検索で OFX 隔離／out-of-process の計画は 0 件。
- **価値:** プラグインのヒープ破壊で本体ごと落ちる状況を防ぐ。After Effects 運用では同種プラグインの隔離は最重要級の信頼性要件。NFP10「サブプロセスプラグインのレジストリ登録」は登録のみのため本件と重複しない。
- **スコープ:** L（プロセス間 IPC・パラメータ受け渡し契約・画像転送経路）
- **信頼度:** 高（コードコメントが直接根拠）
- **リスク／依存:** プロセス間画像転送コスト、OFX パラメータ／HOST 機能のマッピング、熱(rt)キャッシュの境界
- **次の確認:** 既存 OFX ホストの API 面（パラメータ列挙・-effect 適用・讀取戻し）を列挙し、隔離境界で分割できる最小単位を決める

## 2. `$F<n>` トークンの時刻追従

- **種別:** 未配線（API は完成・供給元が無い）
- **根拠:** `ArtifactCore/include/EnvironmentVariable/TokenExpansion.ixx:18-24` に `ExpansionContext{frame, fps}`、`:131-153` に `$F` / `$F<n>` の実装が存在する。**しかし frame を供給する呼び出し元が無い**。`Artifact/src/Layer/ArtifactImageLayer.cpp:1492-1497` はロード時 frame=0 固定（コメント「連番追従は将来課題」）、`Artifact/src/Layer/ArtifactAudioLayer.cpp:405`、`Artifact/src/Layer/Artifact3DModelLayer.cpp:186,2697` も同じ形。`ArtifactCore/src/Property/AbstractProperty.cpp:576,597` の式評価も既定 ctx（frame=0）。
- **既存認識:** `docs/planned/MILESTONE_VARIABLE_EXPANSION_2026-08-22.md:59` に「loadFromPath 経路は frame=0 固定のため連番追従は未達成（将来課題: シーケンス再生経路への frame 注入）」の 1 行注記のみ存在し、独立 mile 化されていない。
- **価値:** AE の `$F<n>` 相当（フレームごとに別ファイルを差し込む）と Houdini 風のシーケンスパス指定。Core のテスト（`tests/ArtifactCore/TokenExpansionTest.cpp`）と展開器が既にあるため差分は小さい。
- **スコープ:** S〜M
- **信頼度:** 高
- **リスク／依存:** ホットパスでの再展開（毎回ファイル解決が走らないこと。`docs/technical/HOT_PATH_RULES.md`）、讀み込み時固定値との後方互換、保存 JSON はテンプレート保持の原則
- **次の確認:** 評価時（描画・評価）経路でトークンを解決する地点を特定し、frame を 1 か所だけ注入する差し込み点を決める

## 3. 連番の Interpret Footage（fps 変換・time stretch・Once/Loop/Ping-pong）

- **種別:** 未完成（経路は一部あるが表現が足りない）
- **根拠:** 連番再生自体は存在。`Artifact/src/Layer/ArtifactImageLayer.cpp:1010-1011` の `sequencePaths_` / `sequenceFrameRate_`、`:1288-1310` の `ImageSequenceSource` 切替、`:1744-1748` の毎フレーム解決。ただし `Artifact/src/Layer/ArtifactAbstractLayer.cpp:2258-2266` の `hasSourceTimeMapping()` は `isTimeRemapEnabled()`（TimeRemap effect 有効時）か stop-motion サンプリング時のみ TRUE で、素材側の fps 変換やループモードの指定は見つからなかった。
- **価値:** 素材 fps とコンポ fps の不一致、末尾でのループ／往復（Ping-pong）、および time stretch が現状そのまま表現できない。
- **スコープ:** M
- **信頼度:** 中（ループ指定 UI の有無は本 walk で未確認。「見つからなかった」と「存在しない」は区別する）
- **リスク／依存:** ループ设定の保存・Undo 経路、sequence cache の世代無効化（`Media.ImageSequenceSource` の generation invalidation）との整合
- **次の確認:** 連番レイヤー／動画レイヤーの素材設定 UI に「 Interpret Footage 相当」の項目があるかを 1 経路だけ確認（未発見なら新規追加の可能性がある）

## 4. ASIO 実バックエンド

- **種別:** 未実装（スタブのみ）
- **根拠:** `ArtifactCore/include/Audio/ASIOBackendStub.ixx`（ASIO SDK を使わないスタブ実装）、`ArtifactCore/include/Audio/AudioRenderer.ixx:21` の `ASIO, //（スタブ）`。`docs/planned/MILESTONE_APP_LAYER_IMPROVEMENTS_2026-03-28.md:44-48` はスタブを「✅ 段階 1 完了」として計上。DAW 30 件の索引（`docs/planned/MILESTONE_DAW_AUDIO_INDEX_2026-11-29.md`）に ASIO の記載なし。
- **価値:** 低レイテンシ入出力。DAW 用途の制作者には実害がある。
- **スコープ:** M（バックエンド実装＋デバイス列挙＋バッファリング）
- **信頼度:** 高
- **リスク／依存:** **Steinberg ASIO SDK のライセンス取得が前提。** SDK 非同梱では配布・ライセンス制約が未解決。既存 `AudioRenderer` のバッファ・クロック契約を壊さないこと
- **次の確認:** ASIO SDK を同梱せず代替可能か（OS ネイティブ低レイテンシ経路）／ライセンス条項の可否を確認

## 5. Displacement Map の GPU パス

- **種別:** 未配線（CPU 実装のみ）
- **根拠:** `Artifact/src/Effects/DisplacementMap/DisplacementMapEffect.cpp:145` に「// GPU 実装は将来フェーズ」と明記。`setPipelineStage(EffectPipelineStage::Rasterizer)` と `setCPUImpl(cpu)` のみで GPU 実装が無く、`Artifact/src/Effects/Rasterizer/` 側の GPU 計画と接続されていない。
- **価値:** CPU フォールバック運用により、プレビュー品質と最終描画の不一致、CPU 負荷、GPU/Software parity 検証の空白が生じる。
- **スコープ:** M
- **信頼度:** 中（GPU 計画表・既存 parity テストの想定を未確認）
- **リスク／依存:** GPU 描画契約（AGENTS.md の Diligent 方針）、HOT_PATH_RULES、既存 CPU reference との parity テスト
- **次の確認:** `Artifact/src/Effects/Rasterizer/` 内の既存 GPU effect 実装パターンと parity テスト（CPU 対比）を 1 件だけ確認し、接続方式の見本を作る

## 6. 提案バックログの重複監査ツール（メタ）

- **種別:** 新規ツール（開発効率）
- **根拠:** 2026-11-29 付で NFP 33 件・DAW 30 件・VPO 17 件（計 80 件）が一括追加され、`docs/planned/MILESTONES_BACKLOG.md` は 325 KB、`docs/INDEX_GENERATED.md` は 1541 件。系列間で主題が重なる例: テレメトリ系 3 件（NFP23 / NFP26 / NFP27）、書き出し忠実度系 4 件（NFP06 / VPO10 / VPO12 / VPO13）。既存 `tools/generate_doc_inventory.py`（doc インベントリ生成）の写法を利用できる。
- **価値:** 提案の重複・散発を抑え、着手順の判断コストと AI の再提案を削減する。
- **スコープ:** S
- **信頼度:** 高
- **リスク／依存:** 見出しの表現ゆれで誤検知が出るため、検出は「候補列挙」までとし合否判定にはしない（既存 `tools/audit_alignment_references.py` と同じ運用方針）
- **次の確認:** 80 件の見出しと「効果／コスト」列の実データ形式を確認し、正規化ルールを決める

---

## 附録: 2.5D モーショングラフィックス向け候補 5 件（2026-12-05 追加）

既存基盤 4 件（Collapse Transformations / Camera Focus Rig / 2.5D Scene Builder / Depth-Linked Effects、`docs/planned/MILESTONES_BACKLOG.md:28-33`）とは重複しない隣接候補。カメラシェイク（3D 側実装済み、`docs/planned/MILESTONE_CAMERA_SHAKE_2026-07-09.md:5-10`）、文字の 3D 厚み（`docs/planned/MILESTONE_ADVANCED_TYPOGRAPHY_ENGINE_2026-03-29.md:34-39` の Phase 2）、Shadow Catcher（`docs/archived/MILESTONE_MOTION_EXTENDED_2026-06-02.md:166-169` の F-3）は既存計画があるため本附録から除外した。

### A. Overscan Guard（カメラ移動時の端補償）

- **種別:** 新規機能（品質）
- **根拠:** Scene Builder はカメラドリーを主用途とし（`docs/planned/MILESTONE_2_5D_SCENE_BUILDER_2026-11-28.md:9-10`）、カメラ移動時の「穴・伸び」を評価課題とする（`:127`）。既存の Edge overlap は帯境界の継ぎ目対策のみ（`:47`, `:63`）で、カードの端を補償する項目は計画文書検索では見つからなかった（コード側の端サンプリング仕様は未確認）。
- **価値:** 背景カードの端切れ・不足を防ぎ、パララックス演出の破綻を減らす。
- **スコープ:** M
- **信頼度:** 中
- **リスク／次の確認:** 3D カードの UV・境界サンプリング仕様（clamp / mirror / 拡張）を確認し、文字カードでのミラー補償の見えを 1 シーンで検証する。Framing Guard（E）と組み合わせると「検出＋補償」になる。

### B. Depth Prepare（深度の境界クリーンアップ）

- **種別:** 品質（前段処理）
- **根拠:** 深度推定は rd0–rd2 完了・製品統合未承認（`docs/planned/MILESTONE_2_5D_SCENE_BUILDER_2026-11-28.md:22`）。平滑化オプションはあるが（`:76`）、深度境界のにじみが「そのままカードの穴・伸びになる」と明記されている（`:187`）。
- **価値:** Scene Builder Phase B の前段品質が上がり、輪郭の穴・背景漏れを減らせる。
- **スコープ:** M
- **信頼度:** 高
- **リスク／次の確認:** 画像評価計画の事前固定が必須（`docs/planned/MILESTONE_2_5D_SCENE_BUILDER_2026-11-28.md:123`）。`hard_occlusion` / `text_card` fixture（`:139-140`）で境界保持平滑＋前景膨張のゲート案を先に固める。

### C. Cinematic Move Presets（カメラ＋ピント＋深度演出の複合プリセット）

- **種別:** 新規機能（UX）
- **根拠:** Scene Builder Phase 3 のプリセットはドリー／トラック／オービットの最小 2 キーまで（`docs/planned/MILESTONE_2_5D_SCENE_BUILDER_2026-11-28.md:117-119`）。Focus Rig にレンズプリセットとラックフォーカス（`docs/planned/MILESTONE_CAMERA_FOCUS_RIG_2026-11-28.md:55-66`, `:116`）、Depth-Linked に Fog / Matte / Tint（`docs/planned/MILESTONE_DEPTH_LINKED_EFFECTS_2026-11-28.md:53-68`）がある。
- **価値:** Product Reveal / Parallax Title / Map Zoom のような定番動きを、編集可能なキー列として一括適用できる。
- **スコープ:** M
- **信頼度:** 中
- **リスク／次の確認:** Focus Rig / Depth-Linked の着順依存。生成キーは編集可能なキーとして残し、プリセットは事後編集を前提にする。3 プリセット分のキー表（カメラ／POI／フォーカス／深度値）を仕様に落とす。

### D. Screen-Locked Overlay（画面固定レイヤー）

- **種別:** 新規機能
- **根拠:** Scene Builder のカードモードは Locked / Billboard のみ（`docs/planned/MILESTONE_2_5D_SCENE_BUILDER_2026-11-28.md:46`）。Collapse 時は親カメラを共有する（`docs/planned/MILESTONE_COLLAPSE_TRANSFORMATIONS_2026-11-28.md:26-30`）。画面固定カードの計画は文書検索では見つからなかった（未確認）。
- **価値:** 2.5D 背景が動いてもロゴ・スーパー・HUD がブレない。部分視差（0–1）を付けると演出の自由度も上がる。
- **スコープ:** S〜M
- **信頼度:** 低〜中
- **リスク／次の確認:** カードのワールド変換が確定する箇所への post-view 変換の可否、DOF / Fog との順序。変換確定位置とフックの有無を確認する。

### E. Framing Guard（時間方向の見切れ事前チェック）

- **種別:** UX（編集支援・品質）
- **根拠:** Scene Builder のプレビューは生成時・カメラ移動の簡易確認まで（`docs/planned/MILESTONE_2_5D_SCENE_BUILDER_2026-11-28.md:49`, `:119`）。カメラフラスタムのオーバーレイ自体は既存基盤として記録されている（`docs/planned/MILESTONES_BACKLOG.md:1154`）。
- **価値:** カメラアニメーション全体で「被写体がセーフ域を出る」「背景の端が露出する」フレーム範囲を一覧できる。
- **スコープ:** M
- **信頼度:** 中
- **リスク／次の確認:** エディタ専用描画に留め、ホットパス（フレーム毎の文字列生成・大容量確保）を避ける。既存オーバーレイ経路で時間掃引表示が低コストか確認する。A（Overscan Guard）と対になる。

---

## 着手順の推奨

1. **#2（`$F<n>` 追従）** — 差分が小さく Core の土台とテストが既にある。着手の即効性がある。
2. **#6（重複監査ツール）** — 着手後の提案追加 Ahead をaitaす。既存ツールの流儀に乗るだけ。
3. **#3（Interpret Footage）** — 先に UI 側の有無確認（数行の grep）があり、確認後の設計が確定する。
4. **#1（OFX 隔離）／#4（ASIO）／#5（DisplacementMap GPU）** — いずれも前提条件（ライセンス／描画契約／プロセス境界）があるため設計レビューを挟んでから。

## 共通の注意

- 本ファイルは**調査メモ**でありマイルストーンではない。着手時に `docs/planned/` へ 1 機能 1 ファイルへ移し、`docs/INDEX_GENERATED.md` は再生成で反映すること。
- ビルド・テスト・CMake・GUI 操作は AGENTS.md により未実施（実機の受入れ確認は別途許可が必要）。
- 新規シグナル／スロット、`QImage` / `QPainter` の本流採用、QtCSS、`QColorDialog`、ホットパスの大容量確保は禁止（AGENTS.md）。
- 画像／R&D 由来の項目を追加する場合は `docs/technical/IMAGE_EFFECT_RND_EVALUATION_RULES.md` の評価計画が先。
