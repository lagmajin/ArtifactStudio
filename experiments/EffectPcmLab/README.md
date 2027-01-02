# 画像エフェクト12個の公開モジュール統合

2026-12-28。Artifact 414eee40、ArtifactCore d66e511a。Windows x64 Debug、Clang 24 SLoc b4e6c400、MSVC 19.51.36257 ターゲット。目的と合否は [評価計画](EVALUATION_PLAN.md) を参照。

## 結果

| 組 | 旧PCM bytes | 新PCM bytes | 削減 MiB | 削減率 | 旧OBJ bytes | 新OBJ bytes |
|---|---:|---:|---:|---:|---:|---:|
| Rasterizer 時間系 | 237414804 | 39794100 | 188.47 | 83.24% | 6204894 | 4523743 |
| ColorCorrection | 242110872 | 43392848 | 189.51 | 82.08% | 8418521 | 6340318 |
| 合計 | 479525676 | 83186948 | 377.98 | 82.65% | 14623415 | 10864061 |

- Artifact.Effect.LabTemporal に TemporalDenoise、Feedback、TemporalSmear、SlitScan、TemporalMedian、TrailFade を集約。
- Artifact.Effect.LabColor に PhotoFilter、GradientRamp、Tritone、SelectiveColor、Colorama、ColorBalance を集約。
- 現行と統合版の両方を再コンパイル。各組で6個の公開宣言を1つにまとめ、実装は各効果ごとに別々の翻訳単位を維持した。統合版 .cpp の変更は所属モジュール名のみ。C++ のまま、D への変換なし。
- 対象固有の PCM と OBJ 合計は381.56 MiB減。共有依存、テスト用生成物、リンク出力、ピーク使用量は含めない。既存ツリーを削除せず別出力したため空き容量は増えていない。
- [事前試算](../../docs/analysis/PCM_GROUP_ESTIMATE_2026-12-28.md) の149.26 + 150.53 MiBより約78.19 MiB多い。既存キャッシュを用いた試算と今回の再生成では基準容量も異なる。他の組への外挿は未検証。

## 手順

構成済み out/build/x64-Debug-Agent-Clang24SLOC の Ninja 設定、依存 PCM、リンクライブラリ、ローカルの Visual Studio と vcpkg を再利用する。親リポジトリ直下から次を順に実行する。

    python -B experiments/EffectPcmLab/build.py interfaces impl
    python -B experiments/EffectPcmLab/verify.py probe test

生成先は同じツリー内の effect-pcm。各 .log にコンパイラとリンカーの診断を出力する。統合版の実装には公開6本の依存モジュールマップの和集合が必要。特に色調補正では個別の旧マップのみだと別の ColorTransform の PCM が見つからない。製品導入時は CMake での自動収集と全 import 元の変更、増分リビルド範囲を別途確認する。

## CPU テスト

独立した4本の実行ファイルでサイズ、アラインメント、入力からの変化、CPU 全出力を比較。32×16 RGBA32F、固定勾配、境界、透明度0〜1、1超の赤成分、30 fps のフレーム32。時間系は合成履歴あり、履歴なし、入力位相を変えた履歴ありの3条件。3条件目の TemporalDenoise はシーン判定と動き適応を無効化し分散閾値を1とした。色調補正は既定、プリセット1、プリセット1で入力位相変更。各効果で少なくとも1条件は入力から変化。36出力、73728 float がバイト一致し、非有限値なし。サイズとアラインメントも一致した。全 ABI 互換性や見た目の優劣は判定していない。GPU、UI、Release、製品全体のリンクと性能は未検証。

| SHA-256 対象 | 値 |
|---|---|
| 合成入力生成・検証 probe.inc | AD3DE814A35F17742A9AC9C60CC01CB6D447317878ED075A7C2EFDCBEE54D647 |
| Temporal 旧・新各147456 bytes | A699D081ADFA73272018AEB249C59605DECDA59FD7606235CC665E7720E466CE |
| Color 旧・新各147456 bytes | D8AF4051F6FF6BDE683BD941702D55B9F82594C35405DB76E7C6F7652028A921 |

## 拡大実験 84本 → 20本（2026-12-28）

[組別の容量とモジュール一覧](wide_sizes.csv) ／ [主クラス別のCPU比較と出力ハッシュ](wide_checks.csv)

前節の12本を含む。[候補表](../../docs/analysis/PCM_GROUP_ESTIMATE_2026-12-28.csv) の Effects/Rasterizer 全59本と Effects/ColorCorrection 24本に同フォルダーの ShadowHighlightEffect を加えた。既存ターゲット境界を保ち、2〜6本を1組とした。ShadowHighlightEffect の Math.Vec 再公開を保持。既存実装81本を各構成で個別コンパイルし、宣言側に実装を持つ AutoExposureEffect、HDRDisplayEffect、DecalEffect も含めた。前節の環境で現行・統合版を同条件で再生成した。

| 組 | 本数 | 旧PCM MiB | 新PCM MiB | 削減 MiB | 削減率 |
|---|---:|---:|---:|---:|---:|
| Rasterizer | 59 → 15 | 2231.75 | 572.23 | 1659.52 | 74.36% |
| ColorCorrection | 25 → 5 | 954.04 | 196.72 | 757.32 | 79.38% |
| 合計 | 84 → 20 | 3185.79 | 768.96 | 2416.84 | 75.86% |

PCM と専用 OBJ の合計削減量は2439.43 MiB。6本組は82.08〜83.32%減、2本組は49.21〜50.00%減。既存の製品ツリー内の対象84本は3150.69 MiB。前回集計41.976 GiBに対してこの84本を置換する単純試算は39.65 GiB。実験用出力は別に存在し、実際のディスク解放は行っていない。

### 再現手順

親ルートで下記を実行する。既存の Debug Agent ツリーと前節の環境、候補表が必要。出力は同ツリーの effect-pcm/wide。再現時は通常の全生成を使う。wide.py resume は入力・ツール・設定が不変の中断再開専用で、完了マーカーを再利用する。

    python -B experiments/EffectPcmLab/wide.py
    python -B experiments/EffectPcmLab/wide_verify.py probe check report

5バッチ各2本の実行ファイルをリンク。Context には既存の TranslationManager の OBJ を使用。OpenCV の時刻入り情報ログは比較プロセスのみ抑制した。全84主クラスの sizeof と alignof が一致し、各3条件計252画像の全516096 float がバイト一致。入力と異なる画像は213件で、81クラスで少なくとも1回の変化を確認した。Decal、AutoExposure、HDRDisplay は今回の CPU 経路では全条件が入力と同じ。実際に画素が変わる条件は未検証。

入力は前節の probe.inc と detail.inc で決定的に生成。条件1は基本設定、条件2は利用可能なプリセット1または履歴なし、条件3は緑成分に二次元パターンを加え、対応クラスでしきい値、強度、色調等を変更。Strobe のミックスは0.7、FreezeFrame は参照フレーム取得後に凍結。BlackAndWhiteEffect の setPreset(int) は現行版でリンクできず両版とも呼び出しを除外した。wide_checks.csv の changed 列は入力との差を表す。sha256 は3枚の出力を順に連結した値。生成元 detail.inc の SHA-256 は 2735DE5481F001C0388726C7480EB616CB1B89ED28A06E19917244D9EA1744F4。

対象は公開モジュールごとの主クラス。併記される別エフェクト、名前付き入力、GPU、Release、全利用側の import 移行や増分ビルド時間は対象外。容量削減率から処理速度やコンパイル速度は推定できない。
