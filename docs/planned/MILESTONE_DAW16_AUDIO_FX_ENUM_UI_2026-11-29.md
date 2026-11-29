# MILESTONE: Enum/Int 音声 FX パラメータの UI（DAW16）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/DAW_LIKE_AUDIO_FEASIBILITY_2026-11-29.md` §2.5
**優先度:** 効果 中 / コスト S

## 1. 目的

リバーブの Algorithm やディストーションの Mode を、数値のスピンボックスではなく名前付き選択肢として編集できるようにする。

## 2. 現状（静的事実）

- `Artifact/include/Audio/Effects/ArtifactAudioEffectBase.ixx:54-70`: `AudioEffectParameterType::Enum` / `Int` と `enumValues` を宣言。
- `Artifact/src/Audio/Effects/ReverbEffect.cpp:397-398`, `DistortionEffect.cpp:121-122`: ラベル配列を渡している。
- `Artifact/src/Widgets/AudioMixerWidget.cpp:398-418`: Bool 以外をすべて `QDoubleSpinBox`（`setDecimals(1)`）で表示。
- `Artifact/src/Widgets/ArtifactCompositionAudioMixerPresentation.cpp:748`: 同じパラメータエディタを再利用。
- `enumValues` の利用箇所はリポジトリ全体でゼロ。

## 3. スコープ

### 対象

- Enum 型は QComboBox でラベル表示、Int 型は整数スピンボックス
- 既存の `AudioEffectParameterType` と `enumValues` をデータ源として使う
- 両ミキサーで同じエディタを共有

### 非対象

- 新しいパラメータ型の追加
- parameter のオートメーション（候補プール）

## 4. 実装フェーズ

### Phase 1: 型分岐

1. `createParameterEditor()` に Enum / Int の分岐を追加
2. Enum は `enumValues` を項目として設定
3. 値の範囲外は既定値へクランプ

### Phase 2: 共有化

1. 両ミキサーが同じエディタを呼ぶことを確認
2. 変更がバスの effect へ反映されること
3. Undo は既存の編集境界を利用（DAW17 と統合可能）

### Phase 3: 検証

1. Algorithm / Mode が名前で表示される
2. 選択が実際のエフェクトへ反映される
3. Float パラメータが回帰しない

## 5. 受入条件

- [ ] Enum がコンボで表示される
- [ ] Int が整数入力になる
- [ ] 既存 Float / Bool が変わらない
- [ ] QtCSS / `QColorDialog` なし

## 6. リスク

- `enumValues` と実際の数値の対応が効果ごとに異なる（0 始まりか 1 始まりか）
- 保存済み数値が範囲外のときの表示が不定

## 7. 見積

Phase 1: 2h / Phase 2: 2h / Phase 3: 2h → 合計 6h

## 8. 未検証・要確認

- `enumValues` の型とインデックス規約
- 既存エフェクトの Enum パラメータ一覧
