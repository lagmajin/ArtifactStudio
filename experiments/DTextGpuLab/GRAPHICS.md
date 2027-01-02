# グラフィックス描画とバックエンド設定

2026-12-29、Windows x64、GeForce RTX 4070 Ti。独立実験。製品の CMake、DLL 配置、Diligent サブモジュールを変更しない。出力は output/d-gpu/draw 以下。DX12 の実験版は Windows SDK 10.0.26100.0 の x64 ABI を前提とする。

## 使い方

x64 の Visual Studio Community Developer PowerShell からリポジトリのルートで実行する。Python と NumPy、LDC 1.43、Windows SDK の DXC、Vulkan SDK の DXC と spirv-val、lld-link が必要。手元では VULKAN_SDK、VSINSTALLDIR、WindowsSdkVerBinPath を使用。検証には D3D12 Debug Layer と Vulkan Khronos Validation Layer を使う。

    $lab = 'experiments/DTextGpuLab'
    python "$lab/build_draw.py" dx --system
    python "$lab/build_draw.py" dx --agility temp/agilitysdk-1.621.0
    python "$lab/build_draw.py" vk --list
    python "$lab/build_draw.py" vk --device '+VK_EXT_memory_budget,?VK_EXT_debug_marker,-VK_KHR_maintenance1' --validate
    python "$lab/build_draw.py" vk --reflect --validate

[設定例](draw-profile.json) の変更を保存して使う場合は次の形にする。

    python "$lab/build_draw.py" dx --profile "$lab/draw-profile.json"
    python "$lab/build_draw.py" vk --profile "$lab/draw-profile.json"

### DX12

既定は Windows 標準。--agility には信頼できる展開済み Microsoft.Direct3D.D3D12 パッケージのルートを指定する。プロファイル内のパスは JSON 所在地が基準。--system はプロファイルの SDK 指定を上書きする。ヘッダーから SDK バージョンを読み、実験 EXE 専用のサブディレクトリに x64 D3D12Core.dll と利用可能なら d3d12SDKLayers.dll を配置する。生成した小さな D モジュールから D3D12SDKVersion と D3D12SDKPath をエクスポートする。標準版と SDK 別の EXE を起動時に選択する。実行中のデバイス差し替えは行わない。

実際にロードした DLL の絶対パスを表示する。比較テストでは標準と Agility 621 の両方で描画し、621 のパスと画素一致を検証した。存在しないパッケージはエラー。標準版と621版の両方がキャッシュ済みなら切替時の D コンパイルは不要。新しい SDK で追加された個別の Device インターフェースは未実装。

### Vulkan

--instance と --device は別指定。+ は必須、? は任意、- は無効。JSON では required、optional、off を使う。同一リストの二重指定はエラー。CLI が指定されたリストを上書きする。無効は拡張名を作成時リストから外す意味で、コアに昇格した機能の禁止は行わない。新しいプロセスでデバイスを再作成して反映する。直接 EXE を実行する場合も DRAW_VK_INSTANCE、DRAW_VK_DEVICE に同じ形式を指定できる。

- [vkoptions.d](vkoptions.d) で拡張の列挙、必須・任意の判定、作成情報への反映を行う。試験では VK_EXT_debug_utils をインスタンスに指定し、VK_EXT_memory_budget の有効時だけ物理デバイスのヒープ予算を取得した。
- --reflect の SPIR-V が宣言する SPV_GOOGLE_hlsl_functionality1 と SPV_GOOGLE_user_type に対応する2拡張は自動追加。明示的な無効指定との競合はデバイス作成前に拒否する。
- 拡張名の登録以外に独自の feature 構造体や関数ロードが必要な場合は個別実装が必要。汎用の拡張依存解決は未実装。64指定、列挙1024件、先頭の物理デバイスを前提とする。負の高さのビューポートには Vulkan 1.1 を使用する。

## Diligent との比較

    python "$lab/compare_draw.py" --agility temp/agilitysdk-1.621.0

既存の out/build/x64-Debug-WideSlocTrial の Ninja ファイルからコンパイル設定と Diligent 静的ライブラリを取得する。[参照コード](diligent_draw.cpp) は Artifact の UI を起動せず、既存 Diligent で同じシーンを描く独立した C++ プログラム。実製品のテキスト描画全体とは範囲が異なる。手元の Clang Wide SLoc と vcpkg の場所は test_draw.py に記載。Agility パッケージがない場合は --agility を省くと標準版のみ比較する。

[共通描画命令](drawcommands.d) と [DX12](drawdx.d)・[Vulkan](drawvk.d) で、頂点・インデックス・定数バッファ、VS/PS、グラフィックスパイプライン、線形クランプサンプラー、色とαの別ブレンド、RGBA8 描画先を使用する。同一 API では同じバイナリを入力し、Diligent 内のバインド位置の再割当を許容。DXIL は既存 Diligent 内のバリデータに合わせて Windows SDK の DXC で生成。Vulkan の Y 変換はビューポートで一度だけ行う。

上段左は Draw、右は DrawIndexed、下段4個は DrawInstanced。1フレームで透明クリアと3回の描画を行う。静的入力、960×540、深度なし、MSAAなし。6回のプロセス起動を各条件で順序を入れ替えて実施。起動ごとに8枚ウォームアップ後、32枚×9バッチを計時。完了待ちを含む経過時間を32で割り、54標本の中央値を取った。初期化、ビルド、転送準備、最終読み戻し、画面表示を除外。検証レイヤーの試験は別実行。DX12 の計時は標準ランタイムを使用。

| API | Diligent Debug | D -O0 | D -O2 |
|---|---:|---:|---:|
| DX12 | 13.17 µs | 11.36 µs | 11.31 µs |
| Vulkan | 14.74 µs | 9.44 µs | 9.42 µs |

各プロセス最終フレームの全RGBA8値が一致。SHA-256 は 1d9146f46fa8e00026fcd97503bee09bf8bc2132b1483bd9512941d2248465ef。生の測定値と範囲は output/d-gpu/draw/results.json。Diligent は DILIGENT_DEBUG と DILIGENT_DEVELOPMENT 有効、D は固定レイアウトの専用処理。汎用の状態管理、検証、同期方法、メモリ配置などが違う。言語や Release 版の速度差、GPU 単独時間、表示 FPS、実アプリの優劣を示す試験ではない。
