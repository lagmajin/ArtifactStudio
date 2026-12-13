# 実験58　DiligentEngineのComputeコマンド記録

2026-12-14　[計画](Plan.md)・[アダプター](../include/iae/diligent/Record.hpp)・[記録テスト](test.cpp)・[シェーダー](Record.hlsl)

[計画ライブラリ](../library/README.md)の利用側でDiligentCoreをインクルードパスに追加する。バックエンドとプラットフォームは利用側で設定する。WindowsではNOMINMAXを定義。計画用のターゲットには依存を加えていない。

```cpp
#include <iae/diligent/Record.hpp>

bool encode(Diligent::IDeviceContext& context, const iae::FrameRequest& request,
            const iae::Profiles& profiles, const iae::diligent::Resources& bindings) {
    iae::FramePlan plan;
    if (!iae::planFrame(request, profiles, plan)) return false;
    const auto& key = request.current.key;
    return iae::diligent::record(context, plan, key.width, key.height, bindings);
}
```

## 呼び出し契約

- PSO、SRB、テクスチャ、16バイトの更新可能なUSAGE_DEFAULT定数バッファを初期化時に用意する。各SRBのAreaに同じバッファを設定。オフセットは16×16グループ単位。Paramsは呼出側が別途更新する。
- 付属HLSLは30〜33の固定グラフ専用。半径2、RGBA32F、clamp、固定前景による省略なし。Panel、Frame、Gain、Stageを計画と一致させる。別のグラフでは対応するPSOとSRBを渡す。
- ReferenceはComposeCSでBackgroundから中間Outputを生成し、ShadeCSで中間をCurrentとして読む。Whole、Partial、Envelope、CopyはFusedCSで最終Outputに書く。Copyは同じ寸法・形式の異なる単一ミップ2Dテクスチャを指定し、出力SRBも必ずそのコピー先に結び付ける。更新0件でもコピーする。
- 記録前に範囲、重複、タイル数、必須ポインタを確認する。SRB内の実リソース、形式や容量は検査しない。リソース状態を追跡できるコンテキストで自動遷移を利用する。共有リソースの排他、キュー間同期、提出、寿命、完了後の履歴確定は利用側の責務。trueは記録手順の終了を表し、デバイス実行成功を保証しない。
- 明示的なフレーム中のヒープ確保、フェンス生成、CPU待機、読戻しは追加していない。矩形ごとにUpdateBufferとCommitShaderResourcesを発行する。ドライバー内部の確保・性能は未測定。重複検査は最大128矩形の組合せ。

## 確認範囲

PowerShellで `& ./experiments/ImageAlgebraLab/phase58/verify.ps1` を実行。実DiligentCoreヘッダーでコンパイルし、模擬コンテキストで順序・領域・不正入力の拒否を検査。DXCで3エントリーをDXILとSPIR-Vに変換しspirv-valを通した。従来のVulkan用3エントリーも別途再コンパイルし、実験34〜37の保存済みSPIR-VとSHA-256が一致した。実Diligentデバイスでの実行、GPU出力一致と速度、製品統合は未検証。
