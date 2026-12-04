# Depth Displacement — 画像評価計画

**最終更新:** 2026-12-04
**ステータス:** In Progress（静的監査・fixture生成済み。ビルド・実行・画像評価は未実施）

本計画は [`docs/technical/IMAGE_EFFECT_RND_EVALUATION_RULES.md`](../../docs/technical/IMAGE_EFFECT_RND_EVALUATION_RULES.md) に従う。画像入力から深度メッシュを作り、カメラで見たときに平面画像が安定した立体地形として描画されるかを評価する。静止画向けの機能として開始し、画像シーケンスの輝度追従は対象外とする。

## 1. 目的と経路

- 画像レイヤーの画素輝度、または別のグレースケール深度画像から、UV 付き格子メッシュを生成する。
- 白黒・深度反転・変位量・格子解像度が、見た目と幾何に期待どおり反映されるかを確認する。
- 既存の平面画像レイヤーを baseline とし、同じカメラ、テクスチャ、出力条件で比較する。
- 合成 fixture の解析値だけを幾何の正解とする。単眼推定マップや実写画像を物理的な深度の正解とは扱わない。

対象経路は Image レイヤーのプロパティ編集、メッシュ生成、既存 3D 描画経路、プロジェクト保存・再読込、D3D12 / Vulkan である。深度推定モデル、インペイント、動画シーケンスのフレームごとの地形再生成は対象外。

`ArtifactSoftwareImageCompositor::CompositeRequest` は背景／前景／overlay の 2D 画像合成用で、メッシュや texture view を受け取らない。Render Queue からの同 compositor 呼び出しも composition がない場合の dummy frame 用で、通常の composition 出力ではない。よってこの R&D の地形描画対象は既存 GPU 3D renderer とし、software 画像合成の 3D parity は対象外とする。`FlatMeshRasterRequest` は別の未使用 API で flat color のみを描画し、画像 texture を貼れないため代替経路として扱わない。

初期実装の入力契約は、入力解釈後の RGB を alpha unassociate し、既知の transfer function を linear に decode、既知の primaries を Rec.709 に変換してから Rec.709 係数で輝度を計算し 0〜1 に clamp する。primaries が unknown の場合は Rec.709 と仮定する。premultiplied alpha がほぼ 0 の画素は RGB を 0 とする。外部深度画像は `QImageReader` で読める 8-bit / 16-bit 画像を同じ精度のグレースケールへ変換し、0〜1 の `DepthMap` に格納する。外部深度画像とともにメッシュ頂点 UV 上で bilinear sampling した値 × Depth Amount を Z とする。Invert Depth は Z の符号を反転する。Source Reframe / Crop はメッシュ UV・出力範囲・回転へ接続済みだが、描画結果は未評価。

## 2. 比較対象

| 対象 | 役割 | 正解として扱う範囲 |
|---|---|---|
| 変位なしの同一画像レイヤー | 見た目・色・alpha の baseline | 入力画素と投影条件 |
| 既知深度を持つ合成グリッド／段差 | メッシュ形状・変位方向の参照 | 生成した解析深度と投影行列 |
| 輝度を深度へ使った結果 | 便利な入力経路 | 輝度応答のみ。元画像の意味的深度は正解としない |
| 外部深度画像を使った結果 | 指定マップ経路 | マップの値・向き・寸法との対応 |

## 3. Fixture と固定条件

再生成は `python generate_fixtures.py` で行う。入力はすべてこの Lab 用に作る合成素材で、seed は 0、出所・条件・形式・SHA-256 は `fixture_manifest.json` に記録する。素材の再生成は deterministic で、外部素材や追加 Python package に依存しない。capture 内の画像・配列は既定の ignore を維持し、選定した最終証跡のみ結果 manifest に別途記録する。

| Fixture | 入力 | 主な確認点 |
|---|---|---|
| `ramp_grid` | `color/ramp_grid.ppm` + `depth/ramp_grid.pgm`。色 XY グリッドと水平深度ランプ | 連続変位、UV の向き、テクスチャ伸び |
| `hard_steps` | `color/hard_steps.ppm` + `depth/hard_steps.pgm`。3 段階深度と境界線 | 白黒極性、段差、法線、三角形／面の裂け |
| `luminance_trap` | `color/luminance_trap.ppm`。明るい空と暗い前景リッジ | 輝度は意味的な深度ではないこと、応答の再現性 |
| `transparent_edge` | `color/transparent_edge.png`。半透明の斜線と透過部の異色 RGB | alpha、背景漏れ、端の地形とハロー |
| `hdr_highlight` | `color/hdr_highlight.pfm`。linear RGB、最大値 8.0 | 高輝度値の clamp と変位応答、色への影響 |
| `external_depth` | `color/ramp_grid.ppm` + `depth/external_depth.pgm`。独立した放射状深度マップ | 別画像選択、保存／再読込、解像度差 |
| `external_depth_16` | `color/ramp_grid.ppm` + `depth/external_depth_16.pgm`。16-bit PGM 深度ランプ | 8-bit 化による段差と 16-bit 値の保持 |

