$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
& 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
$out=Join-Path $lab '../../../output/ImageAlgebraLab/phase3/crossover'
New-Item -ItemType Directory -Force $out | Out-Null
Push-Location $out
try {
    $s=(Get-Content ../precision/precise.hlsl -Raw).Replace('0.65*z.x+0.35*z.x*z.x','z.x+.015*sin(6*z.x+.1*float(i))')
    if(!$s.Contains('sin(')){throw 'field not specialized'}
    [IO.File]::WriteAllText((Join-Path $out 'sine.hlsl'),$s)
    foreach($e in Get-Content ../entries.txt){
        & "$env:VULKAN_SDK/Bin/dxc.exe" -T cs_6_0 -E $e -O3 -spirv -fvk-u-shift 1 0 -fvk-b-shift 2 0 -Fo "$e.spv" sine.hlsl
        & "$env:VULKAN_SDK/Bin/spirv-val.exe" "$e.spv"
    }
    $src=(Get-Content ../sand.cpp -Raw).Replace('if(step==end){','if(step==end && mode<4){')
    [IO.File]::WriteAllText((Join-Path $out 'sine.cpp'),$src)
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "/I$lab/.." "/I$env:VULKAN_SDK/Include" sine.cpp "$env:VULKAN_SDK/Lib/vulkan-1.lib" /Fe:sine.exe
    foreach($n in 8,32,64){
        .\sine.exe 3840 2160 $n timing > "long-$n.txt"
        Get-Content "long-$n.txt" | Select-Object -First 5 | ForEach-Object {$_ -replace ' ms .* median',' median'}
    }
    foreach($n in 8,32,64){ .\sine.exe 3840 2160 $n > "short-$n.txt" }
} finally { Pop-Location }
