[CmdletBinding()]
param(
    [string]$ExecutablePath,
    [string]$OutputDirectory
)

$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path

if ([string]::IsNullOrWhiteSpace($ExecutablePath)) {
    $ExecutablePath = Join-Path $repoRoot 'out\build\x64-Debug-Agent\bin\Debug\ArtifactCameraFrustumViewer.exe'
} elseif (-not [System.IO.Path]::IsPathRooted($ExecutablePath)) {
    $ExecutablePath = Join-Path $repoRoot $ExecutablePath
}

$ExecutablePath = (Resolve-Path $ExecutablePath).Path
if ([string]::IsNullOrWhiteSpace($OutputDirectory)) {
    $OutputDirectory = Join-Path $PSScriptRoot 'captures'
} elseif (-not [System.IO.Path]::IsPathRooted($OutputDirectory)) {
    $OutputDirectory = Join-Path $repoRoot $OutputDirectory
}

$OutputDirectory = [System.IO.Path]::GetFullPath($OutputDirectory)
New-Item -ItemType Directory -Force -Path $OutputDirectory | Out-Null

$script:requestId = 0

function Invoke-JsonRpcRequest {
    param(
        [System.Diagnostics.Process]$Process,
        [string]$Method,
        [hashtable]$Params
    )

    $script:requestId++
    $request = @{
        jsonrpc = '2.0'
        id = $script:requestId
        method = $Method
        params = $Params
    }
    $json = ConvertTo-Json -InputObject $request -Compress -Depth 64
    $Process.StandardInput.WriteLine($json)
    $Process.StandardInput.Flush()

    $readTask = $Process.StandardOutput.ReadLineAsync()
    if (-not $readTask.Wait(30000)) {
        throw "Timed out waiting for MCP response to '$Method'."
    }
    $line = $readTask.GetAwaiter().GetResult()
    if ([string]::IsNullOrWhiteSpace($line)) {
        $exitCode = if ($Process.HasExited) { $Process.ExitCode } else { 'still running' }
        throw "The viewer closed its MCP output while handling '$Method' (exit $exitCode)."
    }

    $response = $line | ConvertFrom-Json
    if ($response.error) {
        throw "MCP '$Method' failed: $($response.error.message)"
    }
    if ($response.id -ne $script:requestId) {
        throw "MCP response ID mismatch for '$Method'."
    }
    return $response
}

function Invoke-ViewportTool {
    param(
        [System.Diagnostics.Process]$Process,
        [string]$Name,
        [hashtable]$Arguments = @{}
    )

    $response = Invoke-JsonRpcRequest -Process $Process -Method 'tools/call' -Params @{
        name = $Name
        arguments = $Arguments
    }
    $result = $response.result
    if ($result.isError) {
        $message = if ($result.structuredContent.error) {
            $result.structuredContent.error
        } else {
            $result.content[0].text
        }
        throw "Viewport tool '$Name' failed: $message"
    }
    return $result
}

