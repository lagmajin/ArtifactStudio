# Windows PowerShell 7.4+, RTX 4070 Ti lab setup, allow 20 GB scratch.
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
& "$lab/run.ps1"
Push-Location (Join-Path $lab '../../output/ImageAlgebraLab')
try {
    foreach($w in 3840,7680) {
        .\probe.exe $w ($w*9/16) 32 > "$w-32.txt"
        foreach($a in 8,64,32) {
            .\probe.exe $w ($w*9/16) $a timing > "long-$w-$a.txt"
        }
    }
    python "$lab/compare.py"
    python "$lab/detail.py" 3840x2160_8 3840x2160_32 3840x2160_64 7680x4320_8 7680x4320_32 7680x4320_64
    python "$lab/report.py"
    & "$lab/capacity.ps1"
    Push-Location capacity384
    try {
        foreach($w in 3840,7680) {
            .\probe.exe $w ($w*9/16) 64 > "$w-64.txt"
        }
    } finally { Pop-Location }
    & "$lab/paired.ps1"
    & "$lab/replay.ps1"
} finally { Pop-Location }
