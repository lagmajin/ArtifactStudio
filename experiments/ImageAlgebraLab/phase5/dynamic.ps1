$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
$out=Join-Path $lab '../../../output/ImageAlgebraLab/phase5/dynamic'
New-Item -ItemType Directory -Force $out | Out-Null
& 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
Push-Location $out
try {
    python "$lab/dynamic.py"
    foreach($e in Get-Content ../entries.txt){
        & "$env:VULKAN_SDK/Bin/dxc.exe" -T cs_6_0 -E $e -O3 -spirv -fvk-u-shift 4 0 -fvk-b-shift 6 0 -Fo "$e.spv" dynamic.hlsl
        & "$env:VULKAN_SDK/Bin/spirv-val.exe" "$e.spv"
    }
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "/I$lab" "/I$env:VULKAN_SDK/Include" dynamic.cpp "$env:VULKAN_SDK/Lib/vulkan-1.lib" /Fe:dynamic.exe
    .\dynamic.exe 257 131 > check-257.txt
    foreach($w in 3840,7680){
        .\dynamic.exe $w ($w*9/16) timing > "time-$w.txt"
        Write-Output "timed $w"
    }
    foreach($w in 3840,7680){ .\dynamic.exe $w ($w*9/16) > "check-$w.txt" }
} finally { Pop-Location }
