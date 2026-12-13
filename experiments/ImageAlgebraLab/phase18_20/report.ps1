$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
if(!$env:VSCMD_VER){ & 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation }
Push-Location "$lab/../../../output/ImageAlgebraLab/phase18_20"
try {
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "/I$lab/../include" "$lab/../phase15_17/choose.cpp" /Fe:choose.exe
    python -B "$lab/report.py"
} finally { Pop-Location }
