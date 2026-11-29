# MILESTONE: 真の半音ピッチシフト（DAW05）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/DAW_LIKE_AUDIO_FEASIBILITY_2026-11-29.md` §2.2
**優先度:** 効果 高 / コスト M

## 1. 目的

`AudioSyncTools::pitchShift()` の「時間を変えずにピッチを変える」という契約を実際に満たす。現在は再サンプリングのため、ピッチを上げるとクリップが短くなる。

## 2. 現状（静的事実）

- `Artifact/include/Audio/ArtifactAudioWaveform.ixx:216-217`: `pitchShift(segment, semitones)` を「Pitch shift (without time change)」と宣言。
- `Artifact/src/Audio/ArtifactAudioWaveform.cpp:692-695`: `rate = pow(2, semitones/12); return timeStretch(segment, rate);`。
- 同 `:646-690`: `timeStretch()` は線形サンプルインデックス再サンプリングで、長さが `1/rate` になる。
- 本番の呼び出しはゼロ（`deClick()` 以外の `AudioSyncTools` は未使用）。

## 3. スコープ

### 対象

- ピッチシフトを「リサンプリング＋ピッチ保持伸縮」の 2 段で実装
  - 例: +2 半音 → リサンプリングで音程を上げ、`ratio = 1/rate` で元の長さへ伸縮
- DAW04 の processor を再利用（新規 DSP を作らない）
- 入出力のサンプル数を保つ契約をテストで固定

### 非対象

- フォルマント保持／ボイス変換
- リアルタイムモニタリング（オフライン処理のみ）

## 4. 実装フェーズ

### Phase 1: 契約の修正

1. `pitchShift()` を 2 段処理へ変更
2. サンプル数・サンプルレートが入力と同一であることをテスト
3. 0 半音で入力と一致

### Phase 2: 数値品質

1. 境界処理（先頭／末尾のグレイン）のクリックを抑える
2. 高半音数でのエイリアスを確認
3. 失敗時に元セグメントを返す

### Phase 3: 検証

1. 正弦波 +12 半音で 2 倍周波数・同一長
2. 音楽クリップで長さが変わらない
3. 既存 `deClick()` 経路が回帰しない

## 5. 受入条件

- [ ] ピッチが半音単位で変わる
- [ ] 長さが変わらない
- [ ] 0 半音で恒等
- [ ] 非有限入力でクラッシュしない

## 6. リスク

- DAW04 の processor が未完成だと、本件の品質も上限を超えられない
- 2 段処理で高周波が劣化する

## 7. 見積

Phase 1: 5–7h / Phase 2: 8–12h / Phase 3: 4h → 合計 17–23h

## 8. 未検証・要確認

- 許容する半音範囲（-24〜+24 等）
- 既存 API の呼び出し側が長さ変化を前提にしていないか（呼び出しゼロなので影響小）
