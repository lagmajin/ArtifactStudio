$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
if(!$env:VSCMD_VER){
    & 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
}
New-Item -ItemType Directory -Force "$lab/../../../output/ImageAlgebraLab/phase63" | Out-Null
Push-Location "$lab/../../../output/ImageAlgebraLab/phase63"
try {
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "/I$lab/../include" "$lab/test.cpp" /Fe:test.exe
    .\test.exe | Tee-Object -FilePath checks.txt
} finally { Pop-Location }
