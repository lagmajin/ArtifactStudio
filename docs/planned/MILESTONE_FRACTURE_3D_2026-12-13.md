# マイルストーン: 3D破砕 (Voronoi Fracture → Jolt Convex Hull Shards)

**最終更新:** 2026-12-13

**ステータス:** In Progress（ラボ試行ゲート基準1–6完了。Core昇格は別途ビルド許可待ち）

## 目的

3Dモデルレイヤーを凸破片へ分割し、Jolt剛体として落下・衝突させる「3D破砕」を提供する。既存の2D破砕（`Physics.Fracture` のポリゴン切断／Voronoi、`ArtifactCore/include/Physics/FractureEngine.ixx`）には3D版が無く、本マイルストーンの新規スコープとする。

## 現在の土台

- `Physics.RigidBody3D`（Jolt v5.7.0、MIT）は Box/Sphere プロキシ、material/damping/CCD/collision filter/sensor を持ち、`experiments/Physics3DLab/` に採用ゲート実績がある。ConvexHull 形状は未使用。
- 2D側は接触駆動破砕（接触速度→破砕形状・破片初速・粒子位置）が Composition に配線済みであり、3D版の入力パターンとして流用できる。
- ラボに clean-room 生成器 `experiments/Physics3DLab/src/Fracture3DGenerator.hpp` を実装した（ドナーコードなし）:
  - 決定的な jittered-grid シード点（SplitMix64、プラットフォーム非依存の整数演算のみ）
  - セル = 箱多面体 ∩ 近傍シード（既定32最近傍）との垂直二等分半空間。各頂点は平面三つ組の交点から列挙し、全平面で検証する
  - セル体積は平面別凸面への発散定理和。生成器は体積保存（2%以内）と破片脱落ゼロをラボ側不変条件として検証する

## 非交渉の契約（採用ゲート準拠）

1. ゲート基準1–6（`docs/technical/PHYSICS_3D_RND_ADOPTION_GATE.md`）通過までは `experiments/Physics3DLab/` 内の試行のみとし、`ArtifactCore` / `Artifact` への本配線は行わない。
2. authoritative な状態は Core の物理ワールドが所有する。ドナー（Jolt）型は実装単位内に閉じ、公開APIは値型スナップショットで交換する。
3. 固定ステップで進め、フレーム→シミュレーション時刻写像は既存3D剛体の契約（composition frame 単位、2 collision steps基本）に従う。
4. 破片数は既存の `Physics3DWorld` 上限（256 body）に含め、上限超過時は明示的に拒否する。ホットパスでの確保は既存の bounded 方針を維持する。
5. 新規シグナル／スロット、グローバルイベント配線は導入しない。接触駆動破砕は既存の polling 式 contact snapshot を消費する。

## ゲート進捗

| 基準 | 内容 | 状態 |
|---|---|---|
| 1 | 同一シード5回反復の決定的一致 | ✅ 完了（276 trials、全54設定＋stressで5回ハッシュ一致） |
| 2 | 3シナリオ（基本自由運動／接触／ストレス） | ✅ 完了（`fracture_drop`自由落下・堆積、`fracture_burst`放射飛散・接触堆積、stress 125片） |
| 3 | 固定刻み3設定 × solver quality 3設定の sweep | ✅ 完了（30/1・60/2・120/4 × low/default/high。default比の最大位置誤差はlow 1.63 m / high 0.071 m） |
| 4 | 3サイズ＋再生成サイクル、メモリ境界 | ✅ 完了（8/27/64/125片、64片5サイクルlifecycleでリークなし、体積相対誤差最大0.0） |
| 5 | headless capture（fixture対応） | ✅ 完了（3ケースを目視確認。破綻なし。詳細は下記checkpoint） |
| 6 | 統合レビュー（所有権・時刻写像・snapshot境界・割当て・D3D12/Vulkan・ライセンス・最小スライス） | ✅ ドラフト完了（下記）。未解決の正確性ブロッカーなし |
| 7 | 検証完了before adopted | ラボ側完了（CTest 18/18通過）。Core/App昇格後のapp検証は未実施（adoptedとは標記しない） |

