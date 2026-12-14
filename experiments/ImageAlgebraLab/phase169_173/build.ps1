param()
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
$root=(Resolve-Path "$lab/../../..").Path
$b="$root/out/build/x64-Debug-Agent-Clang24SLOC"
$pix="$b/WinPixEventRuntime/bin/x64"
$out="$root/output/ImageAlgebraLab/phase169_173"
New-Item -ItemType Directory -Force $out | Out-Null
if(!$env:VSCMD_VER){
    & 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
}
$libs=(Get-ChildItem "$b/libs/DiligentEngine/DiligentCore" -Recurse -Filter *.lib).FullName
$old=$env:PATH
Push-Location $out
try {
    $env:PATH="$pix;$env:VULKAN_SDK/Bin;$old"
    python -B "$lab/generate.py"
    $dxc="$env:VULKAN_SDK/Bin/dxc.exe"
    foreach($entry in 'Detect','Expand'){
        & $dxc -E $entry -T cs_6_0 -O3 -Gis -Fo "$entry.dxil" "$lab/Dirty.hlsl"
    }
    & $dxc -E TileCS -T cs_6_0 -O3 -Gis -DX=16 -DEFFECT=0 -Fo full.dxil "$lab/../phase93_98/Local.hlsl"
    & $dxc -E TileCS -T cs_6_0 -O3 -Gis -DX=16 -DEFFECT=0 -Fo partial.dxil dark.hlsl
    & $dxc -E PairCS -T cs_6_0 -O3 -Gis -DSKIP=1 -Fo lit.dxil lit.hlsl
    & $dxc -E PairCS -T cs_6_0 -O3 -Gis -DSKIP=1 -Fo skip.dxil "$lab/../phase161_165/Cached.hlsl"
    $flags=@('/std:c++latest','/O2','/EHsc','/MDd','/DPLATFORM_WIN32=1','/DNOMINMAX','/DDILIGENT_DEBUG','/DDILIGENT_DEVELOPMENT','/DD3D12_SUPPORTED=1','/DVULKAN_SUPPORTED=1','/DUSE_D3D12_LOADER=1','/DDILIGENT_ENABLE_D3D_NVAPI','/DDILIGENT_USE_PIX','/DDEBUG')
    & V:/clang-sloc/build/bin/clang-cl.exe @flags "/I$lab" "/I$lab/../include" "/I$root/libs/DiligentEngine/DiligentCore" probe.cpp /Fe:probe.exe /link @libs "$pix/WinPixEventRuntime.lib" "$b/_deps/nvapi-src/amd64/nvapi64.lib" dxgi.lib dxguid.lib d3d12.lib d3dcompiler.lib user32.lib shell32.lib ole32.lib advapi32.lib comdlg32.lib
} finally { Pop-Location; $env:PATH=$old }
