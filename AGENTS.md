# AGENTS

**最終更新:** 2026-12-09

### Windows UI 操作の既定禁止

Windows のデスクトップ／GUI 操作は原則行わない。Computer Use 等による Windows アプリの起動・操作、マウス／キーボード入力、ダイアログ操作、画面キャプチャ、Windows 設定変更を含む。必要な場合は、対象アプリと操作範囲をユーザーが明示的に依頼した場合に限り、その範囲内で行う。既存のビルド・テスト実行に関する個別制限や、アプリ／外部サービス上で別途確認が必要な操作も引き続き適用する。

### Artifact の新規 UI 評価時のイベント配線

Artifact の既存画面や新規評価用 UI を実行・観察するとき、画面操作や評価ハーネスからアプリ内部へ到達するためのシグナル＆スロット接続、イベントバス、ReactiveEvents、その他のイベント配線を新たに追加しない。評価は既存の公開 API、既存のテスト／オフスクリーン経路、または接続を伴わない観察・設計に限定する。既存の配線変更が必要なら、その変更範囲を先に設計レビューする。

### 画像エフェクト R&D の評価（必須）

画像エフェクトの R&D は [`docs/technical/IMAGE_EFFECT_RND_EVALUATION_RULES.md`](docs/technical/IMAGE_EFFECT_RND_EVALUATION_RULES.md) に従い、開始前に画像評価計画を定める。進行中の案件も不足を未実施として記録し、完了判定までに評価する。

### Composition Viewport 採用モックの参照範囲（2026-09-08・必須）

`docs/design/composition-viewport/composition-viewport-dcc-concept-2026-09-08.png` は **VP 周辺 UI のみ採用**。参照可能なのは描画領域外のタブ、上部ツールバー、下部の表示／再生コントロール、ステータス行の配置・密度・配色である。キャンバス内の絵・文字・背景・構図、選択枠、ハンドル、アンカー、変換軸、ギズモ、セーフガイド、HUD／方向表示は **参照・再現・変更の根拠にしてはならない**。既存の承認済みギズモ仕様、描画・入力・レンダリング経路を維持する。採用画像を理由に新機能・ショートカット・ビュー構造を追加変更しない。対象外の変更はユーザーの別途明示要求が必要。詳細は `docs/design/composition-viewport/README.md` を必ず読み、その採用範囲を画像および生成プロンプトより優先する。

## 🚫 CRITICAL: Parent-Child Repository Git Workflow

### Git 操作ツールの方針

- Git の状態確認・差分確認・ブランチ操作・コミット・push には通常の `git` CLI を使う。GitButler CLI（`but`）は使用しない。
- GitButler の初期化（`but setup`）や GitButler 管理下への切り替えも行わない。
- 以下の親子リポジトリ手順と Golden Rules を、利用する Git CLI のコマンドで実行する。

This project uses a **parent-child submodule structure**:
- **Parent**: `ArtifactStudio` (main branch)
- **Children**: `Artifact`, `ArtifactCore`, `ArtifactWidgets` (all main branch)

If you are already working on a development branch, prefer keeping **parent and children aligned on the same development branch name** and push that branch as-is instead of pushing to `origin/main`.

When working on a date-stamped development branch (for example, `codex/YYYY-MM-DD-dev`), keep the parent and every in-scope project module on that exact branch throughout the work. Commit and push each changed child to the same development branch first, update the parent gitlinks, then commit and push the parent to that same development branch. Do not redirect any part of that workflow to `main`.

**Before any commit/push operation**, read and follow: [`.github/GIT_WORKFLOW_PARENT_CHILD.md`](.github/GIT_WORKFLOW_PARENT_CHILD.md)

### Golden Rules (MUST FOLLOW)
0. **`main` への force push は親・子を問わず禁止**。`main` は fast-forward push のみ許可し、force push が必要と表示された場合は実行せず停止して原因を確認する。この禁止は `main` のみに適用し、他ブランチには適用しない。
1. **Always commit child repos first**, then push
2. **NEVER push parent without updating child gitlinks** with `git add Artifact ArtifactCore ArtifactWidgets`
3. **Child push → Parent gitlink update → Parent push** (this order is mandatory)
4. **Check before every push**:
   ```bash
   git status -s                    # Confirm which repos modified
   git branch --show-current        # Confirm current branch
   git -C Artifact branch --show-current
   git -C ArtifactCore branch --show-current
   git -C ArtifactWidgets branch --show-current
   git -C Artifact push origin <current-branch>
   git -C ArtifactCore push origin <current-branch>
   git -C ArtifactWidgets push origin <current-branch>
   git add Artifact ArtifactCore ArtifactWidgets
   git commit -m "Bump_[RepoName]_to_[description]"
   git push origin <current-branch>
   git log --oneline origin/<current-branch> -1  # Verify success
   ```

5. **Never edit child repos unless explicitly requested by user**
6. **Physics 3D R&D exception:** When a user explicitly requests a 3D physics R&D effort, completing adoption-gate criteria 1–6 for a precisely documented slice grants scoped permission to implement that slice in `ArtifactCore` and `Artifact`, without asking again for permission to edit those two child repositories. Keep trial-only implementation in `experiments/Physics3DLab/` until that gate passes. Complete criterion 7, including any required headless Artifact runtime/capture check, before marking the slice adopted or production-verified. This exception does not authorize edits to `ArtifactWidgets`, `libs/*`, `third_party/*`, or other child repositories, and does not authorize commit/push.

