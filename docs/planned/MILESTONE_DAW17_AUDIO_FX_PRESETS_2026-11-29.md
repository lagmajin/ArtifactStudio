# MILESTONE: 音声 FX ユーザープリセット（DAW17）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/DAW_LIKE_AUDIO_FEASIBILITY_2026-11-29.md` §2.5
**優先度:** 効果 中 / コスト M

## 1. 目的

コンプレッサーや EQ の設定に名前を付けて保存し、別のクリップ／プロジェクトへ呼び出せるようにする。音声 FX は既に JSON 化できるため、主な作業は UI と保存先だ。

## 2. 現状（静的事実）

- `Artifact/include/Effect/ArtifactEffectPreset.ixx:131`: `apply()` は `ArtifactAbstractEffect*`（視覚）専用。
- `Artifact/src/Effect/ArtifactEffectPreset.cpp:521-547`: 視覚ベースの `setPropertyValue()` を使用。`:712-782`: 既定プリセットはすべて視覚系。`:177-190`: `PresetCategories` に Audio が無い。
- `Artifact/include/Audio/Effects/ArtifactAudioEffectBase.ixx:97-117`: 音声 FX の JSON キャプチャは既に存在。
- FX メニュー（`AudioMixerWidget.cpp:447-575`, `ArtifactCompositionAudioMixerPresentation.cpp:718-839`）にプリセット操作が無い。
- `MILESTONE_EFFECT_SYSTEM_IMPROVEMENT_2026-03-28.md:6` は視覚エフェクトのプリセット保存、`MILESTONE_PLUGIN_PRODUCTION_HARDENING.md:441` はプラグイン用で、いずれも音声バス FX ではない。

## 3. スコープ

### 対象

- 音声 FX 専用のプリセット型（ID / 表示名 / effect ID / JSON）とカテゴリ Audio
- 保存／呼び出し／削除の UI（両ミキサーの FX メニュー）
- 既存 JSON シリアライザを流用した往復

### 非対象

- 視覚エフェクトのプリセット機構の変更
- プリセットのクラウド共有

## 4. 実装フェーズ

### Phase 1: 型と保存

1. 音声 FX プリセット型を追加（既存の保存基盤に載せる）
2. `ArtifactAudioEffectBase` の JSON をそのまま格納
3. 既定プリセットは空（ユーザー作成のみ）

### Phase 2: UI

1. FX メニューへ「プリセットを保存」「プリセットを適用」「削除」を追加
2. 選択中エフェクトの現在値を保存
3. 適用時に既存の Undo 境界で 1 Undo にまとめる

### Phase 3: 検証

1. 保存→別クリップへ適用で同じ値になる
2. プロジェクト再起動後もプリセットが残る
3. 削除しても他プリセットに影響しない

## 5. 受入条件

- [ ] プリセットの保存／適用／削除ができる
- [ ] JSON が往復する
- [ ] 視覚エフェクトのプリセットが回帰しない
- [ ] 新規シグナル／スロットなし

## 6. リスク

- プラグイン FX のパラメータ JSON が不安定で、プリセットが壊れる
- 保存先をプロジェクト内にするかグローバルにするかで意味が変わる（グローバルを既定にする）

## 7. 見積

Phase 1: 6–8h / Phase 2: 8–12h / Phase 3: 5h → 合計 19–25h

## 8. 未検証・要確認

- 既存ユーザー設定ファイルのどこへプリセットを置くか
- `ArtifactAudioEffectBase` の JSON にプラグイン固有データが含まれるか
