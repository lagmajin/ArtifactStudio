# MILESTONE: 定規単位と原点モードの描画反映（VPO02）

**最終更新:** 2026-12-07
**ステータス:** In Progress（描画実装済み・ビルド／実動確認待ち）
**元分析:** `docs/analysis/VP_OFFLINE_RENDER_NEW_IDEAS_2026-11-29.md` §2.1
**優先度:** 効果 中 / コスト S

## 1. 目的

既存の UI／設定にある「パーセント単位」「原点モード」を、定規の目盛り起点・符号・ラベルへ正しく反映する。

## 2. 現状（2026-12-07 静的確認）

- Pixels / Percent と TopLeft / Center / BottomLeft の UI、controller setter、QSettings 保存／復元は既存実装にある。
- Composition overlay は単位に応じたラベルとスケールを使い、Center / BottomLeft の原点を軸ごとに計算する。
- `ViewportRulerData::generateTicks()` は原点からメジャー／サブ目盛りを整列し、BottomLeft の Y ラベルが上向きに増える符号を使う。
- setter は目盛りキャッシュを無効化し、パン／ズーム／設定変更時に tick とラベルを再計算する。

## 3. スコープ

### 対象

- Percent 選択時に座標をコンポサイズで割って表示
- 3 つの原点モードで目盛り起点を切り替え
- 既存 VP メニューに単位／原点の選択を追加

### 非対象

- mm/cm などの新単位（SPEC の将来計画）
- 定規マネージャの再設計

## 4. 実装フェーズ

### Phase 1: 描画

1. 定規描画で現在の unit/origin を読む
2. Percent は `x / compWidth * 100` で計算し、ラベルに `%` を付ける
3. 原点ごとの基準点と符号を 1 か所で定義

### Phase 2: UI と保存

1. 既存メニューの列挙選択を再利用し、新規 signals を追加しない
2. 既存 QSettings の保存／再読込を維持
3. 既定は Pixels / TopLeft で従来表示を維持

### Phase 3: 検証

1. Percent + TopLeft で中心が 50% になる
2. Center 原点で中央が 0%、左右／上下の端が +/- になる
3. 既定値で画像が変わらない

## 5. 受入条件

- [ ] 2 enum が描画に反映される
- [ ] UI から変更できる
- [ ] 保存／再読込が往復する
- [ ] フレーム中に文字列生成を増やさない

## 6. リスク

- 原点変更でマウス座標表示との対応が壊れる
- Percent の丸めで目盛りが揺れる

## 7. 見積

Phase 1: 3h / Phase 2: 3h / Phase 3: 2h → 合計 8h

## 8. 未検証・要確認

- 実表示で Percent の中心が 0%、両端が ±50% になることを確認する
- Center と BottomLeft で軸・目盛り・ラベルの位置が一致することを確認する
- 既定 Pixels / TopLeft の表示と設定再読込を実動で確認する