### GitHub 主運用と GitLab バックアップ

- 通常のコミット／プッシュ先は GitHub の `origin` とする。現在の開発ブランチを使い、`main` へ切り替えない。
- GitLab の `gitlab` remote はバックアップ用とする。GitHub へのプッシュごとに毎回二重プッシュせず、まとまった機能・作業マイルストーンの完了時、またはユーザーから依頼された時に更新する。
- GitLab のバックアップも親子で同じブランチ名を使う。バックアップ時は、親が参照する子のコミットが GitLab 側で取得可能になるよう、必要な子リポジトリを先にプッシュし、親の gitlink を確認してから親をプッシュする。
- push コマンドでは宛先を `origin` または `gitlab` と明示し、GitHub を通常運用、GitLab を低頻度のバックアップとして扱う。ユーザーが宛先や頻度を指定した場合はその指示を優先する。

---

AI が UI 名称やウィジェット責務で迷ったら、まず [docs/WIDGET_MAP.md](docs/WIDGET_MAP.md) を参照してください。

### ドキュメント検索

全ドキュメントのインベントリは `docs/INDEX_GENERATED.md` で管理されている。

新しい作業を始める前にこのファイルを参照し、既存の関連文書を確認すること。
特に `docs/analysis/` には最新のギャップ分析が、`docs/done/` には完了マイルストーンが、
`docs/planned/` には計画中のマイルストーンが格納されている。

文書ライフサイクルルールは `docs/DOC_LIFECYCLE.md` を参照すること。

### 生成物・評価証跡の Git 追跡

- ルートの `/captures/`、`/output/`、`/temp/` と GPU driver cache、IDE のローカル設定は再生成可能な作業出力として Git に追加しない。対応する `.gitignore` の規則を維持する。
- ビルド・shader compile の中間物（`.obj` / `.ifc` / `.pdb` / `.dxil` / `.spv` / `.log` 等）、一時画像・配列（`.pfm` / `.npy` 等）、キャッシュ、scratch output は commit 対象外とする。
- R&D の再現に必要な入力 fixture、評価計画、スクリプト、manifest は各 `experiments/<Lab>/` 配下へ置く。capture ディレクトリ内の生成画像・配列は `.gitignore` で既定除外し、手動で選んだ最終証跡だけ対象、条件、取得日、出所、hash を manifest に記録したうえで個別に `git add -f` する。大きな一時 fixture や全 sweep 出力は追加しない。
- ignore 対象でも、ユーザーが明示した再配布・提出要件がある個別成果物は例外として内容と再生成性を確認し、`git add -f <path>` でそのファイルだけ追跡する。ディレクトリ全体を force-add しない。
- blind review の割当て鍵（`*blind*key*.json`）は独立レビュー完了まで Git に追加しない。公開 manifest には hash と保管条件だけを記録する。
- push 前に `git status --short` と `git diff --cached --stat` を見て、ローカル設定・cache・生成物が stage されていないことを確認する。

### ドキュメント更新日の記録

`docs/` 配下の文書を新規作成または内容更新した場合は、文書冒頭に
`**最終更新:** YYYY-MM-DD` を記載・更新すること。既存文書に更新日欄がない場合は、今回の変更時に追加する。
ファイル名に日付が含まれていても、最終更新日の代わりにはしない。自動生成ファイルは生成日時の記載を優先し、手動で更新日を追記しない。
変更した文書だけを確認する場合は、`python tools/docs/audit_document_dates.py docs --file <path>` を使う。



特にタイムライン周辺は、UI 上の呼び方とコード上のクラス名がずれやすいので、名称確認を先に行うこと。

制作パス系の実装マイルストーンは [Artifact/docs/MILESTONE_M11_SOFTWARE_RENDER_PIPELINE_2026-03-11.md](Artifact/docs/MILESTONE_M11_SOFTWARE_RENDER_PIPELINE_2026-03-11.md) を参照してください。

分野別の小さめなバックログは [docs/planned/MILESTONES_BACKLOG.md](docs/planned/MILESTONES_BACKLOG.md) を参照してください。

Project View 専用の実装段階は [Artifact/docs/MILESTONE_PROJECT_VIEW_2026-03-12.md](Artifact/docs/MILESTONE_PROJECT_VIEW_2026-03-12.md) を参照してください。

Asset 系の統合段階は [Artifact/docs/MILESTONE_ASSET_SYSTEM_2026-03-12.md](Artifact/docs/MILESTONE_ASSET_SYSTEM_2026-03-12.md) を参照してください。

`ArtifactIRenderer` の整理段階は [Artifact/docs/MILESTONE_ARTIFACT_IRENDER_2026-03-12.md](Artifact/docs/MILESTONE_ARTIFACT_IRENDER_2026-03-12.md) を参照してください。

`DiligentEngine` / DX12 周辺は、AI にとって読み違えやすいシビアなコードとして扱ってください。

特に `D3D12` / `Diligent` backend / render path の低レベル実装を変更する場合は、推測で広く触らず、関連箇所を十分に読んで変更範囲を最小化すること。

挙動が断定できない場合は、先に現状の責務と依存関係を確認してから編集すること。

