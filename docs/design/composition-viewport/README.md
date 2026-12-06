# Composition Viewport concept

**最終更新:** 2026-12-07

**採用状況:** 2026-09-08 ユーザー採用済み。2026-09-09 に VP 周辺 UI の初回実装を反映。描画領域外のタブ状ヘッダー、上部ツールバー、下部の表示／再生コントロール、解像度・fps ステータスを対象とし、キャンバス内は変更していない。内蔵 imagegen を使用。

[モック画像](composition-viewport-dcc-concept-2026-09-08.png)

[上部クローム状態モック](composition-viewport-top-chrome-states-2026-09-12.png)

## パイメニュー／右クリックメニュー（2026-09-22）

- [8方向ラジアル案](composition-viewport-pie-context-radial-2026-09-22.png)
- [4象限＋コンパクトメニュー案](composition-viewport-pie-context-quadrant-2026-09-22.png)

パイメニューは8方向ラジアル案を実装基準とし、Select / Hand / Pen / Fit /
100% / Reset / Grid / Safe Area の8項目に固定する。右クリックメニューは
4象限案の密度と階層を採用し、選択、表示調整、表示トグル、Snapshot を初段へ
まとめる。既存の専門的なコンテキスト操作は削除せず、`More Viewport Actions…`
から従来の詳細メニューへ進む。パイメニュー起動は
`CompositionViewportPieMenu` のローカルバインドで解決し、既定値は Tab とする。

### Neutral Amber のリデザイン案（2026-11-20）

- [右クリックメニュー](viewport-context-menu-neutral-amber-2026-11-20.png)は、選択、表示倍率、表示トグル、スナップショットと詳細操作を区切り線で整理した。アンバーの面はホバー中の行、チェックは表示トグルの有効状態を示す。図は通常時の基本項目を示し、条件付きの操作は既存仕様に従う。
- [8方向パイメニュー](viewport-pie-menu-neutral-amber-2026-11-20.png)は、既存の8項目と方向を保ち、アンバーの面と細枠で指している項目を示す。Grid などの有効状態は独立したチェックで表す。

同じ配色の [カラーアイコン付きドックタブ案](../dock-tabs/dock-tabs-color-icons-2026-11-20.png)を参照して ImageGen で作成した検討用モック。対象はメニューの見た目で、画像の寸法・文字サイズは実装値を示さない。

**初回反映:** 既存の Viewport オーバーレイにチャコールの面とアンバーの指示色を適用した。右クリックメニューの無効行には指示色を出さない。パイメニューは指している扇形の外周をアンバーで縁取り、オン状態を淡いブルーのチェックで示す。タイトルが空の場合は中央を空ける。

**次の差分:** 右クリックメニューのアイコンと右端のチェックは、既存の項目ラベルから独立した表示データとして、メニューを開く時点で渡す。描画中のラベル解析や画像変換を避ける。パイのアイコンも既存の項目データを参照し、描画時に使える画像は表示前に準備する。各方向と当たり判定は既存実装に合わせ、条件付きメニュー項目とアクションの対応を保つ。

**実機確認項目:** 右クリックで通常・無効・オンの状態を見分けられること、詳細操作へ進めること、Tab で開いたパイで8方向が対応する操作を指すこと、Grid と Safe Area のチェックが実際の表示状態に一致すること。小さい Viewport と高 DPI では分割線、ラベル、チェックの重なりを確認する。言語確認は ja / en / zh / zh-TW。ビルドと実機確認は未実施。

## 表示パス／比較ビュー検討モック（2026-09-19）

以下は Composition Viewport の表示確認ワークフローを比較検討するための
コンセプト画像であり、実装仕様の確定や既存ショートカットの変更を意味しない。

- [RGB／R／G／B／A チャンネル分離](composition-viewport-channel-isolation-mock-2026-09-19.png)
- [A/B 縦ワイプ比較](composition-viewport-ab-wipe-mock-2026-09-19.png)
- [A/B フレーム範囲スプリット比較](composition-viewport-ab-range-split-mock-2026-09-19.png)

共通して、下部 Viewer コントロールへ表示パス／チャンネル／比較モードを集約する案。
チャンネル案は `Beauty` と `RGB / R / G / B / A`、縦ワイプ案は
`A: Beauty` と `B: Color Grade`、範囲スプリット案は
`A: Frame 120` と `B: Frame 168` および `Range 120–168` を例示する。
キャンバス内の題材は比較状態を伝えるためのダミーであり、既存の描画内容、
ギズモ、選択表示、HUD、レンダリング経路を変更する根拠にはしない。

## レビューピン検討モック（2026-11-27）

[レビューピンのモック](viewport-review-pin-concept-2026-11-27.png)

Composition Viewport のフレームと位置にレビュー指摘を紐づける案。図では
84 フレーム目の見出し脇にピンを置き、Review 面に「見出しの余白を広げる」
と表示する。コメントから該当フレームと位置へ移動し、修正後に解決済みへ
切り替える。ピンと指摘範囲はレビュー表示として扱い、書き出し画像からは除外する。

