# Motion Relay — 伝播モーションの基盤

**最終更新:** 2026-12-07
**ステータス:** In Progress（基盤実装・CPU 契約検証済み。製品への接続は未実装）
**今回の範囲:** 基盤実装とメモのみ。UI、アプリ接続、画像エフェクトは追加しない。

## 制作上の狙い

ロゴの着地を起点として、文字、図形、背景へ動きが順番に伝わる表現を作る。
要素ごとのキーを手作業でずらす代わりに、起点、伝播速度、減衰、弾みを共有する。
今回実装したのは、この表現のための明示的な単一パルスの評価基盤である。
着地の自動検出、レイヤー間の自動連鎖、衝突検出は含まない。

## 実装場所と責務

- Core: `ArtifactCore/include/Animation/MotionRelay.hpp`
- CPU 契約テスト: `tests/ArtifactCore/MotionRelayContractTest.cpp`
- 名前空間: `ArtifactCore::Experimental::MotionRelay`

既存の `Animation.Value` / `Audio.Modulation.Router` の所有権や評価順は変更しない。
既存監査は [Motion Modulation Phase 0](../analysis/MOTION_MODULATION_PHASE0_CONTRACT_2026-09-22.md)、
関連計画は [Motion Modulation](MILESTONE_BITWIG_INSPIRED_MOTION_MODULATION_2026-09-22.md) を参照。
Router は `processAtFrame()` による状態進行を持つため、今回の絶対時刻評価を
新しい source として無理に組み込まず、独立した明示 API とした。

新しい module interface / implementation、import、CMake target は追加していない。
既存の試験的 `Simulation/MaterialTransfer.hpp` と同様の opt-in header 方式であり、
製品コードからの include / 呼び出しはまだない。C++20 modules から使用する場合は
global module fragment に include し、module purview へ include しない。

## 評価契約

### 事前計算（コールドパス）

`prepare(Settings, span<const Target>, span<Route>) -> PrepareResult`

- `Settings.startSeconds` はコンポジションの絶対秒。負の開始時刻も有効。
- 起点と対象位置は、同じコンポジション座標系の、Relay 適用前に固定した snapshot。
- `Distance`: `arrival = start + delay + distance / unitsPerSecond`。
- `Order`: `arrival = start + delay + order * secondsPerOrder`。
- `order` は caller が指定する 0 始まりの序数。同じ序数は同時に到達する。
- 振幅は `amplitude * amount * exp(-attenuationPerUnit * coordinate)`。
  `coordinate` は Distance では距離、Order では序数である。
- 対象は非ゼロ ID の厳密昇順。到達順に並べる必要はない。起点レイヤーの除外、
  選択からの抽出、ID の重複排除、並べ替えは caller の責務。
- 上限は 4096 対象。超過、重複・未整列 ID、非有限値、不正な設定、
  派生値の overflow、表現できない終了時刻は `InvalidInput`。
- 出力容量不足は `Defer`。失敗時は count=0、出力を一切変更しない。
  caller はコールドパスで容量を確保して同じ要求を再試行する。
- 全対象を検証した後に出力する二段階処理。成功時の `count` 個だけが有効であり、
  output の余剰領域は変更しない。空対象は `Ready, count=0`。
- 未使用側の設定も検証する。例えば Order でも `unitsPerSecond > 0` が必要。
- output と入力は非重複。snapshot 公開・寿命・設定変更時の再構築は caller が管理する。

`prepareStaging(Settings, targets, staging)` は未公開の作業領域へ各ルートを一度だけ
計算する。`Ready` を受け取ったときだけ新しい snapshot を公開する。`InvalidInput`
では作業領域が部分更新され得る。容量不足は先に検出し、領域を変更せず `Defer` を返す。
既存 snapshot に直接書き込む場合は、出力を保持する `prepare` を使う。

### フレーム評価（ホットパス）

`evaluate(const Route&, double seconds) -> Sample`

`seconds = fractionalFrame / frameRate` を既存の時間所有者側で求めて渡す。
API 自体は Playback の時計、fps、レイヤー、プロパティを保持しない。

到達後の局所秒 `t`、継続秒 `D` に対し、各チャンネルへ次を乗じる。

```text
exp(-dampingPerSecond * t) * sin(2*pi*frequencyHz*t) * (1-t/D)^2
```

到達以前・到達時・終了時以降は厳密なゼロ差分。終了直前は二乗窓で減衰する。
入力時刻は有限であることが必要。不正 Route / 時刻は `InvalidInput` とゼロ差分を返す。
default Route は未準備として無効。無効結果を有効なゼロモーションと同一視しない。

- 位置 X/Y: コンポジション単位の加算差分。
- 回転: degree の加算差分。後続 adapter で既存の角度単位を明示変換する。
- スケール X/Y: 加算差分。0 が中立、+0.1 は 10 percentage points の加算。
  倍率ではない。既存スケールの制約・clamp は将来の adapter の責務。
