$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
Push-Location (Join-Path $PSScriptRoot '../../../output/ImageAlgebraLab/phase7')
try {
    foreach($w in 3840,7680){
        .\adaptive.exe $w ($w*9/16) 3 timing > "3/time-$w.txt"
        Write-Output "alpha timed $w"
    }
    foreach($w in 3840,7680){
        .\adaptive.exe $w ($w*9/16) 3 > "3/check-$w.txt"
    }
} finally { Pop-Location }
