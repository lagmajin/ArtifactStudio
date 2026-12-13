$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
Push-Location (Join-Path $PSScriptRoot '../../../output/ImageAlgebraLab/phase5')
try {
    foreach($w in 3840,7680){
        .\temporal.exe $w ($w*9/16) timing > "time-$w.txt"
        Write-Output "timed $w"
    }
    .\temporal.exe 257 131 > check-257.txt
    foreach($w in 3840,7680){
        .\temporal.exe $w ($w*9/16) > "check-$w.txt"
        Write-Output "checked $w"
    }
} finally { Pop-Location }
