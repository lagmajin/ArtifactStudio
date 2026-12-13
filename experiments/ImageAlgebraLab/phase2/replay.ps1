$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
& 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
Push-Location (Join-Path $lab '../../../output/ImageAlgebraLab/phase2')
try {
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "$lab/select.cpp" /Fe:select.exe
    python -B "$lab/choose.py" | Tee-Object -FilePath options.txt | .\select.exe | Tee-Object -FilePath decisions.txt
} finally { Pop-Location }
