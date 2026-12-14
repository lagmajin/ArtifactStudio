# Celestial Orbit Motion（天体軌道モーション）

**ステータス:** In Progress

**最終更新:** 2026-12-02
ステータス: ビルド、軌道計算、キーフレーム補間、Undo/Redo、保存・再読込の回帰テスト成功。Inspector 見出し・ラベルの4言語翻訳を追加。実機描画の受け入れは保留。

## 1. 目的

レイヤーごとに「天体が軌道を公転する」手続き的モーションを付与する基盤を実装する。
円軌道だけでなく、Kepler の法則に従う楕円軌道（離心率・傾斜・軌道面の回転・近日点通過時の加速）を
再現し、既存のキーフレーム／レイヤー階層／親変換合成と整合する形で組み込む。

## 2. 既存基盤の再利用

本件は新規の描画パイプラインやイベント配線を持たない。以下の既存資産を土台に据える。

- **3D 親変換の合成** — `Artifact/src/Layer/ArtifactLayerTransformSupport.cpp:107-159`
  の `getGlobalTransform4x4` / `getGlobalTransform4x4At` が `combineLayerTransform3D`
  （`ArtifactCore/src/Transform/TransformHelper.cpp`）で親行列を合成する。
  したがって「親 Null を回すと子が周回する」円軌道は既に成立していた。本件が足すのは
  円以外の軌道形状である。
- **3D 変換チャンネル** — `ArtifactCore/include/Animation/AnimatableTransform3D.ixx:33-42`
  に positionXYZ / rotationXYZ / scaleXYZ が既に存在し、キーフレーム対象。
- **プロパティ基盤** — `persistentLayerProperty` ＋ `setAnimatable(true)` で、
  Inspector 表示・キーフレーム・Undo・永続化を既存経路で得られる。
- **ルーティング表** — `Artifact/src/Layer/ArtifactAbstractLayerPropertyRouting.cpp` の
  `routedPropertyMetaTable()`（型・priority・impl 読み戻し）と `syncRoutedPropertyCache()`
  により、Undo 記録が成立する。

## 3. 実装範囲

### 3.1 Core: 軌道力学評価器（`ArtifactCore/include/Transform/TransformHelper.ixx` / `src/Transform/TransformHelper.cpp`）

既存の `Transform.Hlper` モジュールへ追記した。**新規 `.ixx` を追加していない**のは、
新規モジュール追加が `ArtifactCore/cmake/ArtifactCoreSources.cmake` の編集と
モジュール再スキャン（Winnt 側の実装単位再分類）を伴うため（`AGENTS.md` の
「新規 `.cppm` / `.ixx` 追加は全体再スキャン要因」）。

- `CelestialOrbitElements` — 軌道要素（半長軸・離心率・傾斜・昇交点長・近点引数・
  公転周期・位相・進行方向・自転角速度）。
- `CelestialOrbitState` — 評価結果（位置・自転角・速度・進行方向ベクトル）。
- `evaluateCelestialOrbit(elements, timeSeconds)` — Kepler 方程式
  `M = E - e sin E` を Newton 法と二分法の組み合わせ（最大 40 回）で解き、
  離心近点角から軌道面内座標と接線速度を算出する。弧面積速度が一定なので、離心率 > 0 では
  近日点付近が速く、apoapsis 付近が遅くなる。
- `makeCelestialOrbitOrientation(state, inclination, node, periapsis)` — 進行方向を
  前方軸、軌道面法線を上軸とする回転行列。`QMatrix4x4` の列として
  (right, up, forward) を組む。

いずれも純粋関数で**割り当てなし・決定論的**。ホットパスで呼び出し可能。

### 3.2 Artifact: レイヤー統合

- **状態保持** — `Artifact/include/Layer/ArtifactAbstractLayer.ixx` に
  `LayerCelestialOrbitSettings` 構造体、`Artifact/src/Layer/ArtifactAbstractLayerImpl.cpp`
  に `celestialOrbit_` を保持。
- **プロパティグループ** — `Artifact/src/Layer/ArtifactAbstractLayerPropertyGroups.cpp` に
  `Celestial Orbit` グループを追加（Motion グループの直後）。14 プロパティ:
  `orbit.enabled` / `semiMajorAxis` / `eccentricity` / `inclination` /
  `ascendingNode` / `argumentOfPeriapsis` / `period` / `phase` / `direction` /
  `spin` / `center.x` / `center.y` / `center.z` / `orientToVelocity`。
  数値 12 個は `setAnimatable(true)` なのでキーフレーム／Expression の対象になる。
