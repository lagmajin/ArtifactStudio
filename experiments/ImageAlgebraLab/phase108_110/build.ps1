param([switch]$Spatial)
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
$root=(Resolve-Path "$lab/../../..").Path
$b="$root/out/build/x64-Debug-Agent-Clang24SLOC"
$pix="$b/WinPixEventRuntime/bin/x64"
$out="$root/output/ImageAlgebraLab/phase108_110"
if($Spatial){$out="$out/spatial"}
New-Item -ItemType Directory -Force $out | Out-Null
if(!$env:VSCMD_VER){
    & 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
}
$libs=(Get-ChildItem "$b/libs/DiligentEngine/DiligentCore" -Recurse -Filter *.lib).FullName
$old=$env:PATH
Push-Location $out
try {
    $env:PATH="$pix;$env:VULKAN_SDK/Bin;$old"
    python -B "$lab/generate.py" ([int]$Spatial.IsPresent)
    $counts=17,17,17,15,13,9,5,3,2
    foreach($pair in 0..2){
        $effect=@(0,3,4)[$pair]
        foreach($i in 0..8){
            $entry=if($i -lt 3){@('ExpandedCS','SharedCS','PairCS')[$i]}else{'PreviewCS'}
            $sx=1; $sy=1; $taps=$counts[$i]
            if($Spatial){
                $sx=@(1,1,1,2,1,2,3,4,8)[$i]
                $sy=@(1,1,1,1,2,2,3,4,8)[$i]
                $taps=17
            }
            & "$env:VULKAN_SDK/Bin/dxc.exe" -E $entry -T cs_6_0 -O3 -Gis "-DEFFECT=$effect" "-DTAPS=$taps" "-DSX=$sx" "-DSY=$sy" -Fo "$pair-$i.dxil" "$lab/Preview.hlsl"
            if($LASTEXITCODE){throw "shader $pair-$i"}
        }
    }
    $flags=@('/std:c++latest','/O2','/EHsc','/MDd','/DPLATFORM_WIN32=1','/DNOMINMAX','/DDILIGENT_DEBUG','/DDILIGENT_DEVELOPMENT','/DD3D12_SUPPORTED=1','/DVULKAN_SUPPORTED=1','/DUSE_D3D12_LOADER=1','/DDILIGENT_ENABLE_D3D_NVAPI','/DDILIGENT_USE_PIX','/DDEBUG')
    & V:/clang-sloc/build/bin/clang-cl.exe @flags "/I$lab" "/I$lab/../include" "/I$root/libs/DiligentEngine/DiligentCore" "$lab/probe.cpp" /Fe:probe.exe /link @libs "$pix/WinPixEventRuntime.lib" "$b/_deps/nvapi-src/amd64/nvapi64.lib" dxgi.lib dxguid.lib d3d12.lib d3dcompiler.lib user32.lib shell32.lib ole32.lib advapi32.lib comdlg32.lib
} finally { Pop-Location; $env:PATH=$old }
