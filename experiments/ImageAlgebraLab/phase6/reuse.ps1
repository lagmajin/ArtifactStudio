$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
& 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
Push-Location (Join-Path $lab '../../../output/ImageAlgebraLab/phase6')
try {
    python -B "$lab/reuse.py"
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "/I$env:VULKAN_SDK/Include" reuse.cpp "$env:VULKAN_SDK/Lib/vulkan-1.lib" /Fe:reuse.exe
    foreach($w in 3840,7680){ .\reuse.exe $w ($w*9/16) timing > "reuse-$w.txt"; Write-Output "timed $w" }
} finally { Pop-Location }