画像は内蔵 ImageGen で作った検討用モック。ランプの広告を題材に、キャンバス上の
番号ピン、右側のコメント、下部のフレームマーカーの対応を描いた。
実装仕様の確定は設計レビューで行う。

## フレームギズモ拡縮フィードバック検討モック（2026-09-19）

平面レイヤーをフレームギズモで拡縮している間だけ表示する、元サイズの
ゴーストと数値フィードバックの比較案。これはユーザーから明示された
キャンバス内オーバーレイの検討であり、既存ギズモの入力仕様変更は含まない。

- [コンパクト案：元枠ゴースト＋サイズ／倍率HUD](composition-viewport-scale-ghost-compact-2026-09-19.png)
- [寸法案：幅・高さ寸法線＋変化量HUD](composition-viewport-scale-dimensions-2026-09-19.png)
- [詳細案：変化領域＋XY倍率／アンカーHUD](composition-viewport-scale-hud-anchor-2026-09-19.png)

通常操作の第一候補はコンパクト案。元枠は低コントラストの破線、現在枠と
アクティブハンドルは既存の選択アクセント色、HUDはドラッグ点の外側へ置く。
寸法線は精密表示モードまたは修飾操作時だけ追加する案とし、常時表示による
キャンバス遮蔽を避ける。表示値は画面上の見かけ寸法ではなく、レイヤーの
評価後ピクセル寸法とX/Yスケールを区別して扱う必要がある。

**実装状況（2026-09-19）:** コンパクト案を基準に、既存の拡縮ドラッグ表示を
更新した。元枠は点滅しない低透明度の破線、HUDはアクティブハンドル外側へ配置し、
現在サイズ、X/Y倍率、幅・高さの差分を表示する。中央スケールハンドルおよび
複数選択の中央基準拡縮では `Anchor Center` を追加表示する。長い寸法線と
変化領域の塗りは常設せず、今回の実装対象外とした。

## ルーラー／永続ガイド／Smart Guide検討モック（2026-09-19）

自由配置ガイドの作成、Smart Guideとの同時表示、配置済みガイドの管理状態を
分けて検討するための3状態。ルーラーと永続ガイドは未実装部分を含み、現時点では
実装仕様の確定を意味しない。

- [ルーラーから水平ガイドをドラッグ](composition-viewport-guide-drag-from-ruler-2026-09-19.png)
- [永続ガイドとSmart Guideへのスナップ](composition-viewport-guide-smart-snap-2026-09-19.png)
- [配置済みガイドの選択／ロック／削除](composition-viewport-guide-manage-lock-2026-09-19.png)

ルーラーはキャンバス上端／左端に限定し、通常状態では低コントラストに抑える。
永続ガイドはシアン、操作中の選択ガイドは明るいシアン、一時的なSmart Guideは
マゼンタ系として責務を区別する。座標HUDはカーソル近傍へ小さく表示し、スナップ
距離は必要な区間だけブラケット表示する。ロック済みガイドはルーラー上の小さな
ロック記号と破線で示し、ガイド管理操作はコンテキストメニューへ置く案とする。

## Full品質復帰中ステータス検討モック（2026-09-19）

- [操作終了後のFull品質Refining表示](composition-viewport-full-quality-refining-2026-09-19.png)

インタラクション中のDraft表示からFull品質へ戻る短時間だけ、下部Viewer
コントロールの `Full` の隣に `Refining… 72%` と細い進捗線を表示する案。
ステータス行には補助情報として `Full quality · 0.4 s` を置き、完了後は両方を
自動的に消す。キャンバス中央のモーダル、スピナー、トーストは使用せず、未精細な
領域が残る場合も処理状態が視線移動の少ない位置で分かることを目的とする。

**実装状況（2026-12-06）:** 下部バーの品質コンボ（Full/Half/Quarter）隣に
ステータスラベルを実装した。操作終了時に damage が残っていれば
`Refining… N%`（消費タイル数からの推定。合計不明時は % なし）を表示し、
完了後に `Full quality · X.X s` を2秒間点滅表示して自動で消える。
進捗線は未実装（テキスト表示のみ）。ビルド・実機未確認。

## 2D Collider Viewport編集検討モック（2026-09-19）

Collision componentを選択した状態で、レイヤー本体のTransformとは分離して
2D colliderをViewportから直接確認・編集する案。ユーザーから明示された
キャンバス内オーバーレイの検討であり、通常のTransformギズモ変更は含まない。

- [Box：サイズ変更、元形状ゴースト、寸法HUD](composition-viewport-collider-box-edit-2026-09-19.png)
- [Circle：中心オフセットと半径変更](composition-viewport-collider-circle-edit-2026-09-19.png)
- [Polygon：ソース輪郭と物理用簡略輪郭の比較](composition-viewport-collider-polygon-preview-2026-09-19.png)

Colliderはシアン、レイヤーの表示境界は低彩度のグレーとして責務を分ける。
Boxは辺／角ハンドルと中心オフセット、Circleは中心オフセットと単一の半径ハンドルを
使用し、ドラッグ中だけ元形状の破線ゴーストと数値HUDを表示する案とする。