### ゲート実行checkpoint — 2026-12-13

- Toolchain: CMake 4.4.4、Ninja Debug、custom Clang 24 SLOC（`V:/clang-sloc/build/bin/clang-cl.exe`）、Jolt v5.7.0。standalone tree `out/standalone-build/x64-Debug-Agent-Clang24SLOC/Physics3DLab`（既存キャッシュのsource/generator/compiler一致を確認して再configure）。
- CTest: 18/18通過（既存15件＋`FractureDrop` / `FractureBurst` / `FractureStress`）。
- Matrix: `run_fracture_trials.py` 実行run `fracture_20261213T004241Z`、276 trials。全設定で5回反復のCSV SHA-256が一致し、脱落破片ゼロ、体積相対誤差最大0.0（1 m³箱に対して生成体積合計が一致）、64片lifecycle 5サイクルでJolt割当てがベースラインへ戻った。証迹は `experiments/Physics3DLab/captures/fracture_20261213T004241Z/trial_results.json` とmanifestの`fracture_trial`節に記録。
- Capture目視: drop 27片は床上に堆積、burst 27片は放射状に飛散して床に堆積、stress 125片も有界な堆積。tunneling・drift・破損形状は見られない（射影の奥行きオフセットによる見かけの重なりは物理Y判定で正常を確認済み）。Artifactレンダラcaptureではない。
- 実装上の発見: `ConvexHullShape` はランナーTUの `dynamic_cast<ConvexShape*>`（`addBody`経路）で「Access violation - no RTTI data!」となった。densityを `ConvexShapeSettings::mDensity` 経由で設定し、body生成を直接行う形へ変更して回避した。Core昇格時も同方針とし、生成器側でRTTI依存を増やさない。

## 統合レビュー（ドラフト）

- **所有権:** 生成器は Core の純粋値変換（箱＋シード→凸セル列）として `Physics.Fracture3D` モジュールへ昇格する。剛体生成は `Physics3DWorld` に `addDynamicConvexHull` 相当を追加し、Jolt `ConvexHullShapeSettings` は実装単位内に閉じる。ドナーは Jolt v5.7.0（MIT、既存通知に含まれる）。生成器自体は clean-room 実装でドナーコードを含まない。
- **時刻写像:** 破砕イベントは composition frame の固定ステップで一度だけ適用する（2D接触駆動破砕と同じ）。破片の初速は親body速度＋（burst時はセル中心方向の決定的な放射速度）。
- **snapshot/render境界:** 破片は合成LayerIDを持つbodyとして既存の snapshot 機構に乗せる。ただし「元の3Dモデルを破片メッシュへ置換描画する」経路は本スライス外であり、別途設計する。最初の一歩は Core API＋契約テスト＋ラボ証迹までとし、描画置換は次のマイルストーンに分ける。
- **割当て/スレッド:** 生成はコールドパス（接触イベント時の一回限り）。ホットステップでの確保増は形状生成時のみに限定し、既存の per-world 16 MiB temp allocator 方針を変えない。
- **D3D12/Vulkan:** CPUシミュレーションのみ。描画は既存transform同期に乗るため backend 非依存。

## 次の確認

1. Core昇格（生成器モジュール＋convex body API＋`ArtifactCorePhysics3DContractTest` 拡張）のビルド・テスト許可を得て、AGENTS.md例外範囲で最小スライスを実装する。`ArtifactWidgets` / `libs/*` / `third_party/*` の編集は引き続き対象外。
2. Artifact側の描画置換（元モデル非表示＋破片メッシュ生成）は、Core昇格後の別スライスとして設計レビューを行う。
3. 基準7（adopted標記の条件）: 昇格後のCore契約テスト通過に加え、既存offscreen経路でのheadless capture確認までを完了条件とする。
