# MILESTONE: VST2 パラメータ表示メタデータの保持（DAW30）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/DAW_LIKE_AUDIO_FEASIBILITY_2026-11-29.md` §5
**優先度:** 効果 中 / コスト S

## 1. 目的

VST2 プラグインから取得したパラメータ名・単位・離散性を、汎用エディタへ正しく渡す。現在は取得した直後に捨てられている。

## 2. 現状（静的事実）

- `Artifact/src/VST/VSTHost.cpp:526-541`: `kEffGetParamName` / `kEffGetParamDisplay` / `kEffGetParamLabel` を問い合わせ、`:535` で `isDiscrete` を検出するが、`:540` で `false` に上書きし、min/max/default を 0..1 にハードコードする。
- `Artifact/src/VST/VSTEffect.cpp:503-513`: `displayName = param.name` を設定するだけで `param.display` を無視。`isDiscrete` は常に false のフラグ経由で Bool へ変換される。
- `MILESTONE_VST3_HOST_2026-07-03.md:67-70` はパラメータ UI を高レベルで計画、`MILESTONE_AUDIO_PLUGIN_EDITOR_WINDOWS_2026-09-24.md:7,40` は headless プラグイン用汎用エディタを約束するが、メタデータの忠実性は扱わない。

## 3. スコープ

### 対象

- 取得した name / display / label / isDiscrete を保持するパラメータ情報型
- min/max/default をプラグイン応答から設定（応答が無い場合のみ 0..1）
- DAW16 の Enum UI へ接続し、離散パラメータを選択肢として表示

### 非対象

- VST2 ホストのロード／オーディオ処理
- VST3 / CLAP のパラメータ契約（別経路）

## 4. 実装フェーズ

### Phase 1: メタデータ保持

1. `VSTHost.cpp:540` の上書きを削除し、検出値を維持
2. min/max/default を問い合わせ結果から設定
3. 応答が無いプラグインは 0..1 へフォールバック

### Phase 2: UI 接続

1. `VSTEffect.cpp:503-513` で display / label を保持
2. `isDiscrete` を DAW16 の Enum パラメータへ変換
3. 既存の汎用エディタで名前・単位が表示される

### Phase 3: 検証

1. 離散パラメータがコンボで表示される
2. 単位（dB 等）が表示される
3. VST3 プラグインの表示が回帰しない

## 5. 受入条件

- [ ] メタデータが捨てられない
- [ ] 離散パラメータが選択可能
- [ ] 応答なしで安全にフォールバック
- [ ] QtCSS / `QColorDialog` なし

## 6. リスク

- VST2 の `kEffGetParamDisplay` を呼ぶタイミングによっては文字列が不安定
- `isDiscrete` を Bool とみなす既存 UI があり、意味が衝突する

## 7. 見積

Phase 1: 2h / Phase 2: 3–4h / Phase 3: 2h → 合計 7–8h

## 8. 未検証・要確認

- `kEffGetParamDisplay` のバッファ寿命
- DAW15（スタブ除外）と DAW16（Enum UI）の実装順
