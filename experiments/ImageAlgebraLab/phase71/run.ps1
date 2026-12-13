param([switch]$Full,[switch]$Control)
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
$root=(Resolve-Path "$lab/../../..").Path
$b="$root/out/build/x64-Debug-Agent-Clang24SLOC"
$pix="$b/WinPixEventRuntime/bin/x64"
$out="$root/output/ImageAlgebraLab/phase71"
if($Control){$out="$root/output/ImageAlgebraLab/phase74"}
$modes=if($Control){2,3}else{0,1,2}

New-Item -ItemType Directory -Force $out | Out-Null
if(!$env:VSCMD_VER){
    & 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
}
$libs=(Get-ChildItem "$b/libs/DiligentEngine/DiligentCore" -Recurse -Filter *.lib).FullName
$old=$env:PATH
Push-Location $out
try {
    $env:PATH="$pix;$env:VULKAN_SDK/Bin;$old"
    foreach($e in 'ComposeCS','ShadeCS','FusedCS'){
        & "$env:VULKAN_SDK/Bin/dxc.exe" -E $e -T cs_6_0 -O3 -Gis -Fo "$e.dxil" "$lab/../phase58/Record.hlsl"
    }
    python -B "$lab/generate.py"
    $flags=@('/std:c++latest','/O2','/EHsc','/MDd','/DPLATFORM_WIN32=1','/DNOMINMAX','/DDILIGENT_DEBUG','/DDILIGENT_DEVELOPMENT','/DD3D12_SUPPORTED=1','/DVULKAN_SUPPORTED=1','/DUSE_D3D12_LOADER=1','/DDILIGENT_ENABLE_D3D_NVAPI','/DDILIGENT_USE_PIX','/DDEBUG')
    & V:/clang-sloc/build/bin/clang-cl.exe @flags "/I$lab/../include" "/I$root/libs/DiligentEngine/DiligentCore" adaptive.cpp /Fe:probe.exe /link @libs "$pix/WinPixEventRuntime.lib" "$b/_deps/nvapi-src/amd64/nvapi64.lib" dxgi.lib dxguid.lib d3d12.lib d3dcompiler.lib user32.lib shell32.lib ole32.lib advapi32.lib comdlg32.lib
    foreach($mode in $modes){
        .\probe.exe 257 131 60 0 $mode > "small-$mode.txt"
    }
    if($Full){
        $checks=12
        foreach($w in 3840,7680){
            foreach($mode in $modes){
                .\probe.exe $w ($w*9/16) $checks 0 $mode > "check-$mode-$w.txt"
            }
            foreach($run in 1,2){
                $order=$modes.Clone()
                if($run -eq 2){[array]::Reverse($order)}
                foreach($mode in $order){
                    .\probe.exe $w ($w*9/16) 230 1 $mode > "time-$mode-$w-$run.txt"
                    Write-Output "done $w $mode $run"
                }
            }
        }
    }
} finally { Pop-Location; $env:PATH=$old }
