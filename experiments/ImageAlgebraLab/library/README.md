# Image Algebra Engine　実行計画ライブラリ試作版

[実験58の任意依存アダプター](../phase58/README.md)でDiligentEngineへのコマンド記録を検査した。計画だけを使う場合はDiligentEngine不要。

2026-12-14　[公開ヘッダー](../include/iae/ImageAlgebra.hpp)・[利用例と検査](consumer.cpp)・[評価計画](Plan.md)

親リポジトリ内のヘッダー専用ターゲット。利用側が明示的に取り込む。製品のレンダーパス、自動起動、GPUリソース管理は含まない。C++20以上を要求し、開発時はC++26相当のclang-cl /std:c++latestで確認した。

```cmake
# 親プロジェクトのルートから。my_renderer は既存の利用ターゲット名に置き換える。
include(experiments/ImageAlgebraLab/library/ImageAlgebra.cmake)
target_link_libraries(my_renderer PRIVATE ImageAlgebra::Planning)
```

CMakeを使わない場合は experiments/ImageAlgebraLab/include をインクルードパスに追加。Windowsではmin/maxマクロを導入しない設定を使う。

```cpp
#include <iae/ImageAlgebra.hpp>

bool prepare(const iae::FrameRequest& request, const iae::Profiles& profiles,
             iae::FramePlan& output) {
    return iae::planFrame(request, profiles, output);
}
```

## 呼び出し契約

- 成功時だけoutputを使う。領域は左上原点の半開矩形。入力は画素、work.groupsの先頭count件は16×16タイル単位。端の余剰スレッドは出力範囲を検査。失敗時は寸法・半径を確認する。
- 履歴は呼び出し側所有。完了フェンスを確認した出力だけをpreviousとして渡す。初回・失効時はpreviousOutputをfalseにする。背景、入力ID、演算、出力世代は非ゼロ。演算世代には半径、固定前景、色空間、同時刻編集、変更モデルを含める。
- 対象は単一矩形とclamp境界の有限支持フィルター。StaticInteriorは同一画面座標の中身が不変の場合だけ。移動する画像はAnimatedInterior。依存範囲が不明ならGlobal。固定前景は独立した左側全高のOverに限り、αが厳密に1のときだけ下層を省略する。
- Profilesはデバイス・グラフ・解像度ごとの検証済みp95時間。配列順は[TemporalPlan](../include/iae/TemporalPlan.hpp)のPath列挙順、被覆区分はcoverage参照。未測定は0、基準欠損は全面Reference。候補の画質保証は呼び出し側の責務。複数段の中間画像更新を伴うTwoはこの入口から除外した。
- ReferenceとWholeは全面。PartialとEnvelopeは書き込み可能な前回出力に反映する。Copyは前回出力を別の出力にコピーしてから更新する。countが0でもCopyのコピーは必要。計画はGPU命令を発行しない。
- [MaskReuse](../include/iae/MaskReuse.hpp)は独立したマスク要約の使い分け。マスク変更時には出力履歴も失効させる。移動ワイプは[buildWipe](../include/iae/CoveredDamage.hpp)を使う。円、グループサイズ切替、実験用シェーダーは検証用に各実験ディレクトリに残した。

## 検証

親ルートから PowerShell 7.4以降で `& ./experiments/ImageAlgebraLab/library/verify.ps1` を実行。各ヘッダーの単独構文検査、2翻訳単位リンク、履歴・所有権・包括矩形、従来のCPU検算5本を実施する。成果物はoutput/ImageAlgebraLab/library。GPUデバイスや製品のリンクは不要。CMakeの製品ターゲットへの接続と実機での製品動作は未検証。