`libs/DiligentEngine` の fork / gitlink 更新は、親から見ると依存グラフ全体の再スキャン要因になるため、`ArtifactCore` / `Artifact` の module 収集漏れと同一視しないこと。
再ビルドが広がった場合は、まず `Diligent` 側の更新か、アプリ側の `FILE_SET CXX_MODULES` / `GLOB` / import 漏れかを分けて切り分けること。

`ArtifactCore` 専用のバックログは [ArtifactCore/docs/MILESTONES_CORE_BACKLOG.md](ArtifactCore/docs/MILESTONES_CORE_BACKLOG.md) を参照してください。

Text 系の Core 整備段階は [ArtifactCore/docs/MILESTONE_TEXT_SYSTEM_2026-03-12.md](ArtifactCore/docs/MILESTONE_TEXT_SYSTEM_2026-03-12.md) を参照してください。

Property 系 UI の残骸と再整理方針は [Artifact/docs/PROPERTY_EDITOR_AUDIT_2026-03-11.md](Artifact/docs/PROPERTY_EDITOR_AUDIT_2026-03-11.md) を参照してください。

ArtifactPropertyWidget の通常のレイヤープロパティ表示では、レイヤー固有の主要編集項目を優先し、Components / Collision / Layout / Cloner / Crowd / Particle Emitter / Fluid などレイヤーコンポーネント由来のグループを getLayerPropertyGroups() からそのまま露出させないこと。コンポーネント設定は既存の Components 専用面を正規の編集導線とする。

コンポーネント由来のプロパティを通常の Property Widget に表示する場合は、ユーザーの明示要求または設計レビューを必須とし、レイヤー固有の主要項目より低い表示優先度・下位セクションに置くこと。Text Animator のようなレイヤー固有の動的グループはプロパティパスで識別し、表示名の偶然一致だけで Components / Cloner などの専用 UI として扱わないこと。

QtCSS / `setStyleSheet()` は絶対に新規追加しないこと。見た目の調整は `QPalette`、owner-draw、`QProxyStyle`、既存の theme token で解決し、QtCSS は移行不能な例外に限って使う（例外は設計レビュー必須）。

`QColorDialog` の新規使用は禁止。色選択 UI は `FloatColorPicker` または既存の承認済みカラー picker を使い、既存箇所を変更する場合も `QColorDialog` を増やさず統一を優先すること。

新規のシグナル＆スロット接続は絶対禁止。特にグローバルなシグナルや中央集権的なイベント配線を導入しないこと。新しい公開シグナル／スロットが本当に必要な場合は設計レビューを経て、既存のイベント経路やサービスを再利用する方針とする。

`QImage` の新規採用は原則禁止。描画・合成・転送の本流では使わず、ホットパスでは `ImageF32x4_RGBA` などの GPU/バッファ寄り表現を優先すること。既存の `QImage` は入出力、互換フォールバック、Qt API との境界に限って維持し、そこ以外では増やさないこと。
変換は暗黙にしない。`QImage` 化、CPU ダウンロード、GPU アップロードは必ず明示関数を通し、API 境界で自動変換しないこと。
`QPainter` / Qt の `CompositionMode` を使った新規の描画・合成実装は禁止。レイヤー合成、ブレンドモード、マスク合成、フォールバック合成を Qt 合成に逃がさず、既存の GPU パイプラインか `ImageF32x4_RGBA` / 専用 CPU 合成処理で実装すること。既存の Qt 合成コードを触る場合も、増やさず縮小・撤去の方向を優先すること。

### レンダリング／ホットパスのアロケーション規則

詳細な禁止事項、bounded backpressure、例外条件、GPU readback、レビュー項目は [`docs/technical/HOT_PATH_RULES.md`](docs/technical/HOT_PATH_RULES.md) を必ず参照する。

レンダリング、合成、フレーム更新、入力処理、GPU コマンド構築などの時間制約が厳しいホットパスでは、**重い非ゼロアロケーションを発生させない**設計を原則とする。特にフレームごとの大容量確保、頻繁な再確保、深いコピー、所有権移動を伴う確保、ロックを伴う汎用アロケータ呼び出し、GPU texture／staging resource の再生成、大容量 readback、画像形式変換、プレビュー画像の再生成を避けること。新規のクラス／構造体は、可能な限り値型・固定容量・呼び出し側から渡す作業領域・事前確保済みのプール／アリーナを使い、`new` / `delete`、暗黙のコンテナ拡張、コピーによる一時確保、文字列の再構築、Qt／標準ライブラリの隠れたヒープ確保をホットパスへ持ち込まないこと。診断ログも同じ規則の対象とし、無効なログのために `QString::arg()`、文字列連結、ストリーム整形、JSON 化を先に実行しないこと。詳細なフレームログは category／明示フラグで遅延評価し、ファイル flush は失敗・終了・チェックポイントなどの境界にまとめること。

フレーム外の初期化、リサイズ、キャッシュ構築、シーン変更などのコールドパスで必要な確保は許容するが、ホットパスとの境界を明確にし、容量不足時の再確保や所有権移動がフレーム中に発生しないことを確認する。小さく bounded で影響が明確な確保まで一律禁止はしないが、例外的なアロケーションは理由、発生箇所、頻度、代替できない理由をコードレビューおよび最終報告に記載する。性能を推測で判断せず、可能ならアロケーション計測・プロファイリングで影響を検証すること。

### 起動設定（ArtifactStartup.json）

