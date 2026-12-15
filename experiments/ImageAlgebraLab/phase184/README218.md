# ImageAlgebraLab 218 — 経路選択の校正
既存の phase184 に追加。旧呼び出しは0.90を維持。新しい第6引数は閾値 [0,1]。
実験217の式を使用し、固定費はケース0、傾きはケース2と3の原点補正後の傾きの中央値、
全面費用は3ケースの中央値。入力不正・測定欠落・非正傾斜は停止。全被覆は常に全面。
D3D12環境でリポジトリ直下から次を実行する。

    $p = "experiments/ImageAlgebraLab/phase184"
    python "$p/test218.py"
    & "$p/build.ps1"
    python "$p/calibrate218.py"

output/ImageAlgebraLab/phase184/cal218-幅.json の p50_ms, p95_ms は
[全面, 部分, 自動]。部分は65535タイル以下でmode 3、それ以外はmode 5。
regretは同じ測定の固定方式2列からの推定で自動選択のCPU費用を含まない。
adaptive_p95_ratio はmode 4の実測を使用。各プロセスでウォームアップ後に
2×20フレームを測る。校正は実験起動ごとに行い製品には保存しない。
LinuxでPython模擬試験4件とprobeから抜いた閾値処理のC++境界80件・異常6件が通過。
D3D12ビルド・GPU時間・画像一致は未検証。実機の採否はPlan218.md参照。