Polygonは現状のシェイプレイヤー輪郭から導出され、RigidBody経路では最大8頂点へ
簡略化されるため、このモックではソース輪郭と実効コライダーを比較する読み取り中心の
Previewとしている。画像中の頂点表示は独立Collider Pathの編集機能を確定するものではない。
独立した頂点編集には保存データ、Undo、フォールバック、物理ボディ再構築境界の別設計が必要。

2026-09-12 の上部クローム状態モックは、Composition タブ、Viewport
ツールバーの ON/OFF 表現、Dock タブの閉じるボタンだけを対象とする。
選択状態はテーマのアクセント色による薄い面と下線で示し、閉じるボタンは
小サイズでも読める太さの X と明確なホバー領域を持つ。キャンバス内の表示や
操作仕様を変更する根拠にはしない。

2026-09-12 にユーザーが明示した View Navigator の選択肢として、Maya 型
Cube と Unity 風の Simple 表示を追加する。両者は同じ viewport orientation
状態、スナップ、ドラッグ軌道を使い、表示・ヒット領域だけを切り替える。
Navigator 内の `Cube` / `Simple` ボタンから選び、選択はアプリ設定に保存する。

## タブ責務

- `Composition Viewer` は Dock／パネルタブ。右クリックメニューは閉じる、
  フォーカス、分離、Dock 復帰、最大化などのワークスペース操作に限定する。
- `Comp1` はドキュメント／編集コンテキストタブ。未保存マークと保存確認を
  所有し、右クリックメニューはドキュメントの閉じ方や保存操作に限定する。
- 未保存マークを Dock タブへ表示せず、Dock 配置操作をドキュメントタブへ
  混在させない。
- 通常時の常設要素はタブ名と閉じるボタンだけとし、その他の操作は
  右クリックメニューへ収める。
- 現在の `Comp1` は単独の編集コンテキストであり、右クリックの
  「コンポジション表示を閉じる」は表示だけを閉じてプロジェクトを保持する。
  将来、独立した複数ドキュメントタブを導入する場合だけ、閉じる操作を
  dirty-state の保存確認へ接続する。

## 必須指示: VP 周辺 UI のみを参照する

この画像の採用を、Viewport 全体の再現・改修の許可と解釈してはならない。参照してよいのは、描画領域の外側にあるタブ、上部ツールバー、下部の表示／再生コントロール、ステータス行の配置・密度・配色・区切り方だけである。

- キャンバス内の文字、球、図形、背景、構図はダミーであり、再現・実装・初期コンテンツ化を禁止する。
- 選択枠、ハンドル、アンカー、変換軸、ギズモ、セーフガイド、描画領域内の HUD／方向表示は採用対象外。この画像を根拠に既存の描画・操作・形状・配色を変更してはならない。
- 既存の承認済みギズモ仕様と Viewport の描画・入力・レンダリング責務を維持する。変更にはユーザーから別途明示的な依頼が必要。
- 画像内のボタンやタブの存在は、新機能追加、ショートカット変更、ビュー構造変更の許可ではない。周辺 UI の実装では既存機能と責務に対応付け、倍率表示の重複など生成上の不整合をそのまま再現しない。

以下の生成プロンプトは制作履歴であり、上記の採用範囲を広げる実装指示ではない。画像・プロンプトと本指示が矛盾する場合は、本指示を優先する。

## Generation prompt

Use case: ui-mockup. Generate one high-fidelity desktop UI screenshot mockup for ArtifactStudio Composition Viewport, landscape 16:9, sharp legible English UI. Professional dense compositing DCC layout inspired by After Effects and Blender, original ArtifactStudio styling. Entire image a flat front-facing composition editor panel, no physical monitor and no perspective on UI. Charcoal #242629 panels and #191b1e viewport surround, off-white text, restrained amber #e4ad53 active controls and editable numbers. Tight squared controls, subtle separators, solid readable tool icons, no rounded dashboard cards or glowing sci-fi UI. Composition viewport occupies at least 78 percent of image area, no project browser, no effects inspector, no full timeline. Compact top tab row 'Composition 01' 'Layer Solo'; next toolbar grouped selection, move rotate scale, anchor, pen, shape, then Snapping, Guides and overlays. Canvas shows an appealing composed motion-design still: off-white rectangular 16:9 artboard on dark surrounding pasteboard, large navy lettering 'FORM / MOTION', a coral orange sphere and cobalt geometric shapes, subtle depth. One selected shape has a clean amber bounding rectangle, 8 compact handles, a visible anchor cross and red green transform axes, overlays confined to selected object. Faint title/action safe guides within artboard. Minimal top-left canvas label 'Active Camera', upper-right small orientation axis gizmo. Canvas unobstructed. Bottom single compact viewer control strip: '50%' zoom, 'Fit', 'Full' resolution, 'RGB', transparency grid, 'Active Camera', '1 View', timecode '00:00:12:08', frame-step and play controls. Small bottom status shows '1920 × 1080', '24 fps'. Carefully organized practical AE-like viewer chrome with Blender-style manipulation clarity. No large floating HUD or selection-count badge. Deliver only the mockup image.