アプリ全体で共有する開発用スイッチは、実行時環境変数 `ARTIFACT_*` に加えて exe と同階層の `ArtifactStartup.json` から指定できるようにする。仕様・キー命名・優先順位・移行対象は [`docs/technical/STARTUP_FLAGS_CONTRACT_2026-09-29.md`](docs/technical/STARTUP_FLAGS_CONTRACT_2026-09-29.md) に固定済みであり、同僚の仕様を参照すること。

要点は次のとおりである。

- 読み込みは **起動時 1 回だけ**。ファイル監視・再読み込みは実装しない。値を反映するには再起動が必要。
- 優先順位は **JSON > 環境変数 > 既定値**。両方に同じキーがあれば JSON が勝ち、`[StartupFlags]` 警告を 1 回出す。
- キーは `Group/Name` 形式。JSON 側のネストは `/` に平坦化される。`_` 始まりはドキュメント用として無視する。
- 既存 `settings.cbor`（ユーザー設定）とは別系統であり、本仕組みでユーザー設定の保存先を変更しない。
- **ホットパスで設定値を毎フレーム読み直さないこと。** 起動時に確定した値を呼び出し側が保持する。診断ログはフラグ有効時のみ・遅延評価とする。
- CMake の `target_compile_definitions`（`ARTIFACT_HAS_*` / `ARTIFACT_WITH_*` / `ARTIFACT_BUILD_*` 等）は本仕組みの対象外。ビルド時マクロと起動時フラグを混同しないこと。

### AI がはまりやすい箇所の簡易チェック
- Qt 型は「他のヘッダに入っていそう」でも、使うファイル側で直接 `#include` する。
- モジュールの `.ixx` と `.cppm` は責務を分ける。公開宣言は自己完結、実装は実装ファイルに閉じる。
- `W_OBJECT` を追加・変更したら、対応する `W_OBJECT_IMPL(...)` と `W_SIGNAL(...)` の整合を必ず確認する。
- リンクエラーは「宣言だけ増えて実装がない」「実装はあるがビルド対象外」「wobject 実体不足」の順で疑う。
- `QApplication`、`QRegularExpression`、`QPainterPath`、`QMetaObject` 系は特に include 漏れを疑う。

### 独自コンテナ優先（2026-09-24 更新）

ArtifactStudio 全体、特に ArtifactCore / Artifact の新規コレクション実装・メンバー・API では、まず `NamedVector`、`ArtifactArray`、`HashMap`、`ArtifactSet`、`ArtifactQueue` など既存の自作独自コンテナを利用できるか確認し、可能な限り優先して使用する。`std::vector` / `std::unordered_map` / `std::set` など標準コンテナの新規採用も原則として避け、独自コンテナに必要な API がなく、追加しても責務・ABI・モジュール境界を不必要に広げない場合に限って採用する。既存の標準コンテナは互換性を確認せず機械的に置き換えない。ローカル一時値でも、既存コードの監視・診断・命名・所有権の意味を失わせないか確認し、標準コンテナを新規採用または変更する場合は理由を最終報告に記載する。

module purview（`module X;` の後）に `#include` を絶対に追加しないこと。`#include` はグローバルモジュールフラグメント（`module;` と `module X;` の間）にのみ置く。誤って purview 側に置くと、MSVC が TBB / CRT ヘッダのパースに失敗し、`profiling.h` の構文エラーや `iosfwd` の再定義エラーを引き起こす。やむを得ず purview に include が必要な場合は `import <header>;` 形式を用いる。

C++20 modules の再発防止ルール:
- `module X;` の同一ファイル内で `import X;` は禁止。自己 import は Ninja dyndep を壊しやすい。
- `Artifact.Layer.Abstract` のような public layer module では、他モジュール所有の型を前方宣言しない。`ArtifactAbstractComposition` とその `Ptr` / `WeakPtr` alias は `Artifact.Composition.Abstract` 側だけで定義する。
- これらの違反は `check_module_hygiene` ターゲットで機械検査する。

### C++20 modules 循環参照（Circular Dependency）

このプロジェクトは大規模な C++20 modules を使用しており、`.ixx`（インターフェース）と `.cppm`（実装）の両方が Ninja dyndep スキャン対象となるため、**モジュール間の循環参照が発生しやすい**。以下の点に注意すること。

- `.ixx` に不必要な `import` を追加しない。特に、インターフェース上でポインタ／参照としてしか使わない型は、**global module fragment 内で前方宣言**し、module import を避ける（例: `ArtifactIRenderer*` → `namespace Artifact { class ArtifactIRenderer; }`）。
- `export import` で別モジュールを丸ごと再エクスポートすると、そのモジュールの全依存が透過的に伝播して循環の温床になる。必要な型だけを `import` して前方宣言で済ませることを検討する。
- `.ixx` と `.cppm` は同じモジュール名を名乗るため、**両方のファイルで宣言された `import` の和集合**がそのモジュールの依存セットになる。実装 `.cppm` 側の `import` だけで済む依存は `.ixx` 側に書かない。
- 循環が発生した場合、以下の優先順位で解消を試みる:
  1. `.ixx` の不要な `import` を削除／前方宣言に置き換え
  2. `export import` を通常の `import` に変更し、再エクスポートをやめる
  3. 循環の原因となっているクラスを別モジュールに分離（粒度を細かくする）
  4. どうしても解消できない場合は、`.ixx` を廃して従来の `.hpp` + non-module `.cppm` に戻す（最終手段）

