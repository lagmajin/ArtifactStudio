# 実験125〜129　静止画アップスケール 2026-12-15

[事前計画](PLAN.md)に基づく Lab 限定の実測。製品導入は保留。

## 125 基準と局所統計

run.py で生成した640×360の周期チャート（float32 SHA256 cbe572df7dfed7560b18ab39ce3ed414b31b2ad842f15445cb4bdcc7275ed29f）をタイル内で面積縮小し反復。参照Rの3×3最大最小差が0.1超の画素を境界、それ以外を低変動域とした。マスクはタイル内で定義するため継ぎ目の一部は低変動域に入る。すべて同じ不透明SDR入力。誤差は表示変換・クリップ前の全RGB。α誤差は1e-5未満、全値有限。各組合せの全画素を読み戻した。

## 126 AMD と 127 NVIDIA

[FSR 1](https://github.com/GPUOpen-Effects/FidelityFX-FSR) は既存ヘッダーのEASU FP32のみ。RCASなし。[NIS](https://github.com/NVIDIAGameWorks/NVIDIAImageScaling) は公式NVScaler、SDR、sharpness=0。結果はRTX 4070 Ti、D3D12、DXC cs_6_0、RGBA32F。GPU timestampで各方式10回予熱＋50回を2巡、順番を回転。p50/p95は100回を合算したms。単一dispatchとバインドを対象にCPU縮小、同期待ち、読戻し、表示を除外。検査用の初期クリア時に未バインドRTVの効率警告あり。計時外。

|出力・各軸|方式|p50 / p95|全体RMSE|境界|低変動|範囲外成分数|
|---|---|---|---|---|---|---|
|4K 50%|線形|0.289 / 0.307|.124236|.373144|.024294|0|
||EASU|0.354 / 0.360|.115879|.351803|.014077|0|
||NIS|0.379 / 0.388|.120873|.358141|.031348|4103588|
|4K 90%|線形|0.483 / 1.236|.083405|.254815|.002262|0|
||EASU|0.483 / 1.202|.075749|.231481|.000988|0|
||NIS|0.626 / 1.441|.072454|.218025|.013395|2769191|
|8K 50%|線形|1.234 / 1.557|.124278|.373148|.024528|0|
||EASU|1.400 / 1.901|.115899|.351811|.014230|0|
||NIS|1.517 / 2.006|.120916|.358152|.031516|16438736|
|8K 90%|線形|1.894 / 2.551|.083407|.254816|.002331|0|
||EASU|1.860 / 2.871|.075747|.231474|.001061|0|
||NIS|2.118 / 2.979|.072516|.218312|.013205|11185854|

4Kの周期全体と拡大を目視。y=160〜239の1px縦線は50%で全方式とも暗く、90%でも位置によって濃淡が残る。細線の正確さが必要な用途では重大な未解決点。斜線の境界ではEASUは線形よりぼけが少ない。NISは90%の境界で最小誤差だが、低変動域の悪化と域外値で今回の条件に不合格。8K 90%の生値は−0.09276〜1.08161。PNGは表示用にクリップするので生値を優先。8Kの目視、実写、透過合成、高輝度、設定の連続変更、時間安定性、他GPUは未検証。原寸時は復元を省略する設計を想定し未計測。

## 128 Intel と時間方向の入力

[Intel XeSS-SR](https://github.com/intel/xess/blob/main/doc/xess_sr_developer_guide_english.md) のD3D12 context作成、照会14件、破棄が成功。preset 100〜106の推奨入力は次の順。最大は各出力サイズ、最小は各推奨値と一致。

- 4K　1280×720、1670×940、1920×1080、2259×1271、2560×1440、2954×1662、3840×2160
- 8K　2560×1440、3340×1879、3840×2160、4518×2542、5120×2880、5908×3324、7680×4320

XeSSの初期化・推論、[DLSS](https://github.com/NVIDIA-RTX/Streamline/blob/main/docs/ProgrammingGuideDLSS.md) の実行は未検証。静止画にはジッター付きの連続入力や動きベクトルがない。次はカメラと物体の移動量が既知の連番を作り、深度、遮蔽解除、カット時の履歴リセット、初回と定常時の残像を検査する。

## 129 選択条件

画素比例する元処理時間を T、各軸倍率を s、復元時間を U とすると、低解像度で直接生成できる場合の損益分岐は T > U/(1−s²)。EASUは4K/8Kの90%で2.54/9.79 ms、50%で0.47/1.87 ms。p95のばらつきが大きく、わずかな速度差で順位は確定できない。入力と出力の論理容量は16WH(1+s²) byte、NISは係数2面で4096 byte追加。実VRAMピークは未測定。計測用stagingは別。EASUは条件付きプレビュー候補。採用には実エフェクト全段での短縮、透明とHDRの契約、細線を原寸で後合成する方式の検査が必要。

## 再現

既存のx64-Debug-Agent-Clang24SLOC Diligentライブラリ、VS開発環境、Vulkan SDKのDXC、Python、NumPy、OpenCV、Git LFSを使用。ルートから新規準備する例。外部SDKは各配布元の条件に従いローカルだけで使用。XeSS DLL SHA256 251659dd84a3e84de67c886a4186e01f3eca49b00641906fe38bb6b807e5d5b7。

```powershell
$o='output/ImageAlgebraLab/phase125_129'
$l='experiments/ImageAlgebraLab/phase125_129'
git clone --filter=blob:none --sparse https://github.com/NVIDIAGameWorks/NVIDIAImageScaling.git "$o/nis"
git -C "$o/nis" checkout 35e13ba316c98eeecf16f37eae70ce88019911f6
git -C "$o/nis" sparse-checkout set NIS
git clone --filter=blob:none --sparse https://github.com/intel/xess.git "$o/xess"
git -C "$o/xess" checkout de0fb9c1c510661c571164e1418ceca8101dab69
git -C "$o/xess" sparse-checkout set inc bin lib
& "$l/build.ps1"
& "$o/intel.exe"
python "$l/run.py"
```

出力は上記$o配下。解像度と倍率別のlogとPNG（上から参照・線形・EASU・NIS、左が等倍、右が拡大）。binは最終条件で上書き。
