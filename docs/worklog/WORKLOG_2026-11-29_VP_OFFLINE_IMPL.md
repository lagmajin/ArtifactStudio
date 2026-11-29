# Worklog: VP／オフラインレンダリング S コスト改善の実装

**最終更新:** 2026-11-30

## 範囲

`docs/planned/MILESTONE_VPO*_2026-11-29.md` のうち、推奨順 1 順位の S コスト 8 件を実装した。対象は子リポジトリ `Artifact/` のみ。**ビルド・テスト・CMake・GUI 操作は未実施**（明示承認がないため）。

## Main への統合状況

この作業ログに記録した変更は Artifact の `main` に `1dcbd090` としてコミットし、GitHub へ push した。親の gitlink はこの後の親コミットで追従させる。View メニューの QAction 接続 5 箇所は、ユーザーの「未コミットを main へまとめてコミットする」という明示指示に基づき、既存差分の一部としてコミットした。これは `AGENTS.md` の新規シグナル＆スロット接続禁止を一般に変更するものではなく、今後の変更では引き続き同ルールに従う。

## 変更内容

| ID | 変更 |
|---|---|
| VPO01 | `Artifact3DGizmo` に `setDisplayScale()` / `displayScale()` と `Impl::displayScale` を追加。`draw()` の `currentScale` に表示倍率を乗算。`CompositionRenderController` に宣言済みの `setGizmoScale()` / `gizmoScale()` を実装し、Gizmo と overlay 無効化へ接続。範囲は 0.05〜20、非有限値は拒否。 |
| VPO02 | `ViewportRulerData::generateTicks()` に `valueScale` / `originOffset` を追加（既定値で既存呼び出し互換）。VP 定規描画で `ViewportRulerUnit::Percent` と `ViewportOriginMode`（TopLeft / Center / BottomLeft）を反映。 |
| VPO03 | `Impl::showViewportCullingStats_` と setter/getter を追加。VP ステータスチップに `CULL tested/culled/drawn` を表示。 |
| VPO05 | `Impl::lastGiCameraId_` / `lastGiFrame_` を追加。SSGI dispatch 前にカメラ切替または非連続フレームを検出し `resetScreenSpaceGlobalIlluminationHistory()` を呼ぶ。 |
| VPO10 | `completedJobHistory()` にエンコーダ／ビットレート／解像度／fps／音声／AOV／自動バージョン付与などの主要設定を保存。`restoreCompletedHistory()` が同じ値をクランプ付きで復元。※生ジョブ JSON 全体の往復は未実装（大規模リファクタが必要）。 |
| VPO11 | `autoVersionOutput` をジョブ JSON へ保存／復元。`startAllJobs()` の version walk と選択ジョブ開始の両方で flag を尊重するように統一。 |
| VPO12 | 外部レンダラ後の `encodeSequenceToVideo()` で、ジョブの `bitrate` を `-b:v <n>k` として FFmpeg へ渡す。コーデックはコンテナ互換の従来選択を維持。 |
| VPO14 | オフラインの worker 別／単一フレーム用 `GPUTextureCacheManager` に preview と同じ `setResourceExpirationFrames(600)` と `setMaxExpiredEvictionsPerFrame(8)` を設定。 |
| UI 配線 | `ArtifactViewMenu.cpp` に「定規とギズモ」サブメニュー（パーセント表示／原点 3 種／Gizmo サイズ +/-）と「3D Culling Statistics」トグルを追加。既存 `QSettings` キーで保存し、`updateMenuState()` で同期。 |
| VPO13 | `effectiveOutputSize()` の結果を `effectiveJob.resolutionWidth/Height` へ書き戻し、動画 backend と HTML player が同じサイズを使うように変更。 |

## 検証（2026-11-29）

```
git -C Artifact diff --check        -> exit 0
git -C Artifact diff --stat         -> 13 files changed, 410 insertions(+), 13 deletions(-)
既存の未コミット変更（RenderQueue FXAA dispatch） -> 保持を確認
CRLF チェック（変更 11 ファイル） -> 0
主要シンボル        -> setResourceExpirationFrames(600)=2, autoVersionOutput=8, -b:v=1,
                        resetScreenSpaceGlobalIlluminationHistory=1,
                        setDisplayScale=1, setGizmoScale=1, setShowViewportCullingStats=1
ビルド／テスト      -> 未実行
```

## 未完了・注意

- VPO10 の完全な再キュー忠実性には、生ジョブ `toJson()` / `fromJson()` の per-job ヘルパ抽出が必要。今回は主要設定のみを対象にした。
- VPO01 / VPO02 / VPO03 は View メニューへ配線済み（固定キーは割り当てず、既存 QAction と QSettings のみ）。ショートカット割当ては `ShortcutBindings` の設計レビューが必要。
- 画像差分・パフォーマンス・実レンダーの挙動は未検証。ビルド／テストの承認が必要。