### ラインエンディング（クロスプラットフォーム）

ソースファイルのリポジトリ上および作業ツリー上の改行コードは **LF (`\n`) に統一**する。Windows 固有の CRLF を正として扱わないこと。LF は Windows / macOS / Linux の各ツールチェーンで利用でき、OS 間のチェックアウトや差分で不要な全行変更を発生させない。

**ルール:**
- `.gitattributes` の `eol=lf` 指定を改変・回避しないこと。対象のソース拡張子を追加する場合も `eol=lf` を指定すること
- 既存ファイルの内容変更では、ファイル全体の改行コードを意図せず変換しないこと。変更後は差分に改行コードだけの大量変更がないことを確認すること
- 新規ファイルも LF とし、末尾には改行を 1 つ入れること
- `.ixx` / `.cppm` の変更は改行コード変更とモジュール依存変更を分離して確認すること。可能な限り `.ixx` を避け、`.cppm` 実装ファイルのみを変更すること
- 新規 `.cppm` / `.ixx` 追加は CMakeLists.txt 編集を伴うため全体再スキャン要因になる。既存ファイルへの追記・編集で代替可能か最初に検討すること

### モジュール / Qt 再発防止の簡易ルール

- PImpl の `Impl` 所有には `std::shared_ptr` / `std::unique_ptr` を新規採用しない。DLL 境界・C++20 module 境界でのアロケータ、ABI、デストラクタ実体の不一致を避けるため、原則として `Impl*` を明示所有する。所有クラスのデストラクタで `delete impl_; impl_ = nullptr;` を実行し、コピー／ムーブコンストラクタと代入演算子の扱い（禁止または深いコピー／所有権移譲）を必ず確認する。既存の `shared_ptr` / `unique_ptr` は互換性確認なしに機械的に置換しない。
- AI はビルドエラーを見て場当たり的に `import` や `#include` を増やさないこと。
- `.ixx` には宣言成立に必要な最小限の `import` だけを書くこと。実装でしか使わない依存は `.cppm` / `.cpp` に閉じること。
- ポインタ、参照、スマートポインタで保持するだけの型は、まず forward declaration で済ませられないか確認すること。
- 値保持、継承、メンバー呼び出し、delete、signal/slot 接続まで行う型は完全型が必要だと考えること。
- `std::unique_ptr<Impl>` をヘッダで持つ場合、デストラクタはヘッダ inline にせず `.cppm` / `.cpp` 側で定義すること。
- Qt 型は「他ヘッダ経由で見えるはず」と考えず、使うファイル側で直接 `#include` すること。
- 特に `QApplication`、`QStatusBar`、`QPainterPath`、`QRegularExpression`、`QMetaObject`、各種 Event 型は include 漏れを優先的に疑うこと。
- `module X;` 以降に `#include` を追加しないこと。`#include` は global module fragment (`module;` と `module X;` の間) 側にのみ置くこと。
- 循環参照が疑われる場合、まず `.ixx` の不要な `import` を疑い、実装側へ移せないか確認すること。
- `export import` は依存を広く伝播させるため、エラー回避目的で安易に追加しないこと。

アイコンを追加・差し替えする場合は、既存 `Material` 系の参照を増やさず、`Artifact/App/Icon/Studio/` に収めるオリジナル SVG を優先すること。見た目はソリッド寄り、太めのシルエット、高コントラスト、16px でも読めることを優先し、細い線や装飾過多は避けること。アイコン未設定のメニューアクションは、必要ならこの方針で新規アイコンを補完すること。

`Artifact/App/Icon/Studio/filemenu_*.svg` は承認済みの VS-like File Menu アイコンとして扱い、AI はユーザーが明示的に依頼しない限り編集・置換・再生成しないこと。Composition / Edit など他メニューのアイコンを作る場合は、この File Menu アイコン群の太めのシルエット、ソリッド寄りの形状、高コントラスト、16px 可読性を参照する。

サブモジュール（例: `ArtifactWidgets` / `libs/DiligentEngine` / `third_party/*`）は、ユーザーが明示的に依頼した場合を除き変更・コミット・push しないこと。

サブモジュールに修正が必要な場合は、まず親リポジトリ側で代替可能か確認し、不可なら「fork 運用」または「パッチ運用」を提案してから進めること。

### テストビルド生成物の共有（必須）

- ルート CMake のテストは、対応する `CMakePresets.json` の構成済み binary directory を使う。標準の配置は `out/build/<preset名>`。テスト option は同じ build tree の cache に追加し、テストごとの `build` / `out/build/<test名>` を作らない。
- 構成前に既存 `CMakeCache.txt` の source directory、generator、compiler/toolchain、configuration、ABI を確認する。一致する build tree があれば再利用し、条件が異なる構成だけ別 preset / build tree に分ける。互換性のない `.obj` / `.ifc` / `.pch` / `.pdb` を共有する目的で異なる toolchain や configuration を同じ binary directory に混在させない。
- テストは可能な限り既存のルート target（例: `ArtifactCore`、`ArtifactAppRuntime`）へリンクする。製品ソースをテスト target ごとに再登録したり、同じ依存を持つテストのためだけに別 CMake project を追加したりしない。共通テスト helper も一度だけ library / object target として構成し、利用先からリンクする。
- 同じ feature・依存・実行条件を使う GoogleTest source は、プロセス分離・環境変数・GPU backend・実行時間などの理由がなければ feature 単位の executable にまとめる。独立プロセスが必要なテストは別 target を維持し、分離理由を CMake コメントに記載する。
- executable ごとの object、link、debug symbol は target 固有であり、PDB / ILK を複数 executable 間で強制共有しない。容量を減らすときは、まず重複した build tree と重複 target をなくし、コンパイラが共有可能な既存 target 依存を再利用する。
- reduced module closure、意図的な compile failure、異なる toolchain / ABI など、ルート target と共有できない理由がある standalone suite だけは独立 project を許容する。その場合も suite をまとめて一つの configure tree にし、binary directory は `out/standalone-build/<preset名>/<suite名>` に置く。共有対象は互換な package installation や suite 内の共通 module / helper target とし、ルート CMake tree の object が再利用されるとは扱わない。単独 project 化の理由を README に記録する。
- `sccache` 等の compiler cache は別 build tree 間の再コンパイル低減に使える場合があるが、同一 CMake target graph の依存共有の代わりにはしない。利用可否・設定を確認してから使う。

