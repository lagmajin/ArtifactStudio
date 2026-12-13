<#
.SYNOPSIS
  Asks a running Artifact instance to hot-reload a shader, via the
  file-based command channel in the shader hot-reload directory.

.DESCRIPTION
  Writes req-<id>.json into <Dir>\commands (atomically, via temp+rename),
  then polls for res-<id>.json written by the app's ShaderManager watcher
  and prints it. The app must have been launched with
  ARTIFACT_SHADER_HOT_RELOAD=1 (and ARTIFACT_SHADER_HOT_RELOAD_DIR pointing
  at the same directory if -Dir is not given).

  Exit codes: 0 = ok:true, 2 = app replied ok:false, 3 = timeout.

.EXAMPLE
  .\tools\Invoke-ArtifactHotReload.ps1 -Action status -Dir C:\path\shader-hot-reload

.EXAMPLE
  .\tools\Invoke-ArtifactHotReload.ps1 -Action reloadShader -File LUT3DApply.hlsl -Dir C:\path\shader-hot-reload

.EXAMPLE
  .\tools\Invoke-ArtifactHotReload.ps1 -Action rescanOfxPlugins -Dir C:\path\shader-hot-reload
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('status', 'reloadShader', 'reloadAllShaders', 'rescanOfxPlugins')]
    [string]$Action,

    [string]$File,

    [string]$Dir = $env:ARTIFACT_SHADER_HOT_RELOAD_DIR,

    [int]$TimeoutSec = 15
)

if ([string]::IsNullOrWhiteSpace($Dir)) {
    throw 'Specify -Dir or set ARTIFACT_SHADER_HOT_RELOAD_DIR to the app hot-reload directory.'
}
if ($Action -eq 'reloadShader' -and [string]::IsNullOrWhiteSpace($File)) {
    throw '-File is required for -Action reloadShader.'
}

$commandsDir = Join-Path $Dir 'commands'
New-Item -ItemType Directory -Force -Path $commandsDir | Out-Null

$id = [guid]::NewGuid().ToString('N')
$request = @{ id = $id; action = $Action }
if ($File) { $request['file'] = $File }

$tmpPath   = Join-Path $commandsDir "req-$id.json.tmp"
$finalPath = Join-Path $commandsDir "req-$id.json"
$resultPath = Join-Path $commandsDir "res-$id.json"

$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText($tmpPath, ($request | ConvertTo-Json -Compress), $utf8NoBom)
Move-Item -Path $tmpPath -Destination $finalPath -Force

$deadline = (Get-Date).AddSeconds($TimeoutSec)
while ((Get-Date) -lt $deadline) {
    if (Test-Path $resultPath) {
        $result = Get-Content -Raw -Path $resultPath | ConvertFrom-Json
        $result | ConvertTo-Json -Depth 4
        if ($result.ok) { exit 0 } else { exit 2 }
    }
    Start-Sleep -Milliseconds 200
}

Write-Host "Timed out waiting for $resultPath. Is Artifact running with ARTIFACT_SHADER_HOT_RELOAD=1 and watching '$Dir'?" -ForegroundColor Yellow
exit 3
