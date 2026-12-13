$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
$out=Join-Path $lab '../../../output/ImageAlgebraLab/phase3'
New-Item -ItemType Directory -Force $out | Out-Null
& 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
Push-Location $out
try {
    python "$lab/generate.py"
    foreach($e in Get-Content entries.txt) {
        & "$env:VULKAN_SDK/Bin/dxc.exe" -T cs_6_0 -E $e -O3 -Fo "$e.dxil" "$lab/Sand.hlsl"
        & "$env:VULKAN_SDK/Bin/dxc.exe" -T cs_6_0 -E $e -O3 -spirv -fvk-u-shift 1 0 -fvk-b-shift 2 0 -Fo "$e.spv" "$lab/Sand.hlsl"
        & "$env:VULKAN_SDK/Bin/spirv-val.exe" "$e.spv"
    }
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "/I$lab/.." "/I$env:VULKAN_SDK/Include" sand.cpp "$env:VULKAN_SDK/Lib/vulkan-1.lib" /Fe:sand.exe
    foreach($steps in 0,16){ .\sand.exe 257 131 $steps > "small-$steps.txt" }
    foreach($w in 3840,7680){
        foreach($steps in 0,16){
            .\sand.exe $w ($w*9/16) $steps timing > "long-$w-$steps.txt"
            Write-Output "timed $w $steps"
        }
    }
    foreach($w in 3840,7680){
        foreach($steps in 0,16){
            .\sand.exe $w ($w*9/16) $steps > "short-$w-$steps.txt"
            Write-Output "captured $w $steps"
        }
    }
} finally { Pop-Location }
