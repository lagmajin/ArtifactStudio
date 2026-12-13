$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
Push-Location (Join-Path $PSScriptRoot '../../../output/ImageAlgebraLab/phase2')
try {
    foreach($w in 3840,7680) {
        foreach($a in 8,64) {
            .\effects.exe $w ($w*9/16) $a timing > "long-$w-$a.txt"
            Write-Output "$w $a"
        }
    }
    foreach($a in 0,8,64) { .\effects.exe 257 131 $a > "short-257-$a.txt" }
    foreach($w in 3840,7680) {
        foreach($a in 8,64) {
            .\effects.exe $w ($w*9/16) $a > "short-$w-$a.txt"
            Write-Output "raw $w $a"
        }
    }
} finally { Pop-Location }
