# ArtifactCore と Artifact の PCM 統合候補

**最終更新:** 2026-12-28
**ステータス:** Complete（容量試算のみ）

## 結論

既存 Debug Agent の PCM 41.976 GiB に対し、まず A 群で 3.41 GiB 減を検証する。B 群まで広げると計 4.38 GiB、C 群まで成立すれば計 7.82 GiB の削減を見込む。C 群は UI や描画など、ヘッダーは似ても責務が異なる組を含む。採用計画に含める前に個別レビューが要る。

| 累積案 | PCM本数の変化（対象分のみ） | Core削減 | Artifact削減 | 削減幅 | 中心値での残量 |
|---|---:|---:|---:|---:|---:|
| A 同種のエフェクトや記述クラス | 205 → 45 | 1.12 | 2.30 | 2.69〜4.14 | 38.56 |
| A+B 出力、メディア等を追加 | 367 → 102 | 1.80 | 2.58 | 3.35〜5.40 | 37.60 |
| A+B+C UI、レイヤー、描画等も含む | 852 → 226 | 2.89 | 4.93 | 5.27〜10.37 | 34.16 |

容量単位は GiB。差は丸めを含む。幅は仮定を変えた感度分析で、統計的な信頼区間ではない。統合が成立しない場合や別の依存を引き込む場合には下限を下回り得る。

## どこから検証するか

| 所属 | A 群の分野 | 本数 | 中心削減 MiB |
|---|---|---:|---:|
| Artifact | Effects/Rasterizer | 59 → 15 | 1309.4 |
| ArtifactCore | Audio.Effect | 24 → 4 | 514.6 |
| Artifact | Effects/ColorCorrection | 15 → 3 | 358.7 |
| ArtifactCore | AI/Descriptions | 16 → 3 | 282.9 |
| Artifact | Effects/Glow | 8 → 2 | 156.4 |
| ArtifactCore | ImageProcessing/ColorTransform | 12 → 2 | 140.8 |
| Artifact | Audio/Effects | 24 → 4 | 140.3 |
| ArtifactCore | ImageProcessing/DirectCompute | 6 → 1 | 125.0 |

最初は ArtifactEffectsTemporal ターゲットの TemporalDenoise、Feedback、TemporalSmear、SlitScan、TemporalMedian、TrailFade。取得した依存ヘッダー集合が同じで、各モジュールの直接 import 元は最大1ファイル。6本で224.07 MiB、削減中心値149.26 MiB。次点は ArtifactEffectsColor の PhotoFilterEffect、GradientRampEffect、TritoneEffect、SelectiveColorEffect、ColoramaEffect、ColorBalanceEffect。最小ヘッダー重複度0.984、削減中心値150.53 MiB。まず公開面だけ共通化し、実装ファイルの統合は独立に判断できる。

各試行では統合前後の PCM 合計、依存側の再コンパイル本数、公開宣言1件と実装1件を変更した際の所要時間、出力一致を確認する。特に [SLoc 制限の調査](REPORT_BUILD_TIME_OPTIMIZATION_2026-12-11.md) にある CompositionRenderController 周辺では、読み込む宣言範囲が広がる副作用を先に確認する。C 群にある LayerEditor 系38本の約484 MiBや Widgets/Render 系28本の約313 MiBは、同じ Qt ヘッダーを使うだけで誤って高評価される可能性がある。

## 集計と再現

親 bece3e84a、Artifact 414eee40、ArtifactCore d66e511a の作業環境。既存の out/build/x64-Debug-Agent-Clang24SLOC 内で拡張子 .pcm のファイル長を集計した。Artifact 771本 28.047 GiB、ArtifactCore 883本 12.187 GiB、対象外の ArtifactWidgets 63本 1.742 GiB。実験用 dc-bench 33本 0.926 GiB を除いた。既存の残存ファイルも含むディスク上の合計であり、未生成のモジュールを含むクリーンビルド全体の容量とは異なる。

[候補226組のCSV](PCM_GROUP_ESTIMATE_2026-12-28.csv) と [集計スクリプト](../../tools/estimate_pcm.py)。Python と NetworkX 3.6.1 を使用。リポジトリ直下から以下で再集計できる。

    python -B tools/estimate_pcm.py out/pcm-estimate.csv

- CXXModules.json と現在のソースを照合し、公開宣言に対応した1642本のうち1638本で .ddi.d の依存一覧を取得。パーティション、再公開、直接 import 元が20ファイル超、1 MiB未満、90 MiB超、一部の基底・管理クラス等は候補外。
- 同じターゲットと分野の中で最大6本にまとめる。ヘッダー集合の共通要素数を大きい側の要素数で割った値を重複度とする。全ペア0.55以上、サイズは組内最大の38%以上。公開・実装両方の import を正規表現で集め、既存の強連結成分を除外し、統合で新たな循環ができる組を避ける。マクロ展開、外部ターゲットや条件付き import の正確な解決、宣言衝突は未確認。
- 最大PCMを残し、残りの各PCMサイズに最大PCMとの重複度を掛けた総和を仮の重複量とする。A は同種の効果等で最小重複度0.8以上、B はその他で0.7以上。UI・描画等、Qtメタオブジェクトの検出、直接 import 元が8ファイル超、または重複度0.7未満の場合は C に下げる。重複量のうち実際に省ける比率を A 80%、B 65%、C 45% と仮定し各±20ポイントで試算。係数は未校正。ヘッダー数はシリアライズされた AST のバイト数を直接表さない。
- Audio.Effect は例外として [前回の4組の実測](../../experiments/AudioDCBlockerLab/README.md) を採用。既存の647.46 MiBから統合後132.81 MiBを引いたため、同条件で再ビルドした際の削減518.93 MiBと差がある。D 化によるPCM削減は加算していない。CSV の overlap_or_audio_bytes はこの4組のみ実測差ベース、それ以外は仮の重複量。low_bytes、mid_bytes、high_bytes は削減量。
