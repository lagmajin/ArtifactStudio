$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
$out=Join-Path $lab '../../../output/ImageAlgebraLab/phase5/seed'
New-Item -ItemType Directory -Force $out | Out-Null
& 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
Push-Location $out
try {
    python "$lab/seed.py"
    foreach($e in @((Get-Content ../entries.txt))+'SeedCS'){
        & "$env:VULKAN_SDK/Bin/dxc.exe" -T cs_6_0 -E $e -O3 -spirv -fvk-u-shift 4 0 -fvk-b-shift 7 0 -Fo "$e.spv" seed.hlsl
        & "$env:VULKAN_SDK/Bin/spirv-val.exe" "$e.spv"
    }
    & "$env:VULKAN_SDK/Bin/dxc.exe" -T cs_6_0 -E SeedCS -O3 -Fo SeedCS.dxil seed.hlsl
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "/I$lab" "/I$env:VULKAN_SDK/Include" seed.cpp "$env:VULKAN_SDK/Lib/vulkan-1.lib" /Fe:seed.exe
    .\seed.exe 257 131 > check-257.txt
    foreach($w in 3840,7680){
        .\seed.exe $w ($w*9/16) timing > "time-$w.txt"
        Write-Output "timed $w"
    }
    foreach($w in 3840,7680){ .\seed.exe $w ($w*9/16) > "check-$w.txt" }
} finally { Pop-Location }
