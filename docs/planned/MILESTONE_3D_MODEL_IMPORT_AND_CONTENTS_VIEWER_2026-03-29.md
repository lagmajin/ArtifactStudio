# マイルストーン: 3D Model Import and Contents Viewer Integration

**ステータス:** In Progress

> 2026-03-29 作成

**最終更新:** 2026-08-21

**進捗状態:** Phase 1〜4 は実装済み、Phase 5 は拡張余地と runtime 検証が残る。

### 実装状況（2026-08-15 確認）

`MeshImporter` の backend／エラー状態、`Artifact3DModelViewer` の OBJ／FBX／glTF 系読み込み、mesh metadata・表示モード・Reset View・Orbit 操作、Contents Viewer／Project View の Preview 導線を確認した。FBX／glTF／GLBについてはskin cluster、最大8 influence、CPU LBS/Rigid/Dual Quaternion/Blended DQ、LinearBlendの4 influence Diligent GPU、追加influence・非LBS・128本超過時のCPU fallback、animation clip再生、単純blend shapeのProperty Editor編集・JSON復元・timed reload時のweight保持まで実装済み。残課題は対応形式ごとの実機確認、複雑なdeformer挙動、compare／annotation、diagnostic 連携。

現行コードでは、3D model viewer だけでなく、Model3D レイヤーへの import material 情報、Material の JSON 復元、Contents Viewer の recent／compare 用設定、Point Tracker／3D viewer の診断情報も確認できる。一方、対応形式ごとの実ファイル成功・失敗表示、compare／annotation の 3D 専用 UX、import diagnostic の一貫した受入れはコード検索だけでは証明できない。

## 目的

`ArtifactCore` の 3D モデル読み込み経路を整え、`Contents Viewer` で `OBJ` / `FBX` を確実に確認できる状態へ持っていく。

このマイルストーンは、既存の `MeshImporter` と `Artifact3DModelViewer` を前提にして、`ufbx` / `tinyobjloader` の使い分けと viewer 側の導線を整理する。

---

## 背景

すでに基盤はある。

- `FileTypeDetector` は `obj` / `fbx` / `gltf` / `glb` を `Model3D` として認識する
- `MeshImporter` は `ufbx` を使って `obj` / `fbx` を読める
- `Artifact3DModelViewer` は Diligent ベースで表示できる
- `ArtifactContentsViewer` は `Model3D` を `Artifact3DModelViewer` に渡せる

ただし、実運用の確認導線としてはまだ薄い。

- `OBJ` / `FBX` の読み込み失敗理由が見えにくい
- `tinyobjloader` のような補助 importer を入れる余地が未整理
- viewer 側の metadata と model state がレビュー向きに十分ではない
- 今の model review は「開ける」より先の確認導線が弱い

---

## 方針

### 原則

1. `ufbx` を本線にする
2. `tinyobjloader` は OBJ の補助 fallback として扱う
3. `Contents Viewer` は編集ではなく inspection に徹する
4. 3D モデルの状態は viewer header で分かるようにする
5. Project / Asset から自然に開けるようにする

### 対象

- `.obj`
- `.fbx`
- 将来の `.gltf` / `.glb`

---

## Phase 1: Importer Hardening

### 目的

3D モデル読み込みの入口を安定化する。

### 作業項目

- `MeshImporter` のエラー表示を整理する
- `ufbx` の読み込み失敗理由を UI 側に渡せるようにする
- OBJ のみ `tinyobjloader` fallback を検討する
- `gltf` / `glb` の未対応理由を明示する

### 完了条件

- `OBJ` / `FBX` の読み込み失敗が説明できる
- OBJ fallback の要否を実装側で決められる

---

## Phase 2: Contents Viewer Hookup

### 目的

`Contents Viewer` から 3D モデルを自然に開けるようにする。

### 作業項目

- `FileType::Model3D` を `Artifact3DModelViewer` に渡す経路を確認する
- 3D モデル時の header と state 表示を整理する
- `reset view` の導線を model viewer 側で分かりやすくする

### 完了条件

- `Contents Viewer` で `OBJ` / `FBX` を開ける
- 何を読み込んだかが viewer で分かる

---

## Phase 3: View Mode Polish

### 目的

3D モデルの見え方を review 向けに整える。

### 作業項目

- `Wireframe`
- `Solid`
- `Solid + Wire`
- 背景色 / zoom / camera の state 表示

### 完了条件

- モデルの見え方を切り替えられる
- 現在の表示モードが分かる

---

## Phase 4: Review Navigation

### 目的

Project / Asset から 3D review までの導線を短くする。

### 作業項目

- Project View から open
- Asset Browser から open
- current selection と viewer を同期
- review 後に戻りやすくする

### 完了条件

- 素材選択から 3D review までが迷わない
- project / asset の両方から同じ viewer を開ける

---

## Phase 5: Future Extensibility

### 目的

将来の拡張を入れやすくする。

### 作業項目

- `gltf` / `glb` 追加の入口整理
- compare / annotation 方向の余地を残す
- import status を diagnostic とつなぐ

### 完了条件

- importer と viewer の責務が分離されている

