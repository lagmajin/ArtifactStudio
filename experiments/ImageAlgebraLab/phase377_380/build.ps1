param()
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
$root=(Resolve-Path "$lab/../../..").Path
$b="$root/out/build/x64-Debug-Agent-Clang24SLOC"
$pix="$b/WinPixEventRuntime/bin/x64"
$out="$root/output/ImageAlgebraLab/phase377_380"
New-Item -ItemType Directory -Force $out | Out-Null
if(!$env:VSCMD_VER){
    & 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
}
$libs=(Get-ChildItem "$b/libs/DiligentEngine/DiligentCore" -Recurse -Filter *.lib).FullName
$old=$env:PATH
Push-Location $out
try {
    $env:PATH="$pix;$env:VULKAN_SDK/Bin;$old"
    $dxc="$env:VULKAN_SDK/Bin/dxc.exe"
    & $dxc -E TileSum    -T cs_6_0 -O3 -Gis -Fo tilesum.dxil "$lab/tilesum.hlsl"
    & $dxc -E TileSumArea -T cs_6_0 -O3 -Gis -Fo tilearea.dxil "$lab/tilearea.hlsl"
    & $dxc -E Reduce     -T cs_6_0 -O3 -Gis -Fo reduce.dxil  "$lab/reduce.hlsl"
    & $dxc -E Apply      -T cs_6_0 -O3 -Gis -Fo apply.dxil   "$lab/apply.hlsl"
    Start-Sleep -Milliseconds 500
    $flags=@('/std:c++latest','/O2','/EHsc','/MDd','/DPLATFORM_WIN32=1','/DNOMINMAX','/DDILIGENT_DEBUG','/DDILIGENT_DEVELOPMENT','/DD3D12_SUPPORTED=1','/DVULKAN_SUPPORTED=1','/DUSE_D3D12_LOADER=1','/DDILIGENT_ENABLE_D3D_NVAPI','/DDILIGENT_USE_PIX','/DDEBUG')
    # the rectangle aggregated probe
    Copy-Item "$lab/probe.cpp" "$out/probe.cpp" -Force
    & V:/clang-sloc/build/bin/clang-cl.exe @flags "/I$lab" "/I$lab/../include" "/I$root/libs/DiligentEngine/DiligentCore" "$lab/probe.cpp" /Fe:probe.exe /link @libs "$pix/WinPixEventRuntime.lib" "$b/_deps/nvapi-src/amd64/nvapi64.lib" dxgi.lib dxguid.lib d3d12.lib d3dcompiler.lib user32.lib shell32.lib ole32.lib advapi32.lib comdlg32.lib
    # the incrementally updated probe
    Copy-Item "$lab/probe_update.cpp" "$out/probe_update.cpp" -Force
    & V:/clang-sloc/build/bin/clang-cl.exe @flags "/I$lab" "/I$lab/../include" "/I$root/libs/DiligentEngine/DiligentCore" "$lab/probe_update.cpp" /Fe:probe_update.exe /link @libs "$pix/WinPixEventRuntime.lib" "$b/_deps/nvapi-src/amd64/nvapi64.lib" dxgi.lib dxguid.lib d3d12.lib d3dcompiler.lib user32.lib shell32.lib ole32.lib advapi32.lib comdlg32.lib
} finally { Pop-Location; $env:PATH=$old }
