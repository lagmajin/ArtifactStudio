param()
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
$root=(Resolve-Path "$lab/../../..").Path
$b="$root/out/build/x64-Debug-Agent-Clang24SLOC"
$pix="$b/WinPixEventRuntime/bin/x64"
$out="$root/output/ImageAlgebraLab/phase111_113"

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
    $entries='ExpandedCS','SharedCS','PairCS','LinearCS','LinearCS','ReconstructCS','ReconstructCS','ReconstructCS','ReconstructCS','LowCS','LowCS'
    foreach($pair in 0..2){
        $effect=@(0,3,4)[$pair]
        foreach($i in 0..10){
            $side=if($i%2 -eq 0){8}else{9}
            $guard=[int]($i -eq 7 -or $i -eq 8)
            & "$env:VULKAN_SDK/Bin/dxc.exe" -E $entries[$i] -T cs_6_0 -O3 -Gis "-DEFFECT=$effect" "-DSIDE=$side" "-DGUARD=$guard" -Fo "$pair-$i.dxil" "$lab/Upscale.hlsl"
            if($LASTEXITCODE){throw "shader $pair-$i"}
        }
    }
    $flags=@('/std:c++latest','/O2','/EHsc','/MDd','/DPLATFORM_WIN32=1','/DNOMINMAX','/DDILIGENT_DEBUG','/DDILIGENT_DEVELOPMENT','/DD3D12_SUPPORTED=1','/DVULKAN_SUPPORTED=1','/DUSE_D3D12_LOADER=1','/DDILIGENT_ENABLE_D3D_NVAPI','/DDILIGENT_USE_PIX','/DDEBUG')
    & V:/clang-sloc/build/bin/clang-cl.exe @flags "/I$lab" "/I$lab/../include" "/I$root/libs/DiligentEngine/DiligentCore" probe.cpp /Fe:probe.exe /link @libs "$pix/WinPixEventRuntime.lib" "$b/_deps/nvapi-src/amd64/nvapi64.lib" dxgi.lib dxguid.lib d3d12.lib d3dcompiler.lib user32.lib shell32.lib ole32.lib advapi32.lib comdlg32.lib
} finally { Pop-Location; $env:PATH=$old }
