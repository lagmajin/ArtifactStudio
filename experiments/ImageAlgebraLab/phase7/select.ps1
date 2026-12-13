$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
& 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
Push-Location (Join-Path $lab '../../../output/ImageAlgebraLab/phase7')
try {
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "$lab/replay.cpp" /Fe:replay.exe
    python -B "$lab/collect.py" > table.txt
    python -B "$lab/profiles.py" | Tee-Object -FilePath profiles.txt | .\replay.exe | Tee-Object -FilePath decisions.txt
} finally { Pop-Location }