基準出力は 1920×1080、プレビューは 1280×720。リニア float の測定画像を保存し、表示変換を固定する。alpha は黒・白・チェッカー背景へ合成する。格子は 32² / 64² / 128² / 256²、変位量は負・0・正、反転は on / off を記録する。カメラは正面、30°、60°の斜視に加え、静止画と横トラックを使う。preview と最終出力を分け、D3D12 と Vulkan を記録する。

2026-12-04 の作業環境情報は Windows 11 build 26200、Intel Core i7-13700KF（16 cores / 24 threads）、NVIDIA GeForce RTX 4070 Ti、driver `32.0.16.1088`。この機器を計測対象候補とする。D3D12 / Vulkan の実対応、対象アプリの build 構成、測定ツールの版、処理時間・GPU メモリの製品予算は未確定。最初の計測では選択された backend と build 情報を記録し、baseline の cold / warm 時間と CPU / GPU メモリを格子サイズ別に測る。予算と合否ゲートは候補比較を始める前に、baseline と対象環境を根拠に確定する。それまでは性能評価を未実施とする。

Source Reframe は無効の baseline、中央 50% crop、off-center crop と pan / zoom、preserve aspect の on / off、30° rotation を比較する。crop のキーフレームは開始・中間・終了フレームを取得し、UV、地形境界、法線、フレーム間の更新時間を確認する。

## 4. 評価項目と合否設定

数値ゲートは baseline と対象 GPU の計測後、候補比較より前に確定する。現時点で実測に基づかない閾値は置かない。確定日・根拠・判定者をこの計画へ追記する。

| 項目 | 手順・測定 | 現状 |
|---|---|---|
| 変位の正しさ | 既知頂点の Z 値と投影後位置を解析値と比較。Depth Amount = 0 は平面 baseline と比較 | 未検証 |
| マップ応答 | 黒／白、反転、負／正変位、異なるアスペクト比の外部マップを確認 | 未検証 |
| 画質・細部 | 全体、段差境界、細線、格子テクスチャを等倍と拡大で確認 | 未検証 |
| 色・alpha | linear / sRGB、HDR、straight / premultiplied、3 背景で境界 crop を比較 | 未検証 |
| 時間安定性 | 静止カメラの連続フレーム差、および横トラック時の shimmer を測る | 未検証 |
| 解像度・経路 | preview / 最終出力、D3D12 / Vulkan の同一条件差を測る | 未検証 |
| 性能 | メッシュ再生成時間、ピーク CPU メモリ、GPU 時間・メモリを格子別に測る | 未検証 |
| 保存／再読込 | 入力パス、輝度／外部マップ選択、Asset ID と相対 path、project relocation、missing map 保持、変位量、反転、格子寸法を往復比較 | 未検証 |

効果固有の統計は、深度値と Z の相関・最大誤差、既知段差境界帯の誤差、UV 格子の局所スケール、RGB / alpha の分布、非有限値、同条件画像との差分を含める。最大値・高分位点・欠陥領域別を全体平均と併記する。指標だけで視覚品質を合格にしない。

## 5. 実装確認と現在の証拠