- **値の設定** — `Artifact/src/Layer/ArtifactAbstractLayerPropertyRouting.cpp` の
  ルーティング表に同パスを追加（priority はプロパティ定義と一致させる。不一致だと
  同一パスが二重登録され、Inspector の並びが崩れる）。
  setter は `notifyLayerMutation`（キャッシュ無効化と Undo 通知）＋
  `syncRoutedPropertyCache`（キャッシュ書き戻し。**これを漏らすと before == after となり
  Undo が no-op になる**）を呼ぶ。
- **毎フレーム評価** — `ArtifactAbstractLayer::celestialOrbitMotionAt(time)`。
  Orbit パラメータはアニメート値から読む（キーフレームが無ければ保存値で既定）。
  パラメータの `AbstractProperty` ハンドルは Impl に事前保持
  （`celestialOrbitChannels_` / `celestialOrbitChannelsCached_`）し、ホットパスで
  `QString` を生成したりプロパティキャッシュを引いたりしない。キャッシュは
  `getLayerPropertyGroups()` 構築時と、`celestialOrbitMotionAt` 内の遅延確保の
  両方で埋まる。
- **変換への適用（4 経路すべて）** —
  - `getLocalTransformAt()`（`ArtifactAbstractLayerTransform.cpp`）:
    Motion Dynamics の後・レイアウト適用前に位置を加算し、自転角を Z 回転に加算。
  - `getLocalTransform()`（同ファイル）: プレビュー経路。`getLocalTransformAt()`
    と同じ位相になるよう同一位置で適用。
  - `getLocalTransform4x4At()`（`ArtifactLayerTransformSupport.cpp`）:
    3D 分岐で親座標系の軌道位置を基準位置に加算し、レイヤーのアンカーを中心に
    進行方向への回転と自転を適用する。
  - `getLocalTransform4x4()`（`ArtifactAbstractLayerTransform.cpp`）:
    GPU 描画の主経路。3D 分岐は現在時刻を渡して `getLocalTransform4x4At()` と同じ実装を使う。

2026-12-02 に修正後の Debug ビルドを行い、`ArtifactCoreTransformHelperContractTest` は16件すべて合格、`ArtifactLayerPersistenceRoundTripTest` も合格した。後者は軌道半径のキーフレーム補間、軌道有効化の Undo/Redo、保存・再読込後のアンカー位置と向きを確認した。

3D サンプルは `examples/celestial-orbit/planet-and-moon-3d.artifact.json`。組み込み球体のメッシュ描画と選択枠に親を含む共通3D変換を使い、サイズの保存値が初期値と異なる場合は固定形状を読み込み時に再構築する。

実機キャプチャは Debug 版の非同期プロジェクト読み込み中に Qt のスレッド所有権アサーションで停止した。ワーカースレッドから GUI スレッド所有の `QAction` にイベントが送られたことを確認した。ビューアとソフトウェア書き出しの比較、および Inspector のロケール別キャプチャは未実施。
- **Inspector 露出** — `Artifact/src/Widgets/ArtifactPropertyPresentation.cpp` の
  `presentationAllowsGroup()` で `Celestial Orbit` を全プロファイルに対して許可。
  allow-list はレイヤー種別ごとの許可リストなので、ここに追記しないと
  グループが Inspector にも現れない。
- **永続化** — `Artifact/src/Layer/ArtifactAbstractLayerPersistence.cpp` に
  `orbit` オブジェクトの書き出し／読み込み。Motion グループと同じ明示方式。
  加えてアニメート済みパラメータは `orbit.animatedProperties` に
  keyframes／expression／envelopes として保存し、復元時に
  `getLayerPropertyGroups()` を呼んでから.Deserialize する
  （先に呼んでいないと `getProperty()` が null を返しカーブが落ちる）。

## 4. ビルドとテスト結果

- **ArtifactCore ビルド成功**（Ninja ツリー `out/build/x64-Debug-Agent`、
  VS 18 Insiders MSVC 14.52、CMake 4.4.4）。
