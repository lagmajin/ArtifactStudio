param([switch]$Small)
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
$out=Join-Path $lab '../../../output/ImageAlgebraLab/phase4'
New-Item -ItemType Directory -Force $out | Out-Null
& 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
Push-Location $out
try {
    python "$lab/generate.py"
    foreach($e in Get-Content entries.txt) {
        & "$env:VULKAN_SDK/Bin/dxc.exe" -T cs_6_0 -E $e -O3 -Fo "$e.dxil" "$lab/Layers.hlsl"
        & "$env:VULKAN_SDK/Bin/dxc.exe" -T cs_6_0 -E $e -O3 -spirv -fvk-u-shift 1 0 -fvk-b-shift 2 0 -Fo "$e.spv" "$lab/Layers.hlsl"
        & "$env:VULKAN_SDK/Bin/spirv-val.exe" "$e.spv"
    }
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "/I$env:VULKAN_SDK/Include" layers.cpp "$env:VULKAN_SDK/Lib/vulkan-1.lib" /Fe:layers.exe
    foreach($a in 0..5){ .\layers.exe 257 131 $a > "diff-257-$a.txt" }
    if(!$Small) {
        foreach($w in 3840,7680){
            foreach($a in 1,2){
                .\layers.exe $w ($w*9/16) $a timing > "time-$w-$a.txt"
                Write-Output "timed $w $a"
            }
        }
        foreach($w in 3840,7680){
            foreach($a in 1,2,4,5){
                .\layers.exe $w ($w*9/16) $a > "diff-$w-$a.txt"
                Write-Output "checked $w $a"
            }
        }
    }
} finally { Pop-Location }
