# MILESTONE: ArtifactPr 音声クリップのフェード／クロスフェード（DAW24）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/DAW_LIKE_AUDIO_FEASIBILITY_2026-11-29.md` §5
**優先度:** 効果 中 / コスト M

## 1. 目的

ArtifactPr の NLE タイムラインで、音声クリップの端にフェード／クロスフェードを入れられるようにする。現在は音量が定数なので、継ぎ目で音が切れる。

## 2. 現状（静的事実）

- `ArtifactPr/include/ArtifactPrEditorEngine.ixx:30-46`: クリップはスカラー `volume` のみで、フェード長／曲線のフィールドが無い。
- `ArtifactPr/include/ClipEffects.ixx:25-46,63-64`: フェード区間／曲線と `audioGainFactor` の仕組みは存在するが、映像トランジション／効果ゲインに使われる。
- `ArtifactPr/src/SequenceAudioRenderer.cpp:193-205`: オフライン音声ミックスは `clipPlan.volume` のみを適用し、クリップ境界のクロスフェードが無い。
- `docs/analysis/REPORT_ARTIFACTPR_VP_RENDERING_VS_ARTIFACT_2026-08-31.md:106,109`: クリップ効果と固定された RenderPlan を記録するが、音声フェード用の項目は無い。
- `MILESTONE_TIMELINE_DESIGN_AUDIT_2026-07-04.md:249` のフェードハンドルは本体 Artifact の話で、ArtifactPr のモデルではない。

## 3. スコープ

### 対象

- クリップに fadeIn / fadeOut 長と曲線を追加（既存の `TransitionFadeCurve` を再利用）
- オフライン Mix でエンベロープを適用
- 重なり区間のクロスフェード（等 power または linear を選択）

### 非対象

- タイムライン上のハンドル直接操作（モデルとレンダリングが先）
- 本体 Artifact の音声レイヤー（別途）

## 4. 実装フェーズ

### Phase 1: モデル

1. クリップへ 2 つのフェード長と曲線追加
2. 既存 JSON に保存（欠損時は 0）
3. 既存クリップの見た目は変えない

### Phase 2: レンダリング

1. `SequenceAudioRenderer` がサンプル位置からゲインを計算
2. 重なり区間は 2 クリップのゲインを合成
3. フェード 0 で従来の定数音量と一致

### Phase 3: 検証

1. フェードインで先頭が 0 から始まる
2. 重なりで段差／クリックが出ない
3. 保存／再読込で設定が残る

## 5. 受入条件

- [ ] フェードが音に反映される
- [ ] クロスフェードで継ぎ目が滑らか
- [ ] フェード 0 で既存出力と一致
- [ ] サブモジュール変更はユーザー承認後に実施（本稿は設計のみ）

## 6. リスク

- `ArtifactPr` は子リポジトリで、実装には明示許可が必要
- 曲線種別の追加で RenderPlan のキャッシュキーが変わる

## 7. 見積

Phase 1: 5–7h / Phase 2: 10–14h / Phase 3: 6h → 合計 21–27h

## 8. 未検証・要確認

- `ClipEffects.ixx` のフェード曲線を音声へ転用できるか
- 等 power クロスフェードの既定選択
