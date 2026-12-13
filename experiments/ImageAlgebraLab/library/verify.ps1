$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=(Resolve-Path "$PSScriptRoot/..").Path
$out="$lab/../../output/ImageAlgebraLab/library"
New-Item -ItemType Directory -Force $out | Out-Null
if(!$env:VSCMD_VER){
    & 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
}
$compiler='V:/clang-sloc/build/bin/clang-cl.exe'
$flags=@('/std:c++latest','/O2','/EHsc','/UNDEBUG',"/I$lab/include")
Push-Location $out
try {
    foreach($h in Get-ChildItem "$lab/include/iae/*.hpp"){
        [IO.File]::WriteAllText("$PWD/header.cpp","#include <iae/$($h.Name)>`n")
        & $compiler @flags /Zs header.cpp
    }
    & $compiler @flags "$PSScriptRoot/consumer.cpp" "$PSScriptRoot/other.cpp" /Fe:consumer.exe
    .\consumer.exe
    foreach($phase in 'phase30_33','phase43_45','phase46_48','phase49_51','phase52_54'){
        & $compiler @flags "$lab/$phase/test.cpp" "/Fe:$phase.exe"
        & ".\$phase.exe"
    }
} finally { Pop-Location }