- `generate_fixtures.py`、7 種の入力 fixture、ハッシュ付き `fixture_manifest.json` を追加した。2026-12-04 に 9 個の unique asset と generator の SHA-256／byte size を manifest と照合し、すべて一致した。これは評価入力の再現性を示し、画質合格の証拠ではない。
- 実装コードには輝度／外部マップからのメッシュ生成と既存 3D 描画経路への接続を追加した。ランタイム評価は未実施。
- Image Layer 側の変位メッシュは Core 生成器の topology を使い、Z を mesh UV 上の bilinear sample で上書きする。これにより低解像度 map の階段状 nearest sample と、画像端の未サンプルを避ける。静的コード確認のみで、投影画像の品質は未検証。
- Image Inspector の presentation allowlist に `Depth Displacement` を加え、静止画像の通常プロパティ面から操作できるようにした。画像シーケンスは現在の非対応契約に合わせてこのグループを許可しない。見出し・項目名・主要 tooltip は全 11 locale に追加した。画面表示、折返し、特に Arabic RTL は未確認。
- Composition View の 3D textured-card 最適化が Depth Displacement 有効画像を平面カードへ早期描画していたため、その経路から除外した。重複していた直接メッシュ描画も取り除き、通常の 3D カメラ経路から Image Layer の mesh material と effects を使って描画する。コード経路の静的確認のみで、実際の Composition View 表示は未確認。
- Render Queue の `Artifact.Render.CompositionViewDrawing` は通常画像を先に 2D surface として描くため、Depth Displacement の最終 GPU 出力が平面へ戻る経路を確認した。Depth Displacement が有効な画像は、ラスター効果・mask・外部 matte がある場合も含め、処理済み surface の texture view を mesh 描画へ渡すよう変更した。通常の layer opacity と transition fade を適用する。静的コード確認のみで、surface 処理後の実画像・Render Queue 出力は未評価。
- 変位メッシュの描画も既存の 2.5D render pass と Cloner 効果を経由し、通常画像と同様に fracture overlay を呼ぶよう統合した。ソース画像の GPU texture が既に得られる経路では fracture に渡す。MeshRenderer に runtime base-color view API を追加し、通常画像・temporary source override・処理済み surface の view はメッシュ描画へ渡せるようにしたが、upload fallback の file-path 材質経路は fracture overlay に内部 view を渡さず、shard の色・テクスチャ再現は未検証。
- source image luminance は decoded float buffer からのみ生成する。同一画像パスを Depth Map に指定した場合も source luminance 経路へ送るため、8-bit grayscale 読込への意図しない切替えを避ける。float buffer が未到着なら旧マップ／mesh を破棄して生成を待つ。読み込み失敗時はエラー用 placeholder buffer に合わせて高さと頂点色を作り直す。ファイルパスのない画像の頂点色は、既知 primaries を Rec.709 に変換し、既知 transfer function を decode してから sRGB へ encode する。どちらも静的コード確認で、色差と非同期ロードは未実行。
- source luminance 方式で source buffer が空になった場合は古い深度マップ／mesh を消去し、segmentation mask 適用後は新しい buffer から高さを再生成するよう更新した。外部 Depth Map は source image の変更に追従せず維持する。これらは静的コード確認のみで、差し替え・mask 後の実画像と再生成時間は未検証。
- Source Reframe / Crop はメッシュの出力矩形、入力深度の UV 範囲、画像 texture UV、回転 transform へ反映する。アニメーションで crop revision が変化した場合はメッシュ配列と再利用 scratch を更新するコード経路を追加した。ArtifactCore の `Mesh::vertexAttributes()` 非 const access が mesh revision を進めるため、この更新は renderer の geometry cache invalidation に届く設計である。視覚一致と連続フレーム性能は未検証。
- Depth Map と Terrain の height / color image path は既存 Property Editor のファイル選択導線を使い、PGM / PPM / PNM も候補に表示する。外部マップ読込は 8-bit / 16-bit グレースケールへ変換するコード経路を追加したが、Qt image plugin の 16-bit PGM 復号、値保持、ファイル選択を含む実動作は未検証。float depth map は plugin が 32-bit 画像として返せば現在 8-bit グレースケールへ量子化され、未対応 plugin では読込に失敗する可能性がある。float 精度を保つ契約ではない。
- 外部 Depth Map は AssetManager の Asset ID、project-relative 候補、absolute fallback とともに保存する。保存再読込、project relocation、missing map の参照保持と relink はまだ未検証。パスを持たないプログラム内 DepthMap はプロジェクトで復元できないため、再読込時に高さ入力を黙って source luminance へ変更せず displacement を無効にする。
- ビルド、アプリ実行、UI 操作、画像 capture、D3D12 / Vulkan parity、性能測定はまだ実施していない。
- `ArtifactIRenderer::drawMesh` が受け取る runtime base-color texture view を `MeshRenderer` へ渡す経路を追加し、ファイルパスのない静止画像と Parametric Composition の temporary source override が格子頂点カラーへ縮退せず、元解像度の texture を使うようにした。Render Queue の処理済み image surface も同じ view 入力で mesh に渡す。Texture view の lifetime、色／alpha、effect cache の再利用は静的コード確認のみで未検証。Upload に失敗した pathless image は平面表示へ fallback する可能性がある。画像シーケンスは実装上無効化。
- alpha は RGB の unassociate にだけ使い、高さ自体には使わない。transfer function / primaries はバッファ記述子が既知の場合に解釈し、輝度は 0〜1 に clamp する。完全透明の premultiplied pixel は元 RGB を復元できないため高さ 0 とする。Source Reframe / Crop の描画反映はコード接続済みだが画像評価は未実施。外部深度画像の 16-bit 値保持と float 深度入力の精度保持は未検証／未対応。
- 欠落した外部 map は参照を保持して displacement を停止し、source luminance へ黙ってフォールバックしない。挙動は静的コード確認のみで、実動作は未検証。
- したがって現時点で画質、経路接続、保存復元、性能を達成済みとは判定しない。
- 初回 capture 後に入力 hash、出力 hash、設定、GPU/backend、取得日、全体画像と crop、数値結果を追記する。

## 6. 完了条件

- [x] 合成 fixture と generator / manifest が追加され、hash で再現できる
- [ ] 各必須項目の結果、画像証跡、判定者、確定済みゲートが記録される
- [ ] 重大な境界・alpha・UV・ちらつき欠陥がないか、未解決事項を明示する
- [ ] D3D12 / Vulkan、preview / 最終出力の許容差が根拠付きで記録される
- [ ] 性能・メモリ影響と静止画／シーケンス等の対応範囲が報告される
- [ ] 未検証項目を残す場合は、その項目を未検証と明記し、R&D 完了や画質合格としない