- `amount=0` はゼロ差分、負の amount は動きの反転。frequency=0 もゼロ差分。
- 結果は基礎プロパティやキーに書き戻さない。
- 同じ Route / 時刻は呼び出し履歴によらず同じ結果。逆行時の replay は不要。
  異なる compiler / 数学ライブラリ間の bit 単位一致までは保証しない。

呼び出しあたり O(1)。所有コンテナ、文字列、動的確保、ロック、I/O、GPU 転送はない。
対象全体の抽出・ソート・距離計算・減衰係数構築は `prepare` 側に限定する。
`std::span` は非所有の呼び出し境界として使用した。所有コレクションは新設せず、
`ArtifactSpan` を含む module 依存を header 境界へ持ち込まないための選択である。
実機でのフレーム時間・allocation profiling は未実施であり、性能向上は主張しない。

## 最小使用例

```cpp
namespace MR = ArtifactCore::Experimental::MotionRelay;
MR::Settings settings;
settings.startSeconds = 2.0;
settings.origin = {0.0, 0.0};
settings.unitsPerSecond = 500.0;
settings.amplitude.positionY = -40.0;
settings.amplitude.rotationDegrees = 8.0;
settings.amplitude.scaleX = 0.1;
settings.amplitude.scaleY = 0.1;
MR::Target targets[]{{10, {100.0, 0.0}, 0}, {20, {200.0, 0.0}, 1}};
MR::Route routes[2]; // caller 所有。実運用では変更時に確保・再構築する。
const auto prepared = MR::prepare(settings, targets, routes);
if (prepared.status == MR::Status::Ready) {
    const auto sample = MR::evaluate(routes[0], 60.5 / 24.0);
    // sample.status を確認後、将来の adapter が評価済み base へ差分を合成する。
}
```

## 検証と再現

2026-12-03、Windows x64 / MSVC 14.51、C++20、`/W4 /WX /O2` でコンパイルし、
120 契約チェックが成功した。単一パスの作業領域と既存 API の評価結果も照合した。

- 3-4-5 距離と伝播時間、明示順、同時到達、空対象、上限 4096。
- quarter-cycle の解析値による全 5ch の単位・符号、空間減衰と時間減衰。
- 到達／終了のゼロ、弾みの反転、終了窓、fractional frame、逆順評価、snapshot 独立性。
- amount=0、負の amount、frequency=0。
- 容量不足・末尾不正入力でも出力を変更しない契約。
- NaN / infinity、不正 enum、負の設定、距離・振幅・時間・位相の派生 overflow。

再現は VS x64 Developer Command Prompt で、リポジトリ root から以下を実行する。

```bat
set VSLANG=1033
if not exist output\MotionRelay mkdir output\MotionRelay
cl /nologo /std:c++20 /EHsc /W4 /WX /O2 tests\ArtifactCore\MotionRelayContractTest.cpp /Fooutput\MotionRelay\MotionRelayContractTest.obj /Feoutput\MotionRelay\MotionRelayContractTest.exe
output\MotionRelay\MotionRelayContractTest.exe
```

この検証は header-only の reduced closure であり、Qt / root module graph を必要としない。
製品ソースの重複登録や専用 CMake project / build tree は作らず、直接コンパイルした。
生成物は ignore 対象の `/output/` のみ。製品統合時は既存 root test graph に登録し、
互換な preset の共有 binary directory を使う。

## 次段階への引き継ぎ（今回未実装）

1. Composition が共有設定、Layer が対象 binding を所有するかを既存 Animation Clip
   所有モデルと照合する。stable ID、project persistence、Undo/Redo の契約を設計する。
2. `getLocalTransform()` の既存評価順（keyframe → modulation → clips → dynamics）を
   実コードで再確認し、Relay 差分を加える位置を設計レビューする。
   既存の signal/slot、event bus、ReactiveEvents に新しい接続を増やさない。
3. 選択変更・起点／対象の編集時にだけ frozen layout を再構築し、
   UI と render worker が同じ immutable snapshot を使用する公開方法を決める。
   Relay 結果を次フレームの距離入力へ戻す feedback は禁止する。
4. 着地 trigger の自動検出や多段の Relay は別段階。導入するなら snapshot 構築時の
   DAG 検証、同時 trigger の規則、event 数上限と減衰規則が必要。
5. キーへのベイクは adapter がフレーム範囲を指定して純関数をサンプリングし、
   既存の Undo 経路でまとめて書き込む。元キー保持と置換範囲は設計する。
6. Preview / Render Queue の評価値一致、保存・再読込、Undo、非破壊性の統合検証。
   UI を導入する場合は全対応ロケールの既存キャプチャ規則も適用する。

今回の完了対象は **独立した基盤とその検証・メモ**。
ユーザーがアプリ上で Motion Relay を使える状態、製品ビルドの成功、
画作りの評価、画像 R&D の完了を意味しない。
