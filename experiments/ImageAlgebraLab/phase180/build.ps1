param()
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
$root=(Resolve-Path "$lab/../../..").Path
$b="$root/out/build/x64-Debug-Agent-Clang24SLOC"
$pix="$b/WinPixEventRuntime/bin/x64"
$out="$root/output/ImageAlgebraLab/phase180"
New-Item -ItemType Directory -Force $out | Out-Null
if(!$env:VSCMD_VER){
    & 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
}
$libs=(Get-ChildItem "$b/libs/DiligentEngine/DiligentCore" -Recurse -Filter *.lib).FullName
$old=$env:PATH
Push-Location $out
try {
    $env:PATH="$pix;$env:VULKAN_SDK/Bin;$old"
    # dark.hlsl and lit.hlsl are produced by the phase169_173 generator chain
    python -B "$lab/../phase169_173/generate.py"
    Copy-Item "$lab/probe.cpp" "$out/probe.cpp" -Force
    $dxc="$env:VULKAN_SDK/Bin/dxc.exe"
    & $dxc -E RectExpand -T cs_6_0 -O3 -Gis -Fo rect.dxil "$lab/Rect.hlsl"
    & $dxc -E Detect -T cs_6_0 -O3 -Gis -Fo detect.dxil "$lab/../phase169_173/Dirty.hlsl"
    & $dxc -E Expand -T cs_6_0 -O3 -Gis -Fo expand.dxil "$lab/../phase169_173/Dirty.hlsl"
    & $dxc -E TileCS -T cs_6_0 -O3 -Gis -DX=16 -DEFFECT=0 -Fo full.dxil "$lab/../phase93_98/Local.hlsl"
    & $dxc -E TileCS -T cs_6_0 -O3 -Gis -DX=16 -DEFFECT=0 -Fo partial.dxil dark.hlsl
    & $dxc -E PairCS -T cs_6_0 -O3 -Gis -DSKIP=1 -Fo lit.dxil lit.hlsl
    & $dxc -E PairCS -T cs_6_0 -O3 -Gis -DSKIP=1 -DX=32 -DH=8 -Fo fuse32x8.dxil "$lab/../phase176/FusedTile.hlsl"
    & $dxc -E PairCS -T cs_6_0 -O3 -Gis -DSKIP=1 -DDIRECTGLOW=1 -DX=32 -DH=16 -Fo fusedirect32x16.dxil "$lab/../phase176/FusedTile.hlsl"
    & $dxc -E PairCS -T cs_6_0 -O3 -Gis -DSKIP=1 -DNOGLOW -DX=16 -DH=16 -Fo noglow.dxil "$lab/../phase176/FusedTile.hlsl"
    & $dxc -E PairCS -T cs_6_0 -O3 -Gis -DSKIP=1 -DNOUNSHARP -DX=16 -DH=16 -Fo nounsharp.dxil "$lab/../phase176/FusedTile.hlsl"
    & $dxc -E PairCS -T cs_6_0 -O3 -Gis -DSKIP=1 -DLOADONLY -DX=16 -DH=16 -Fo loadonly.dxil "$lab/../phase176/FusedTile.hlsl"
    & $dxc -E TileCS -T cs_6_0 -O3 -Gis -DX=16 -DEFFECT=0 -DBLURLOADONLY -Fo blurload.dxil "$lab/BlurStage.hlsl"
    & $dxc -E TileCS -T cs_6_0 -O3 -Gis -DX=16 -DEFFECT=0 -DBLURROWONLY -Fo blurrow.dxil "$lab/BlurStage.hlsl"
    & $dxc -E TileCS -T cs_6_0 -O3 -Gis -DX=32 -DH=16 -DEFFECT=0 -Fo blurwide.dxil "$lab/BlurStage.hlsl"
    & $dxc -E TileCS -T cs_6_0 -O3 -Gis -DX=16 -DH=32 -DEFFECT=0 -Fo blurwide2.dxil "$lab/BlurStage.hlsl"
    & $dxc -E PairCS -T cs_6_0 -O3 -Gis -DSKIP=1 -Fo skip.dxil "$lab/../phase161_165/Cached.hlsl"
    # predicate based variants: the tile grid is dispatched directly and each thread
    # tests a per tile flag, so the 65535 group limit of the indirect path does not apply
    python -B "$lab/../phase175/generate.py"
    & $dxc -E RectExpand -T cs_6_0 -O3 -Gis -Fo rectflag.dxil RectFlag.hlsl
    & $dxc -E TileCS -T cs_6_0 -O3 -Gis -DX=16 -DEFFECT=0 -Fo flagpartial.dxil FlagDark.hlsl
    & $dxc -E PairCS -T cs_6_0 -O3 -Gis -DSKIP=1 -Fo flaglit.dxil FlagLit.hlsl
    Start-Sleep -Milliseconds 500
    $flags=@('/std:c++latest','/O2','/EHsc','/MDd','/DPLATFORM_WIN32=1','/DNOMINMAX','/DDILIGENT_DEBUG','/DDILIGENT_DEVELOPMENT','/DD3D12_SUPPORTED=1','/DVULKAN_SUPPORTED=1','/DUSE_D3D12_LOADER=1','/DDILIGENT_ENABLE_D3D_NVAPI','/DDILIGENT_USE_PIX','/DDEBUG')
    & V:/clang-sloc/build/bin/clang-cl.exe @flags "/I$lab" "/I$lab/../include" "/I$root/libs/DiligentEngine/DiligentCore" "$lab/probe.cpp" /Fe:probe.exe /link @libs "$pix/WinPixEventRuntime.lib" "$b/_deps/nvapi-src/amd64/nvapi64.lib" dxgi.lib dxguid.lib d3d12.lib d3dcompiler.lib user32.lib shell32.lib ole32.lib advapi32.lib comdlg32.lib
} finally { Pop-Location; $env:PATH=$old }