---

## 連携先

- `ArtifactCore/src/Geometry/MeshImporter.cpp`
- `ArtifactCore/src/File/FileTypeDetector.cpp`
- `Artifact/src/Widgets/Viewer/ArtifactContentsViewer.cpp`
- `Artifact/src/Widgets/Render/Artifact3DModelViewer.cpp`
- `Artifact/src/AppMain.cpp`

---

## Recommended Order

1. Phase 1
2. Phase 2
3. Phase 3
4. Phase 4
5. Phase 5

## Current Status

- `MeshImporter` は `ufbx` 本線 + OBJ fallback まで入っている
- `Contents Viewer` 側は `Model3D` を `Artifact3DModelViewer` に渡せる
- Project View / Asset Browser からの open は既存の Contents Viewer 経路でそのまま使える
- Asset Browser には `Preview in Contents Viewer` の明示操作を足した
- Project View の footage context menu からも preview を開ける
- Project View の `Open` も footage では preview と同じ導線に揃えた
- Project View の selection summary に preview の案内を足した
- 3D モデル表示時に、preview 用の状態表示と mesh stats を出しやすくする初期整備を進めた
- Contents Viewer の 3D Source 表示は solid preview 寄りにして、開いた瞬間の見え方を軽くした
- viewer の mode 変更を外へ通知して、header / chip の表示が追従しやすいようにした
- preview 失敗時は `Preview unavailable` と backend / error を見せられるようにした
- Contents Viewer の 3D preview は `Reset 3D` ボタンと `Ctrl+0` で戻しやすくした
- 3D status は camera / bounds の細部を削って短くした
- glTF / glb は ufbx 経由で読む前提だと分かるようにした
- 次の焦点は、model review の導線をもう少し軽くすることと、`gltf` / `glb` の扱いを明確化すること

### Static audit follow-up (2026-07-25)

- `MeshImporter` has an explicit ufbx main path, OBJ-only tinyobjloader fallback, backend labels, and failure/empty-mesh reasons. The viewer exposes the selected backend, including `glTF via ufbx`.
- `ArtifactContentsViewer` routes `Model3D` to `Artifact3DModelViewer`, displays backend/status and mesh preview state, supports Solid/Wireframe/Solid+Wire, and provides `Reset 3D` plus the keyboard reset path.
- The source confirms the existing Project/Asset-to-Contents Viewer integration described above. Phase 5 compare/annotation and diagnostic integration remain future work, while glTF/GLB breadth and actual file coverage remain runtime-verification items.
- No build or runtime execution was performed under the repository policy.

### Next Execution Slice

Phase 1 を先に締めるなら、次の順で進める。

1. `MeshImporter` の失敗理由を、UI へ渡せる単一のエラー表現にまとめる
2. `OBJ` の fallback を使ったかどうかを区別できるようにする
3. `gltf` / `glb` の未対応または ufbx 前提を明示する
4. viewer header では短い状態文、詳細は diagnostics 側に逃がす
5. `Model3D` の open 成功時も backend 情報を残し、後から追跡できるようにする

#### Phase 1 完了条件

- `OBJ` / `FBX` の読み込み失敗理由が viewer から追える
- OBJ fallback の採用可否を実装側で判断しやすい
- `Contents Viewer` の phase 2 へ入る前提が整う
- header と diagnostics の責務が分かれている
- 成功 / 失敗の両方で importer path を追える

#### Phase 2 前提

- `FileType::Model3D` の open flow 自体は既にある
- したがって phase 2 は、open そのものより header / state / reset view の軽量化に寄せる

## Update 2026-08-15

現行コードと直近の監査内容を反映した。`MeshImporter` は ufbx 本線に加えて OBJ 限定の tinyobjloader fallback、backend 名、空メッシュ／読み込み失敗理由を持つ。`ArtifactContentsViewer` は `Model3D` を `Artifact3DModelViewer` へ渡し、Solid／Wireframe／Solid+Wire、mesh 状態、backend 表示、Reset 3D とキーボードリセットを提供する。Project View／Asset Browser から Contents Viewer へ開く導線も確認済み。

一方、対応形式ごとの実ファイル受入、glTF／GLB の対応範囲、compare／annotation の3D専用UI、import diagnostic の一貫した連携は未検証または未実装。Phase 1〜4 は静的実装済み、Phase 5 と runtime 検証は pending とする。
- review 導線は phase 1 の失敗理由整備が終わってから詰める
- preview in Contents Viewer の導線は phase 1 が固まってから細かくする

### Phase 2A の着手点

1. header には短い状態文だけを出し、詳細は diagnostics 側へ逃がす
2. successful open 時にも backend / source path / mode を追えるようにする
3. `Reset 3D` と `Ctrl+0` の役割を model viewer 内で固定する
4. 3D preview の solid preview 寄り表示を維持する

### Phase 2 完了条件

- 何を読み込んだかが viewer で分かる
- 成功 / 失敗の両方で importer path を追える
- reset view の導線が短い

### Phase 4 への前提

- review 導線は header / state が安定してから詰める
- project / asset からの open flow は phase 2 で崩さない