- **Artifact ビルド成功**。`bin/Debug/Artifact.exe` を生成。
- **契約テスト成功**。`ArtifactCoreTransformHelperContractTest` は 14 ケース
  （既存 6 ＋ 軌道力学 8）すべて PASSED。

## 5. 併せて修正した既存欠陥

本件とは無関係だが、ビルドを成立させるために HEAD で既に壊れていた箇所を
4 件修正した。いずれも `git show HEAD:<file>` で同じ形の記述が既にあり、
本件が混入した的回帰ではない。
| ファイル | 内容 | 修正 |
| --- | --- | --- |
| `ArtifactCompositionRenderControllerViewportGeometry.cpp` | `spacingVerticalGuides` / `spacingHorizontalGuides` をローカル未定義として参照 | `cache.` 経由のローカル束縛 2 行を追加 |
| `ArtifactViewMenu.cpp` | `Impl::Impl` の引数 `menu` を lambda 内で参照（スコープ外） | lambda 内の 2 箇所をメンバ `menu_` に変更 |
| `ArtifactCompositionRenderControllerViewportSettings.cpp` | `double` から `float` への縮小変換エラー | 明示 `static_cast<float>` を追加 |
| `ArtifactCompositionRenderControllerFrameExecution.cpp` | `Impl::renderOneFrameImpl` 内で `impl_->lastGiFrame_` を参照 | `this` 直参照へ変更 |

## 6. 制約と未実施事項

- **ビルド／テストは実施済み**（利用者承認のもと）。結果は第 4 節を参照。
- **UI 露出** — Property Editor はグループ通用的描画のため追加 UI 作業は無い。
  タイムライン左ペインには `Transform` のみを出す既存ルール（`AGENTS.md`）に従い、
  `Celestial Orbit` は Inspector のみに表示される（Motion と同扱い）。
  Inspector への露出は `presentationAllowsGroup()` の共通許可で実現している。
- **翻訳** — Inspector の見出しと14項目の表示ラベルを ja / en / zh / zh-TW に追加した。ツールチップと補助説明は既存の英語表記。
- **runtime 受入** — 実機での軌道動作確認（3D Viewport での見え方、親レイヤーとの
  合成、Software render 経路との一致）は未実施。
- **Motion Path オーバーレイとの整合** — `getGlobalTransformAt()` は Motion Path
  オーバーレイから 300 回の反復で呼ばれる。既存の `motionPathCache_` は
  (layerId, frame, overlaySerial) をキーにするため、Orbit パラメータを変更した
  だけではキャッシュが失效せず、軌跡が更新されない可能性がある。Orbit 有効時の
  キャッシュキー拡張は未実装。
- **`StarfieldGenerator` の接続** — 本件とは独立。`ArtifactCore/src/Generate/StarfieldGenerator.cpp`
  は既に軌道モデル（`PlanetData` の orbital パラメータ列）を持つが、Artifact アプリから
  未参照で、CPU float4 ラスタ＋`std::vector`/`std::unique_ptr` 実装のため
  独自コンテナ優先・PImpl 規約に不適合。再利用する場合は Core 側書き直しが前提。
  本件の `evaluateCelestialOrbit` はその軌道モデルと同じ軌道要素の並びを持つため
  接続可能だが、現時点で接続はしていない。

## 7. 受け入れ基準

- [x] `ArtifactCoreTransformHelperContractTest` が通る（軌道力学 8 ケース追加、14/14 PASSED）
- [x] Core / Artifact がコンパイルできる（`bin/Debug/Artifact.exe` 生成）
- [ ] Inspector で `Celestial Orbit` グループが出る（`presentationAllowsGroup()` の共通許可は実装済み。実機表示は未確認）
- [ ] `orbit.enabled` を有効化し、3D Viewport でレイヤー公転する（runtime 未確認）
- [x] 離心率 0.6 で楕円になり、近日点で速い（契約テストで確認）
- [x] 傾斜 45 度で軌道面が傾く（契約テストで確認）
- [x] 軌道半径のキーフレーム補間をレイヤーの変換結果で確認（保存・再読込テスト）
- [x] 保存／再読込で軌道設定と半径カーブが復元されることを確認（保存・再読込テスト）
- [x] Undo/Redo で軌道の有効状態が戻ることを確認（保存・再読込テスト）