ビルド・テスト・CMake はユーザーが明示的に指示するまで禁止。ビルドスクリプトの実行、CMake の生成・再実行、テストの起動を AI の判断で行わないこと。必要と判断した場合でも、まず「実行してもいいですか」と確認してからにすること。

### ウィジェット UI テストの言語マトリクス

- ウィジェット UI のキャプチャ／比較では、毎回 `ja` と `en` を実行し、設定画面で選択できる追加ロケールもすべて確認する。現在の全体対応ロケールは `ja` / `en` / `zh` / `zh-TW`。Render Manager は `ko` / `fr` / `de` / `es` / `pt` / `ru` / `ar` も画面単位で翻訳されているため、同ウィジェットのテストではこの7言語も加える。新しい言語が設定画面で選択可能になったら全ウィジェットのマトリクスへ加える。
- ロケールは `ArtifactUiTest --lang <code>`（`tools/capture_ui_test.py --language <code>`）で明示し、保存済み設定や OS の言語に依存させない。
- ピクセル比較には同じロケールの基準画像を使う。基準画像がない言語は英語画像との厳密差分を合否に使わず、文字欠け、クリッピング、折り返し、RTL レイアウト、フォールバック表示を確認してキャプチャを記録する。
- 変更対象の UI が未翻訳／フォールバック文字列を含む場合も、その状態を言語別に確認し、翻訳漏れやレイアウト崩れを報告する。

### Windows の標準 C++ ツールチェーン

- ArtifactStudio の Windows 標準コンパイラは、改造 Clang 24 SLoc fork (`V:/clang-sloc/build/bin/clang-cl.exe`, revision `b4e6c400`) とする。通常の configure / build / test / capture ではこの `clang-cl`（MSVC ABI）を第一候補として使う。標準プリセットは `x64-Debug`、`x64-Debug-Agent`、`x64-Debug-Tests`、`x64-Release` とし、専用 binary directory `out/build/*-Clang24SLOC` を使う。
- `x64-Debug-MSVC`、`x64-Debug-Agent-MSVC`、`x64-Debug-Tests-MSVC`、`x64-Release-MSVC` は既存環境との互換・原因調査用に限る。ユーザーが MSVC を明示した場合を除き、標準作業で選ばない。
- `ARTIFACT_FRONTEND_MSVC` は clang-cl でも ON になる。`/Zf` や `/MP` のような cl.exe 専用オプションは `ARTIFACT_COMPILER_MSVC_CL` で条件化し、フロントエンド判定だけで有効にしない。
- Visual Studio 付属 `clang-cl` の `x64-Debug-ClangCL` と upstream `clang++` の `x64-Debug-ClangXX-MsvcAbi` は明示選択する互換性検証用とし、改造 Clang 標準 preset の代わりに自動選択しない。Clang 系 preset が失敗しても別 compiler や MSVC へ黙って切り替えない。改造 Clang のパスが見つからない場合はそのまま停止して報告する。
- configure 前に binary directory の `CMakeCache.txt` を確認し、source directory、generator、compiler path / compiler ID、toolchain file、build configuration、target ABI が選択した preset と一致することを確かめる。不一致の cache や `.obj` / `.ifc` / `.pch` / `.pdb` を別ツールチェーンで再利用しない。
- Clang の標準テスト tree は `x64-Debug-Tests` を使い、ray tracing acceptance fixture は同 preset の `ARTIFACT_ENABLE_RAY_TRACING_TEST` で有効化する。capture は headless の既存テスト経路を使い、Windows デスクトップの表示・入力操作を行わない。

### CMake モジュール登録ルール

### MSVC / Ninja ビルド出力

- ビルド出力に MSVC の `/showIncludes` が出す「Note: including file:」または「メモ: インクルード ファイル:」の一覧を表示させないこと。C++ modules の依存スキャンに必要な `/showIncludes` 自体は外さず、Ninja が接頭辞を認識して一覧を消費できるようにする。
- MSVC + Ninja では、Ninja が認識できる英語の接頭辞を維持するため、CMake configure とコンパイルの両方で `VSLANG=1033` を設定する。生成済み `rules.ninja` の `msvc_deps_prefix` と実際の cl.exe 出力接頭辞が一致していることを確認する。
- `/showIncludes` の一覧がユーザー向けログへ漏れた場合は、`/showIncludes` を無効化せず、`VSLANG` と Ninja の `msvc_deps_prefix` の不一致を直す。

