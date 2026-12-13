$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
$out=Join-Path $lab '../../../output/ImageAlgebraLab/phase4/coverage'
New-Item -ItemType Directory -Force $out | Out-Null
& 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
Push-Location $out
try {
    Copy-Item ../*.spv .
    foreach($e in 'KnownCS','StaleCS') {
        & "$env:VULKAN_SDK/Bin/dxc.exe" -T cs_6_0 -E $e -O3 -Fo "$e.dxil" "$lab/Coverage.hlsl"
        & "$env:VULKAN_SDK/Bin/dxc.exe" -T cs_6_0 -E $e -O3 -spirv -fvk-u-shift 1 0 -fvk-b-shift 2 0 -Fo "$e.spv" "$lab/Coverage.hlsl"
        & "$env:VULKAN_SDK/Bin/spirv-val.exe" "$e.spv"
    }
    $s=(Get-Content ../layers.cpp -Raw).Replace('"FixedCS","EraseCS"','"KnownCS","StaleCS"').Replace('"fixed","erase"','"known","stale"')
    if(!$s.Contains('"known","stale"')){throw 'mode replacement failed'}
    [IO.File]::WriteAllText((Join-Path $out 'coverage.cpp'),$s)
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "/I$env:VULKAN_SDK/Include" coverage.cpp "$env:VULKAN_SDK/Lib/vulkan-1.lib" /Fe:coverage.exe
    foreach($w in 3840,7680){
        foreach($a in 2,1){
            .\coverage.exe $w ($w*9/16) $a timing > "time-$w-$a.txt"
            Write-Output "timed $w $a"
        }
    }
    foreach($a in 0..5){ .\coverage.exe 257 131 $a > "diff-257-$a.txt" }
    foreach($w in 3840,7680){
        foreach($a in 1,2){
            .\coverage.exe $w ($w*9/16) $a > "diff-$w-$a.txt"
        }
    }
} finally { Pop-Location }
