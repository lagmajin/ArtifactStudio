$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
Push-Location "$PSScriptRoot/../../../output/ImageAlgebraLab/phase49_51"
try {
    .\adaptive.exe 3840 2160 1 31 timing > 49/repeat-3840.txt
    .\adaptive.exe 7680 4320 1 33 timing > 50/repeat-7680.txt
} finally { Pop-Location }