**ArtifactCore** の `CMakeLists.txt` は拡張子ベースでモジュールを分類している：
- `.ixx` → 常にモジュールインターフェース（内容スキャン不要）
- `.cpp` → 常に実装ファイル（内容スキャン不要）
- `.cppm` → `export module` の有無をスキャンして振り分け

新規 `.ixx` は `file(GLOB_RECURSE)` で自動発見される。新規 `.cppm` で `export module` を使うものは、`foreach(_artifact_force_module IN ITEMS ...)` の force list に明示追加すること（内容スキャンを回避し、ビルド再現性を高める）。将来的には全モジュールの明示リスト化を目指す。

**Artifact** プロジェクト側（`Artifact/CMakeLists.txt`）も同様の方針に従うこと。

タイムライン左ペインには、選択数を要約する `Selected` 系の常時表示バッジを新規追加しないこと。選択状態は行のハイライトや既存の状態表示で表現し、集約バッジで視覚ノイズを増やさないこと。

タイムライン左ペインの標準プロパティグループは `Transform` のみに限定すること。`Motion` / `Components` / 物理 / エフェクト / 素材 / ソース固有プロパティを `getLayerPropertyGroups()` からそのまま露出させず、Inspector または各専用エディタの責務とする。マスク／マットは既存の専用行だけを使い、例外はユーザーの明示要求または設計レビューがある場合に限る。

Text Animator の動的グループ（`text.animators.<index>.*` 配下のグループ）は、2026-09-26 のユーザー明示承認により、タイムライン左ペインに表示する例外とする。ただし表示名ではなくプロパティパスで識別し、テキストレイヤーでのみ表示する。他レイヤーの非 `Transform` グループは引き続き非表示のままである。`ArtifactTimelineKeyframeModel::shouldHideTimelinePropertyGroup` の `PropertyGroup` 版オーバーロードがこの例外を実装しており、`Components` / `Cloner` などの専用 UI への誤分類とは扱わない。

### 実装中の閃き・Insight の記録

AI は実装・調査中に、現在の依頼に直接含まれない改善案、設計上の仮説、将来のリファクタリング案、再利用できそうな知見に気づいた場合、それを捨てずにルートの [`Insight.md`](Insight.md) に追記すること。

- 閃きの記録は、現在の実装範囲を勝手に広げる許可ではない。実装するのは依頼された範囲だけとし、閃きは原則として記録に留める。
- 既存コードや文書から確認できた事実と、AI の推測・仮説を分けて書くこと。確度が低い場合は必ず「未検証」と明記する。
- 各項目には、日付、短い題名、関連するファイル・機能、気づきの内容、価値または懸念、次に確認すべきことを含めること。
- 既存の Insight と重複する場合は新規項目を乱立させず、必要に応じて既存項目を更新すること。
- ユーザーの判断が必要な提案は、Insight.md に記録したうえで、最終報告でも短く知らせること。緊急の安全性・破壊的変更・仕様逸脱に関わる場合は、記録だけで済ませず、その場で確認を求めること。

### ReactiveEvents 一時凍結

`ReactiveEvents`（`ArtifactCore/include/Reactive/ReactiveEvents.ixx`、`Artifact/src/Service/ArtifactReactionExecutor*` を含む Reactive イベント駆動システム全体）は、ユーザーから明示的に依頼されるまで**一切触らないこと**。改善提案、拡張案、実装の継続、バグ修正の提案も含め、AI の側から話題にしない。このセクションに関する作業はすべてユーザーからの指示を待つ。

### 開発優先方針（2026-07-27）

当面は動画対応を後回しにし、以下の完成度向上を優先すること。

1. 静止画レイヤー
2. 連番画像レイヤー
3. シェイプレイヤー
4. 画像処理・レイヤー合成
5. 3Dレイヤー

各対象では、編集操作、表示品質、変換、マスク、合成、保存・再読込、プレビュー安定性を優先する。動画読み込み・動画デコードなど開発期間の長い対応は、上記の基盤が十分に安定するまで新規実装や大規模な設計変更を後回しにすること。

### レンダラー更新の優先順位（2026-08-15）

GPU/Diligent経路を優先し、ユーザーの明示的な指示がない限り、ソフトレンダラーの新機能追加・大規模な最適化・構造変更は行わないこと。ソフトレンダラーは互換性維持、クラッシュ・データ破損・表示不能などの重大な不具合修正、GPU経路が利用できない環境の最低限のフォールバックに限定する。ソフトレンダラーを変更する必要がある場合は、変更理由、GPU経路で代替できない理由、影響範囲、確認方法を先に整理し、既存の挙動を不用意に変えないこと。

結果報告はできる限り簡潔にすること。不要な前置きや冗長な説明は避け、変更点・影響・未確認事項を短くまとめる。

### 再生 Transport の所有権・経路統一

- `ArtifactPlaybackService` を、Composition / Timeline / Composition Viewer /
  Playback Control / Time menu をまたぐ再生 Transport の唯一の状態・実行所有者とする。
  Play / Pause / Stop / Toggle、Start / End、前後フレーム、marker seek、speed、loop、
  in/out、playback range はすべて同サービスの公開 API を通すこと。
