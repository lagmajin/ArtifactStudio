# MILESTONE: 最終リミッタの公開と保存（DAW02）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/DAW_LIKE_AUDIO_FEASIBILITY_2026-11-29.md` §2.1
**優先度:** 効果 高 / コスト M

## 1. 目的

全コンポジションに固定値で効いている最終リミッタを、Threshold / Look-ahead / Attack / Release を設定できるようにし、保存・再読込できるようにする。

## 2. 現状（静的事実）

- `Artifact/include/Audio/ArtifactAudioLimiter.ixx:20-23`: `threshold_=0.9f`, `lookAheadMs_=3.0f`, `attackMs_=1.0f`, `releaseMs_=100.0f` は private で setter なし。公開 API は `process()` / `reset()` のみ。
- `Artifact/src/Composition/ArtifactAbstractComposition.cpp:5600,5661`: `impl_->limiter_.process()` と `softClipAudioSegment()` が両経路で無条件に走る。
- `Artifact/src/Widgets/ArtifactCompositionAudioMixerPresentation.cpp:1556-1604`: マスターストリップは mute / fader / meter のみで、pan は明示的に無効、リミッタ欄は無い。
- 挿入可能な `LimiterEffect` には既にパラメータモデルがある（再利用候補）。

## 3. スコープ

### 対象

- 4 パラメータの setter/getter と範囲クランプ
- コンポジションの既存 JSON 経路への保存／再読込
- マスターストリップへの最小の編集 UI（既存ウィジェットと theme token のみ）

### 非対象

- リミッタ算法の変更
- `LimiterEffect` と最終リミッタの統合（別段階）

## 4. 実装フェーズ

### Phase 1: パラメータ API

1. 4 値の setter/getter を追加し、非有限値・範囲外をクランプ
2. 既定値は現行定数を維持（既存出力を変えない）
3. `process()` が設定値を読むようにする

### Phase 2: 保存

1. コンポジション JSON に 4 値を追加（欠損時は既定値）
2. 保存／再読込の往復テストを既存テストに追加
3. Undo は既存のコンポ設定コマンド経路に乗せる（新規 signals 禁止）

### Phase 3: UI

1. マスターストリップに 4 項目を追加
2. 数値入力は既存のスピンボックスを流用（QtCSS 禁止）
3. 変更が即時にリミッタへ反映されること

## 5. 受入条件

- [ ] 4 値が編集できる
- [ ] 既定値で既存出力と一致する
- [ ] 保存／再読込で往復する
- [ ] 非有限値で破綻しない
- [ ] フレーム中に文字列を生成しない

## 6. リスク

- しきい値を下げすぎると最終出力が歪む（UI で推奨範囲を表示）
- 既存プロジェクトの音が変わらないことを保証する必要がある

## 7. 見積

Phase 1: 4h / Phase 2: 5–7h / Phase 3: 5–7h → 合計 14–18h

## 8. 未検証・要確認

- 保存先をコンポジション設定にするか、マスターバス設定にするか
- `softClipAudioSegment()` を無効化するオプションが必要か
