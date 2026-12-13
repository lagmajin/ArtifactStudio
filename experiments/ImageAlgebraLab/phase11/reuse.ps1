$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
& 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
Push-Location "$lab/../../../output/ImageAlgebraLab/phase11"
try {
    python -B "$lab/reuse.py" generate
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "/I$env:VULKAN_SDK/Include" reuse.cpp "$env:VULKAN_SDK/Lib/vulkan-1.lib" /Fe:reuse.exe
    foreach($scene in 1,2,3){
        .\reuse.exe 7680 4320 $scene timing > "$scene/reuse.txt"
    }
    python -B "$lab/reuse.py"
} finally { Pop-Location }