- UI から `ArtifactAbstractComposition`、Playback Engine、または個別 Controller へ
  Transport 操作を直接送らない。UI ごとの直接呼び出しはフレーム位置、イベント通知、
  RAM preview、音声クロック、再生状態表示を不整合にするため禁止する。
- `ArtifactActiveContextService` はフォーカス上の再生所有者へ委譲する必要がある場合だけ
  使用する。Timeline と Playback Control の常設 Transport は、原則として
  `ArtifactPlaybackService` を直接使い、経路を混在させない。
- 同一の Transport 操作を複数の UI に置く場合も、各 UI は同じ Playback Service API と
  event bus の状態通知だけを使用する。UI ローカルの再生状態、独自 timer、または
  Composition だけを更新する代替経路を追加しない。
- カスタムボタンはマウスイベントだけで操作を実行してはならない。`QToolButton` /
  `QAbstractButton` の標準活性化経路（mouse、keyboard、assistive technology）へ
  コールバックを統合し、ボタンの外観処理と実行処理を分離する。新規 signal/slot は
  導入せず、既存の command / service 経路を再利用する。
- Transport を変更した作業では、少なくとも Play / Pause / Stop、Start / End、前後フレーム、
  scrub、loop の各操作が service state、Composition frame、Timeline、Viewport、
  Playback Control で一致することを確認する。ビルド・実機確認はユーザーの明示指示を
  必要とする。

### ショートカットキー整合ルール

ショートカットキーを追加・変更する場合は、Blender スタイルの汎用変換操作と矛盾させないこと。特に `G`（移動）、`R`（回転）、`S`（スケール）、`X` / `Y` / `Z`（軸拘束）、`Shift` / `Ctrl`（精密操作・スナップ等の修飾）、`Esc`（キャンセル）、`Enter` / 左クリック（確定）、右クリック（キャンセル）の組み合わせを予約された基本操作として先に確認する。既存の `ShortcutBindings`、アクティブなワークスペース／ツールのコンテキスト、入力フォーカスとの衝突を調査し、単一キーを場当たり的にハードコードしない。Blender 系操作と AE 系ツール切替が競合する場合は、ユーザーが明示した方式または設定可能なコンテキスト別バインドを優先し、暗黙に上書きしない。

### Dock タブとドキュメントタブの責務分離

`Composition Viewer`、`Project`、`Inspector` などは Dock／パネルタブとして扱い、表示・配置・分離・Dock 復帰・最大化・閉じるなど、ワークスペース管理だけを所有する。未保存状態、保存、複製、ドキュメント固有の「他を閉じる／右側を閉じる」などを Dock タブへ持ち込まない。

`Comp1`、Layer Solo の編集対象などはドキュメント／編集コンテキストタブとして扱い、未保存状態とドキュメントライフサイクルを所有する。未保存表示はタブ名の近くに小さな状態マークで示し、Dock タブ名には表示しない。ドキュメントタブを閉じる操作は、既存の dirty-state 判定と保存確認を必ず経由し、タブ UI が独自に破棄しない。

タブに常時表示する操作は原則としてタブ名と閉じるボタンだけに限定する。未保存・読み取り専用・処理中などの状態表示は必要時だけ追加し、ピン、分離、最大化などは右クリックメニューまたはタブ一覧へ置く。右クリックメニューも、Dock タブではワークスペース操作、ドキュメントタブではドキュメント操作に限定し、両者の項目を混在させない。

#### 固定キー禁止・ローカルバインド必須

- ユーザーが起動、切替、確定、キャンセル、リセット、表示変更などの操作として認識するキーボード入力は、原則としてバインドなしの固定キーにしない。最低でも `ShortcutBindings` に専用 `ShortcutId`、既定キー、表示名、永続化キー、所有コンテキストを登録し、対象ウィジェットは `ShortcutBindings::matches()` で判定する。
- アプリ全体で必要な操作だけを `Global` とし、Viewport、Timeline、Inspector、Project、各モーダル操作はそれぞれのローカルコンテキストに所属させる。フォーカス中の所有サーフェスだけがローカルバインドを解決し、他のパネルからキーを奪わないこと。
- `event->key() == Qt::Key_*` による操作コマンドの新規ハードコード、および `ShortcutBindings::matches(...) || event->key() == ...` のような固定キーフォールバックは禁止する。既定キーは `ShortcutBindings::resetToDefaults()` だけを正規の定義元とする。
- モーダル操作の `X` / `Y` / `Z`、`Esc`、`Enter` なども、ユーザーが変更可能な操作である限り `Modal.<機能名>` コンテキストのバインドとして定義する。モーダル優先順位は維持するが、キーそのものをイベントハンドラへ直書きしない。
- 例外は、テキスト入力欄へ渡す文字入力、数値入力の数字・小数点・符号、IME／OS予約キー、Qtの標準テキスト編集イベント、デバッグ専用で製品操作に露出しない入力に限定する。例外を追加する場合は、固定キーが必要な理由と変更不能でよい理由をコードコメントおよび最終報告へ記載する。
- 既存の固定キーを含む入力処理へ機能変更を加える場合は、今回触る操作を同時にローカルバインドへ移行する。無関係な既存固定キーまで一括変更して作業範囲を広げず、残存箇所は必要に応じて `Insight.md` に記録する。
- 実装後は、設定画面への表示、保存／再読込、空バインドによる無効化、同一コンテキスト内の競合検出、別コンテキストで同じキーを使えること、対象外フォーカスでは発火しないことを確認する。
