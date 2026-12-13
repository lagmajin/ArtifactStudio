$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
& 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
Push-Location (Join-Path $lab '../../../output/ImageAlgebraLab/phase4')
try {
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "$lab/replay.cpp" /Fe:replay.exe
    $doc=Get-Content -Raw results.json | ConvertFrom-Json
    $rows=foreach($w in 3840,7680){
        foreach($a in 1,2){
            $r=$doc.coverage."$w-$a"
            $values=foreach($mode in 'ref','inline','pixel','shared','cull','known'){
                ($r.msMedianP95Max.$mode[1]*1000).ToString([Globalization.CultureInfo]::InvariantCulture)
                [int]$r.metrics.$mode.identical
            }
            "$w $a "+($values -join ' ')
        }
    }
    $rows | .\replay.exe
} finally { Pop-Location }
