# Pre-compose dialog design reference

**最終更新:** 2026-12-05

Version 2 は実装参照として採用し、Version 1 は比較用に残す。

- `precompose-dialog-concept-2026-09-09.png`: Version 1。現行項目のみの基準案。
- `precompose-dialog-v2-preview-2026-09-09.png`: Version 2・採用。プリコンポーズ予定の静止サムネイルと概要を加えた案。

参照対象は、現行 `PrecomposeDialog` の名前、選択レイヤー一覧、2つの配置方法、3つのチェック項目、Windows順の確定／キャンセル操作の配置・密度・配色に限定する。画像を根拠に新しい処理、選択方式、signal／slotを追加しない。

Version 2 のサムネイルは実画像を生成せず、選択レイヤー名から構成を示す軽量 owner-draw とする。毎フレーム生成せず、選択内容変更時だけ更新する。

## 2026-09-21 実装調整（実機確認待ち）

- 名前ラベルと44px入力欄を縦配置。選択件数は一覧見出しの右へ移動し、一覧は132pxのスクロール領域に固定。
- 左の設定欄と右のプレビューを7:3で配分し、縦区切りを追加。確定／キャンセルは左設定欄の下に配置。
- 全子ウィジェットのパレットとローカルFusionスタイルを統一し、コンテナ由来の背景色の不一致を解消する構成へ変更。背景は均一なチャコール、入力面のみ暗いインセット色。
- 選択ラジオ／チェックとOKをアンバーに統一。一覧の絵文字をファイルアイコンへ置換し、プレビューは選択名を持つ斜めのレイヤー図形へ変更。
- 実画像や架空の解像度・時間を追加していない。ビルド、DPI／画面サイズ、キーボード操作、実画面と採用画像の比較は未実施。

## Legacy reference

![Legacy pre-compose dialog reference](precompose-dialog-legacy-reference.jpeg)

Historical reference from the former `docs/image/` collection; the Version 2 design above remains the implementation reference.
