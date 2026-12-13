$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
& 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
Push-Location "$lab/../../../output/ImageAlgebraLab/phase13"
try {
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "/I$lab/../include" "$lab/select.cpp" /Fe:select.exe
    python -B "$lab/select.py"
} finally { Pop-Location }
