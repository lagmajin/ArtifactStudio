$ErrorActionPreference = 'Stop'
$out = "$PSScriptRoot/../../../output/ImageAlgebraLab/meter"
New-Item -ItemType Directory -Force $out | Out-Null
if (!$env:VSCMD_VER) {
    & 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
}
Push-Location $out
try {
    nvcc -O3 -arch=sm_89 --shared "$PSScriptRoot/meter.cu" -o meter.dll
    if ($LASTEXITCODE) { throw "nvcc failed" }
} finally {
    Pop-Location
}
