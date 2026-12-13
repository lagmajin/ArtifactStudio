param([switch]$Full)
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
$root=(Resolve-Path "$lab/../../..").Path
$b="$root/out/build/x64-Debug-Agent-Clang24SLOC"
$pix="$b/WinPixEventRuntime/bin/x64"
$out="$root/output/ImageAlgebraLab/phase75"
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
    $compile=foreach($e in 'ComposeCS','ShadeCS','FusedCS','FixedCS0','FixedCS1','PlanarCS0','PlanarCS1'){
        $entry=$e -replace '[01]$',''
        $source=if($entry -eq $e){"$lab/../phase58/Record.hlsl"}else{"fixed$($e[-1]).hlsl"}
        $timer=[System.Diagnostics.Stopwatch]::StartNew()
        & "$env:VULKAN_SDK/Bin/dxc.exe" -E $entry -T cs_6_0 -O3 -Gis -Fo "$e.dxil" $source
        $timer.Stop()
        [pscustomobject]@{name=$e;ms=$timer.Elapsed.TotalMilliseconds;bytes=(Get-Item "$e.dxil").Length}
    }
    $compile | ConvertTo-Json | Set-Content compile.json -Encoding utf8NoBOM
    $flags=@('/std:c++latest','/O2','/EHsc','/MDd','/DPLATFORM_WIN32=1','/DNOMINMAX','/DDILIGENT_DEBUG','/DDILIGENT_DEVELOPMENT','/DD3D12_SUPPORTED=1','/DVULKAN_SUPPORTED=1','/DUSE_D3D12_LOADER=1','/DDILIGENT_ENABLE_D3D_NVAPI','/DDILIGENT_USE_PIX','/DDEBUG')
    & V:/clang-sloc/build/bin/clang-cl.exe @flags "/I$lab/../include" "/I$root/libs/DiligentEngine/DiligentCore" special.cpp /Fe:probe.exe /link @libs "$pix/WinPixEventRuntime.lib" "$b/_deps/nvapi-src/amd64/nvapi64.lib" dxgi.lib dxguid.lib d3d12.lib d3dcompiler.lib user32.lib shell32.lib ole32.lib advapi32.lib comdlg32.lib
    foreach($animated in 0,1){
        .\probe.exe 257 131 60 0 $animated > "small-$animated.txt"
        if($Full){
            foreach($w in 3840,7680){
                .\probe.exe $w ($w*9/16) 8 0 $animated > "check-$animated-$w.txt"
                foreach($run in 1,2){
                    .\probe.exe $w ($w*9/16) 230 1 $animated > "time-$animated-$w-$run.txt"
                }
            }
        }
    }
} finally { Pop-Location; $env:PATH=$old }
