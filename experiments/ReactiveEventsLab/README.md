# Marker Reaction 試作

1 タグのマーカー列を 1 つの数値プロパティの差分へ変換する。アプリへの登録、イベント配線、保存形式の変更はない。

## 接続例

既存の ArtifactInOutPoints::markersByTag は時刻順の配列を返す。編集時に次のように抽出する例では 1 tick を 1 フレームとする。

```cpp
using namespace Artifact::ReactiveLab;
MarkerReaction<1024, 16> track;
const auto beats = composition.inOutPoints()->markersByTag(QStringLiteral("Beat"));
const auto status = track.prepare(beats, [](const auto* marker) -> Tick {
    return marker->position().framePosition();
}, 8, Overlap::Add);
if (status == PrepareResult::Ready) {
    const auto result = track.sample(16, 100.0, 16.0, [](Tick age) {
        return (8 - age) / 8.0;
    });
    // Beat が 10F と 14F にある場合、16F は 100 + 16 * (0.25 + 0.75) = 116
}
```

サブフレームでは開始・長さ・評価時刻を共通の整数 tick に揃える。例えば 1F = 256 ticks なら 8F は 2048 ticks。時刻変換時の丸めと範囲検査は呼び出し側が担う。

## 評価規則

- 区間は開始を含み終了を含まない。同時刻は 1 件。Restart は最新、Add は有効な全件、Ignore は受理した区間内の後続を捨てる。Ignore の判定は編集時に済ませる。
- 毎回その時刻の元の値に差分を加える。前回の結果を入力に戻さない。無効な計算結果では valid が false になり入力値を返す。最終クランプはプロパティ側に任せる。
- 既存カーブを使う場合は ArtifactCore の evaluateAutomationClipPattern にローカル秒を渡す。絶対値のキーなら基準値を引いて差分にする。終了時に差分が残ると段差ができるため、滑らかに戻すクリップの終点は差分ゼロにする。
- prepare は固定長の作業用コピーを使う。失敗時は前の内容を保持する。編集側で別インスタンスを準備し、成功時だけ読み取り専用として公開する。同じインスタンスの準備と読み取りの並行実行は禁止。
- sample は二分探索と最大 MaxVoices 件の評価。コールバックも確保・副作用なしを前提とする。描画中のマーカー検索、タグ照合、キー追加は行わない。

## Automation Clip の再生

通常の C++20 翻訳単位から AutomationReaction.hpp を取り込む。Animation.Value を import できる環境が必要。以下の pattern は既存の AutomationClipPattern への参照。例は 24000/1001 fps 固定で、1 フレームを 1001 tick とする。frame は乗算可能な範囲のコンポジションフレーム番号とする。

```cpp
using namespace Artifact::ReactiveLab;
AutomationReaction<1024, 16> reaction;
const auto markers = composition.inOutPoints()->markersByTag(QStringLiteral("Beat"));
const auto status = reaction.prepare(markers, [](const auto* m) -> Tick {
    return static_cast<Tick>(m->position().framePosition()) * 1001;
}, pattern, 24000, Overlap::Add);
if (status == PrepareResult::Ready) {
    const auto result = reaction.sample(static_cast<Tick>(frame) * 1001, base, 0.75);
    // result.valid を確認し、result.value を今回の評価にだけ使う。
}
```

既定の RelativeToStart は各発生時刻からの経過秒でカーブを評価し、0 秒時の値を引く。100 → 130 → 100 の動きを 70 に重ねると、強度 1 で 70 → 100 → 70 になる。最初から差分で記録した曲線には ClipValues::Delta を指定する。Instance のループ、重み、オフセットは読み込まない。

prepare 時にパターンを複製して既存の sanitizeAutomationClipPattern で整列する。キーやマーカーを編集したら再準備するまで古い結果を保持する。終了時刻以上になる最初の tick を区間外とし、秒への変換は評価時と同じ除算を使う。末尾が開始値と異なる場合、終了時に元の値へ戻る。

## 同じ Beat で複数の値を動かす

ReactionGroup.hpp を取り込み、編集時に対象を固定の配列位置へ割り当てる。以下は 1 秒を 8 tick とした例。scale は 0、0.5、1 秒で 100 → 130 → 100、fade は 0、0.25、0.5 秒で 0 → 1 → 0 の線形カーブとする。

```cpp
using namespace Artifact::ReactiveLab;
constexpr Tick beats[]{0, 4};
ReactionBinding bindings[]{
    {0, &scale, 0.5, 0, Overlap::Add},
    {1, &fade, -0.25, 2, Overlap::Restart, ClipValues::Delta}
};
ReactionGroup<3, 2, 2> group; // 対象数、各対象の開始時刻数上限、同時反応数上限
if (group.prepare(beats, 8, bindings) == PrepareResult::Ready) {
    const double base[]{70, 1, 42};
    Sample out[3]{};
    const bool ok = group.sample(4, base, out);
    // ok が true なら順に 85、0.75、42
}
```

| tick | スケール | 不透明度 | 未割当の値 |
|---:|---:|---:|---:|
| 0 | 70 | 1 | 42 |
| 4 | 85 | 0.75 | 42 |
| 6 | 85 | 1 | 42 |
| 8 | 85 | 0.75 | 42 |
| 12 | 70 | 1 | 42 |

遅延は非負の tick 数。6 tick ではスケールに 2 件が寄与し、不透明度は遅延した 2 件目の先頭に戻る。各回の base は呼び出し側がその時刻の値を渡す。sample の戻り値が false の場合も各出力の valid で個別に判定できる。

同一位置への二重割り当てやカーブ不備ではグループ全体の更新を見送る。パターンのポインタは準備中だけ参照する。開始時刻の採否は長さと重複設定に依存するため対象ごとに保持する。準備中はグループと同容量の一時領域をスタックに取るため、この試作では対象数と開始時刻数を小さく保つ。スロットと実際のプロパティの対応付け、永続化は呼び出し側の責務。

## 検証範囲

AutomationReactionChecks.cpp の checkAutomationReaction() は実際の Animation.Value の線形キーで重複、強度、編集前後、端数 tick、準備失敗時の保持を照合する関数。グループの遅延、未割当、逆順照会、重複割り当てと更新失敗も扱う。自動実行やテストターゲットへの登録はしていない。

MarkerReactionChecks.cpp は独立した C++20 のコンパイル時チェック。重複、終端、逆順の照会、負時刻、上限、編集失敗と再準備を扱う。ビルド対象には未登録。アプリのプレビューと書き出しの一致、保存復元、Undo は未検証。