function Save-ViewportCapture {
    param(
        [System.Diagnostics.Process]$Process,
        [string]$Name
    )

    $result = Invoke-ViewportTool -Process $Process -Name 'viewport.capture'
    $image = $result.content | Where-Object { $_.type -eq 'image' } | Select-Object -First 1
    if (-not $image -or [string]::IsNullOrWhiteSpace($image.data)) {
        throw "Viewport capture '$Name' did not return PNG image data."
    }

    $path = Join-Path $OutputDirectory "$Name.png"
    [System.IO.File]::WriteAllBytes($path, [Convert]::FromBase64String($image.data))
    return [ordered]@{
        path = [System.IO.Path]::GetRelativePath($repoRoot, $path).Replace('\', '/')
        width = $result.structuredContent.captureWidth
        height = $result.structuredContent.captureHeight
    }
}

$startInfo = [System.Diagnostics.ProcessStartInfo]::new()
$startInfo.FileName = $ExecutablePath
$startInfo.Arguments = '--mcp-stdio'
$startInfo.WorkingDirectory = Split-Path -Parent $ExecutablePath
$startInfo.UseShellExecute = $false
$startInfo.CreateNoWindow = $false
$startInfo.RedirectStandardInput = $true
$startInfo.RedirectStandardOutput = $true

$process = [System.Diagnostics.Process]::new()
$process.StartInfo = $startInfo
$null = $process.Start()

$passed = $false
$report = $null
try {
    $initialize = Invoke-JsonRpcRequest -Process $process -Method 'initialize' -Params @{
        protocolVersion = '2025-11-25'
        capabilities = @{}
        clientInfo = @{ name = 'Camera Frustum Viewport Lab'; version = '1.0.0' }
    }
    if (-not $initialize.result.serverInfo) {
        throw 'The viewer did not initialize the MCP test server.'
    }

    $stateResult = Invoke-ViewportTool -Process $process -Name 'viewport.state'
    $initialState = $stateResult.structuredContent
    if (-not $initialState.ready) {
        throw "The native viewer is not ready: $($initialState.error)"
    }

    $runChecksResult = Invoke-ViewportTool -Process $process -Name 'viewport.runChecks'
    $projectionChecks = $runChecksResult.structuredContent
    $defaultGeometry = (Invoke-ViewportTool -Process $process -Name 'viewport.verifyFrustum').structuredContent
    $defaultCapture = Save-ViewportCapture -Process $process -Name 'native_default_oblique'

    $viewResults = [System.Collections.Generic.List[object]]::new()
    $views = @(
        @{ name = 'side'; yaw = 90.0; pitch = 0.0 },
        @{ name = 'rear_oblique'; yaw = 150.0; pitch = -25.0 }
    )
    foreach ($view in $views) {
        $viewState = (Invoke-ViewportTool -Process $process -Name 'viewport.setView' -Arguments @{
            yaw = [double]$view.yaw
            pitch = [double]$view.pitch
        }).structuredContent
        $geometry = (Invoke-ViewportTool -Process $process -Name 'viewport.verifyFrustum').structuredContent
        $measurement = (Invoke-ViewportTool -Process $process -Name 'viewport.measureOverlay').structuredContent
        $capture = Save-ViewportCapture -Process $process -Name "native_$($view.name)"
        $viewResults.Add([ordered]@{
            name = $view.name
            state = $viewState
            geometry = $geometry
            overlayMeasurement = $measurement
            capture = $capture
        })
    }

    $null = Invoke-ViewportTool -Process $process -Name 'viewport.setView' -Arguments @{
        yaw = -32.0
        pitch = 20.0
    }

    $gpu = @()
    try {
        $gpu = @(Get-CimInstance -ClassName Win32_VideoController |
            Select-Object Name, DriverVersion, DriverDate)
    } catch {
        $gpu = @([ordered]@{ queryError = $_.Exception.Message })
    }
    $allViewsPassed = @($viewResults | Where-Object {
        -not $_.geometry.passed -or $_.overlayMeasurement.overlayPixels -le 0
    }).Count -eq 0
    $passed = [bool]$projectionChecks.passed -and [bool]$defaultGeometry.passed -and $allViewsPassed

    $report = [ordered]@{
        generatedAt = (Get-Date).ToString('yyyy-MM-ddTHH:mm:ssK')
        target = 'ArtifactCameraFrustumViewer'
        buildPreset = 'x64-Debug-Tests'
        runtimeBackend = 'Artifact default runtime backend; backend name is not exposed by this test protocol'
        gpu = $gpu
        passed = $passed
        fixture = $initialState
        perspectiveAndOrthographicChecks = $projectionChecks
        defaultGeometry = $defaultGeometry
        defaultCapture = $defaultCapture
        inspectedViews = @($viewResults)
    }
    $reportPath = Join-Path $OutputDirectory 'native_viewport_eval.json'
    $report | ConvertTo-Json -Depth 64 | Set-Content -Path $reportPath -Encoding UTF8
    Write-Output "Native viewport evaluation report: $reportPath"
    Write-Output "Native viewport evaluation passed: $passed"
    if (-not $passed) {
        throw "Native viewport acceptance checks failed. See $reportPath."
    }
} finally {
    if (-not $process.HasExited) {
        $process.StandardInput.Close()
        if (-not $process.WaitForExit(10000)) {
            $process.Kill()
            $process.WaitForExit()
        }
    }
    $process.Dispose()
}
