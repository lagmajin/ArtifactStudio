$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
$out=Join-Path $lab '../../../output/ImageAlgebraLab/phase6/controls'
New-Item -ItemType Directory -Force $out | Out-Null
& 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
Push-Location $out
try {
    Copy-Item ../*.spv .
    python -B "$lab/controls.py"
    foreach($e in 'Color16CS','Alpha16CS','EdgeCS'){
        & "$env:VULKAN_SDK/Bin/dxc.exe" -I "$lab/../phase5" -T cs_6_0 -E $e -O3 -Fo "$e.dxil" "$lab/Controls.hlsl"
        & "$env:VULKAN_SDK/Bin/dxc.exe" -I "$lab/../phase5" -T cs_6_0 -E $e -O3 -spirv -fvk-u-shift 4 0 -fvk-b-shift 6 0 -Fo "$e.spv" "$lab/Controls.hlsl"
        & "$env:VULKAN_SDK/Bin/spirv-val.exe" "$e.spv"
    }
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "/I$env:VULKAN_SDK/Include" controls.cpp "$env:VULKAN_SDK/Lib/vulkan-1.lib" /Fe:controls.exe
    .\controls.exe 257 131 > check-257.txt
    foreach($v in 4097,100000){ .\controls.exe 257 131 hdr $v > "hdr-$v.txt" }
    foreach($w in 3840,7680){ .\controls.exe $w ($w*9/16) timing > "time-$w.txt"; Write-Output "timed $w" }
    foreach($w in 3840,7680){ .\controls.exe $w ($w*9/16) > "check-$w.txt" }
} finally { Pop-Location }
