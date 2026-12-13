$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
Push-Location (Join-Path $PSScriptRoot '../../../output/ImageAlgebraLab/phase7')
try {
    foreach($scene in 3,2,1){
        .\adaptive.exe 7680 4320 $scene timing > "$scene/repeat-7680.txt"
        Write-Output "repeated $scene"
    }
    Push-Location analytic
    try {
        foreach($scene in 1,2){
            .\analytic.exe 7680 4320 $scene timing > "repeat-7680-$scene.txt"
            Write-Output "repeated analytic $scene"
        }
    } finally { Pop-Location }
} finally { Pop-Location }
