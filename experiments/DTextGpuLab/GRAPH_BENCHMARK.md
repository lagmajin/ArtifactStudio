# Bindless と Render Graph の GPU 比較

2026-12-29、Windows x64、NVIDIA GeForce RTX 4070 Ti。[グラフィックス実験の環境](GRAPHICS.md) と同じ。製品側のビルド設定や Diligent 本体を変更しない。

    python experiments/DTextGpuLab/compare_graph.py

x64 VS Community Developer PowerShell でルートから実行する。既存 WideSlocTrial の Diligent Debug 静的ライブラリとコンパイル設定を再利用する。出力は output/d-gpu/graph の results.json、各 API の reference.raw / native.raw と検証ログ。生画像は960×540 RGBA8、行パディングなし。

## 実装と範囲

- [rendergraph.d](rendergraph.d) の DescriptorTable は世代番号付きハンドルと最終使用の完了値を管理する。ウォームアップ時は逆順に登録し、DX12 のキューフェンスまたは Vulkan のフェンス完了後に全スロットを新しい世代に入れ替える。使用中に上書きしない。Vulkan の完了値はこの同期バッチに付けた論理世代。実行中の更新や複数キューは対象外。
- [graph.hlsl](graph.hlsl) で4個の独立した SRV / sampled image を NonUniformResourceIndex で選択する。下段4個は1回のインスタンス描画で選択する。配列長は固定、全要素を設定する。無制限配列や未設定スロットの読み出しは扱わない。
- グラフにはコピー、描画の順で登録する。入力4枚はアップロード済みの外部画像。宣言された用途から生産者を引き、描画、コピーの順に並べる。循環、入力未定義、二重書き込みはコンパイル時に拒否する。論理画像とパスは各16まで、各画像の書き手は1パス。実行側は描画先とコピー先の2画像を扱う。
- Tracker が前回の用途を保持し、フレーム境界も含めて必要な遷移を生成する。最後の読み戻しも用途宣言で遷移する。DX12 は同じコピー先への連続書き込みに追加の遷移を発行しない。Vulkan では転送書き込み同士も同期する。ログの barriers は状態判定の件数で、API 呼び出しの回数とは異なる。外部入力の初期アップロードと読み戻しバッファのホスト同期はバックエンドの責務に残している。
- Vulkan は VK_EXT_descriptor_indexing と shaderSampledImageArrayNonUniformIndexing の有効化を確認する。拡張を無効にしたときの拒否、古いハンドル、容量上限、早すぎる再利用も試験した。両 API の D 版で検証レイヤーを使う実行を別に設けた。

## 比較

同一の頂点・テクスチャ・シェーダー入力で透明クリア、Draw、DrawIndexed、4インスタンスの Draw、画像コピーを行う。既存 Diligent は [C++ 参照コード](diligent_draw.cpp) の GRAPH_TEST 分岐を使用。Diligent の記述子配列と自動遷移を使う。製品のシーン全体を計測したものではない。

DX12 はタイムスタンプヒープとキュー周波数、Vulkan はクエリプール、タイムスタンプ有効ビット数と timestampPeriod を使い、開始・終了とも BOTTOM_OF_PIPE にそろえる。Diligent は QUERY_TYPE_TIMESTAMP のカウンターと周波数を使う。初期化、シェーダー作成、最終CPU読み戻しは区間外。GPU区間にはキューの空きやバリアも含み得る。

8回のウォームアップ後、32回を1区間として9回計測。3構成の実行順を変え6回ずつ起動。以下は1区間のGPU経過時間を32で割った54標本の中央値と90パーセンタイル（µs）。単一フレームの遅延分布ではない。

| API | 構成 | 中央値 | P90 |
|---|---|---:|---:|
| DX12 | Diligent Debug | 10.416 | 10.496 |
| DX12 | D -O0 | 11.040 | 11.072 |
| DX12 | D -O2 | 11.040 | 11.072 |
| Vulkan | Diligent Debug | 9.280 | 9.312 |
| Vulkan | D -O0 | 9.316 | 9.339 |
| Vulkan | D -O2 | 9.315 | 9.338 |

各実行の最終画像は全チャンネル差0。SHA-256 は 81397a4419092545884b526a646e359063b17b421414d3b4bd1065b640a12c62。D -O2 のGPU区間は DX12 で約6.0%、Vulkan で約0.4%長かった。API 内部の変換やメモリ配置などの差を分離していない。CPUの言語差、グラフだけの費用、実アプリの性能はこの数字から断定しない。
