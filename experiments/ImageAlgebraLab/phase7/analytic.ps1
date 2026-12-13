$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
$out=Join-Path $lab '../../../output/ImageAlgebraLab/phase7/analytic'
New-Item -ItemType Directory -Force $out | Out-Null
& 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
Push-Location $out
try {
    Copy-Item ../*.spv .
    python -B "$lab/analytic.py"
    $flags=@('-I',"$lab/../phase5",'-I',"$lab/../phase6",'-T','cs_6_0','-E','CenterCS','-O3')
    & "$env:VULKAN_SDK/Bin/dxc.exe" @flags -Fo CenterCS.dxil analytic.hlsl
    & "$env:VULKAN_SDK/Bin/dxc.exe" @flags -spirv -fvk-u-shift 4 0 -fvk-b-shift 6 0 -Fo CenterCS.spv analytic.hlsl
    & "$env:VULKAN_SDK/Bin/spirv-val.exe" CenterCS.spv
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "/I$env:VULKAN_SDK/Include" analytic.cpp "$env:VULKAN_SDK/Lib/vulkan-1.lib" /Fe:analytic.exe
    foreach($scene in 0..4){ .\analytic.exe 257 131 $scene > "check-257-$scene.txt" }
    foreach($w in 3840,7680){
        foreach($scene in 2,1){
            .\analytic.exe $w ($w*9/16) $scene timing > "time-$w-$scene.txt"
            Write-Output "timed $w $scene"
        }
    }
    foreach($w in 3840,7680){
        foreach($scene in 1,2){ .\analytic.exe $w ($w*9/16) $scene > "check-$w-$scene.txt" }
    }
} finally { Pop-Location }
