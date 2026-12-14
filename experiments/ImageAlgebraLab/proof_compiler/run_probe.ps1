param([string]$Compiler = 'V:/clang-sloc/build/bin/clang-cl.exe')
$ErrorActionPreference = 'Stop'
$lab = $PSScriptRoot
$run = Join-Path $lab ("../../../output/ImageAlgebraLab/proof_compiler/" + [guid]::NewGuid().ToString('N'))
function Assert-ProbeExit {
    if ($LASTEXITCODE -ne 0) { throw "Research command failed ($LASTEXITCODE)" }
}
if (!(Test-Path -LiteralPath $Compiler -PathType Leaf)) { throw "Compiler not found: $Compiler" }
$Compiler = (Resolve-Path -LiteralPath $Compiler).Path
$run = (New-Item -ItemType Directory -Path $run -Force).FullName
Write-Output "Evidence directory: $run"
Push-Location $run
try {
    Get-Date -Format o | Set-Content -Encoding utf8 run.txt
    & $Compiler --version | Add-Content -Encoding utf8 run.txt
    Assert-ProbeExit
    python -B "$lab/emit.py"
    Assert-ProbeExit
    & $Compiler /std:c++20 /O2 /EHsc "$lab/probe.cpp" /Fe:probe.exe /link d3d11.lib d3dcompiler.lib dxgi.lib
    Assert-ProbeExit
    & "$run/probe.exe"
    Assert-ProbeExit
    python -B "$lab/report.py"
    Assert-ProbeExit
} finally {
    Pop-Location
}
