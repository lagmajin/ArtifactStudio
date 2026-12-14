$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
$root=(Resolve-Path "$lab/../../..").Path
$b="$root/out/build/x64-Debug-Agent-Clang24SLOC"
$pix="$b/WinPixEventRuntime/bin/x64"
$out="$root/output/ImageAlgebraLab/phase125_129"


New-Item -ItemType Directory -Force $out | Out-Null
if(!$env:VSCMD_VER){
    & 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
}
$libs=(Get-ChildItem "$b/libs/DiligentEngine/DiligentCore" -Recurse -Filter *.lib).FullName
$old=$env:PATH
Push-Location $out
try {
    $env:PATH="$pix;$env:VULKAN_SDK/Bin;$old"
    if((Get-AuthenticodeSignature ./xess/bin/libxess.dll).Status -ne 'Valid'){throw 'XeSS signature'}
    Copy-Item ./xess/bin/libxess.dll . -Force
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc /MD /Ixess/inc "$lab/Intel.cpp" /Fe:intel.exe /link d3d12.lib xess/lib/libxess.lib
    python -B "$lab/generate.py"
    $dxc="$env:VULKAN_SDK/Bin/dxc.exe"
    foreach($i in 0..1){
        & $dxc -E main -T cs_6_0 -O3 "-DAMD=$i" -I "$root/Artifact/shaders/ffx-fsr" -Fo "$i.dxil" "$lab/Scale.hlsl"
    }
    & $dxc -E main -T cs_6_0 -O3 -Fo 2.dxil nis/NIS/NIS_Main.hlsl
    $flags=@('/std:c++latest','/O2','/EHsc','/MDd','/DPLATFORM_WIN32=1','/DNOMINMAX','/DDILIGENT_DEBUG','/DDILIGENT_DEVELOPMENT','/DD3D12_SUPPORTED=1','/DVULKAN_SUPPORTED=1','/DUSE_D3D12_LOADER=1','/DDILIGENT_ENABLE_D3D_NVAPI','/DDILIGENT_USE_PIX','/DDEBUG')
    & V:/clang-sloc/build/bin/clang-cl.exe @flags /Inis/NIS "/I$lab" "/I$lab/../include" "/I$root/libs/DiligentEngine/DiligentCore" probe.cpp /Fe:probe.exe /link @libs "$pix/WinPixEventRuntime.lib" "$b/_deps/nvapi-src/amd64/nvapi64.lib" dxgi.lib dxguid.lib d3d12.lib d3dcompiler.lib user32.lib shell32.lib ole32.lib advapi32.lib comdlg32.lib
} finally { Pop-Location; $env:PATH=$old }
