# MILESTONE: 5.1/7.1 の per-channel メーター（DAW25）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/DAW_LIKE_AUDIO_FEASIBILITY_2026-11-29.md` §5
**優先度:** 効果 中 / コスト M

## 1. 目的

マルチチャンネル出力で、センター／LFE／サラウンドのレベルを個別に確認できるようにする。現在は L/R の 2 チャンネルに潰されている。

## 2. 現状（静的事実）

- `ArtifactCore/include/Audio/AudioBus.ixx:117-120`: `getPeakLevel(int channelIndex)` / `getRMSLevel(int channelIndex)` が任意チャンネルに対して存在。
- `ArtifactCore/src/Audio/AudioSpectrum.cpp:149-153`: LFE（c == 3）を明示的に除外し、`:152-189` で非 LFE チャンネルを走査。
- `Artifact/src/Widgets/AudioMixerWidget.cpp:1012-1013`: `max(ch0, ch1)` しか使わない。
- `Artifact/src/Audio/ArtifactAudioMixer.cpp:499-543`: L/R のみ計算・伝播。
- `Artifact/include/Widgets/AudioMixerWidget.ixx:79-80`: ラウドネス表示はバス全体で 1 つだけ。
- `MILESTONE_MULTICHANNEL_AUDIO_OUTPUT_2026-07-02.md` はレンダ／ルーティング／ダウンミックスでメーター UI は扱わない。

## 3. スコープ

### 対象

- チャンネル数に応じて per-channel メーター行を生成
- LFE を別表示し、ラウドネス集計から除外する既存契約を維持
- ステレオ表示は従来どおり

### 非対象

- スピーカー割当て／ダウンミックスの変更
- 新しいラウドネス測定（`MILESTONE_BROADCAST_MEDIA_FOUNDATION_2026-08-06.md` を正本とする）

## 4. 実装フェーズ

### Phase 1: チャンネル判定

1. バスのチャンネル数と配置を 1 か所で解決
2. LFE の index を既存契約（c==3）から取得
3. 未知の配置は安全にステレオ表示へフォールバック

### Phase 2: 表示

1. 既存 `AudioLevelMeterWidget` をチャンネル数分だけ生成（新規 QPainter 禁止）
2. LFE 行にラベルを付与
3. ステレオ、つまり 2ch のときは既存レイアウトを維持

### Phase 3: 検証

1. 6ch / 8ch で全チャンネルが表示される
2. LFE がラウドネス集計に含まれない
3. 2ch で回帰しない

## 5. 受入条件

- [ ] per-channel レベルが表示される
- [ ] LFE の扱いが既存契約と一致
- [ ] ステレオ表示が変わらない
- [ ] ホットパスでウィジェットを作らない

## 6. リスク

- チャンネル配置の判定を誤るとラベルが入れ替わる
- 8ch 分のメーター描画がフレーム時間を圧迫する

## 7. 見積

Phase 1: 4h / Phase 2: 8–12h / Phase 3: 5h → 合計 17–21h

## 8. 未検証・要確認

- 現在のチャンネル配置を保持する型
- `AudioBus` のチャンネル数が固定か実行時に変わるか
