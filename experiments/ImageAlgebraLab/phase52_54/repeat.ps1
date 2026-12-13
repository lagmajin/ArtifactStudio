param([switch]$Adaptive)
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$folder=if($Adaptive){'phase55'}else{'phase52_54'}
Push-Location "$PSScriptRoot/../../../output/ImageAlgebraLab/$folder"
try {
    foreach($stage in 54,53,52){
        $scenario=@(31,33,30)[$stage-52]
        foreach($w in 7680,3840){
            .\adaptive.exe $w ($w*9/16) 1 $scenario timing > "$stage/repeat-$w.txt"
            Write-Output "repeat $stage $w"
        }
    }
} finally { Pop-Location }
