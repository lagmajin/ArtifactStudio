$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
& 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
Push-Location (Join-Path $lab '../../../output/ImageAlgebraLab/phase3/precision')
try {
    $src=Get-Content ../sand.cpp -Raw
    $src=$src.Replace('if(step==end){','if(step==end && mode==2){')
    [IO.File]::WriteAllText((Join-Path (Get-Location) 'capture.cpp'),$src)
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "/I$lab/.." "/I$env:VULKAN_SDK/Include" capture.cpp "$env:VULKAN_SDK/Lib/vulkan-1.lib" /Fe:capture.exe
    foreach($steps in 0,16,64) {
        .\capture.exe 3840 2160 $steps timing > "long-3840-$steps.txt"
        Write-Output "timed $steps"
    }
    foreach($w in 3840,7680) {
        foreach($steps in 0,16) {
            .\capture.exe $w ($w*9/16) $steps > "short-$w-$steps.txt"
        }
    }
} finally { Pop-Location }
