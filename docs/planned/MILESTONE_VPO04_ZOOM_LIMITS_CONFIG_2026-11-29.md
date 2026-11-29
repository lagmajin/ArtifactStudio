# MILESTONE: ズーム上限とフィット余白の設定化（VPO04）

**最終更新:** 2026-11-29
**ステータス:** Not Started（設計のみ・未ビルド）
**元分析:** `docs/analysis/VP_OFFLINE_RENDER_NEW_IDEAS_2026-11-29.md` §2.1
**優先度:** 効果 中 / コスト S

## 1. 目的

ズーム範囲と「画面に合わせる」余白を定数ではなく設定にし、チーム／ショット単位で一定の運用を可能にする。

## 2. 現状（静的事実）

- `Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerImpl.cpp:571-572`: `kMinimumViewportZoom = 0.05f`, `kMaximumViewportZoom = 64.0f`。
- `Artifact/src/Widgets/Render/ArtifactCompositionRenderControllerViewNavigation.cpp:948-949,1042-1051,1092-1101,1234,1366-1375`: 同じ上限下限と固定の余白 `0.05f` が 4 経路に重複。
- `Artifact/src/Widgets/ArtifactCompositionEditor.cpp:12942-12943`: spinbox でも同じ範囲をハードコード。
- 設定 API／preference key は存在しない。
- `MILESTONE_ZOOM_TO_FIT_2026-04-10.md:26,71,73-74,90` は固定値の実装済みとして記録するのみで、設定化は未計画。

## 3. スコープ

### 対象

- 最小／最大ズームと fit margin の設定値と既定値
- 5 箇所の定数参照を 1 つの取得関数へ集約
- 既存設定 UI への入力と保存／再読込

### 非対象

- ナビゲーション挙動そのものの変更
- BP's pan/zoom ジェスチャの再設計

## 4. 実装フェーズ

### Phase 1: 集約

1. 設定値を保持する小さな値型と getter を追加
2. Navigation / Editor の定数参照を getter へ置換
3. 既定値は 0.05 / 64.0 / 0.05 で従来どおり

### Phase 2: UI と保存

1. 既存設定画面に 3 値を追加（QtCSS 禁止）
2. 不正値（min > max、0 以下）をクランプ
3. 保存／再読込の往復

### Phase 3: 検証

1. 上限を下げるとそれ以上ズームできない
2. fit margin を変えるとフレーム余白が変わる
3. 既定値で既存操作と一致

## 5. 受入条件

- [ ] 3 値が設定できる
- [ ] 重複定数が消える
- [ ] 既定値で回帰しない
- [ ] フレーム中に設定を読み直さない

## 6. リスク

- 設定値が Extreme なとき fit が発散する
- 既存のショートカット／ダブルクリック挙動と競合する

## 7. 見積

Phase 1: 3h / Phase 2: 4h / Phase 3: 2h → 合計 9h

## 8. 未検証・要確認

- fit margin がピクセルか比率か
- 既存設定ファイルのスキーマ位置
