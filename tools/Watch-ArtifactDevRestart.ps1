<#
.SYNOPSIS
  C++ dev restart loop: watch sources -> incremental build -> restart
  Artifact with the project reopened.

.DESCRIPTION
  C++ code in Artifact/ArtifactCore is statically linked into the app, so
  true in-process hot reload is not possible. This script provides the
  practical equivalent for development:

    1. Watch the C++ source trees (FileSystemWatcher, debounced).
    2. On change, run an incremental cmake build of the Artifact target.
    3. If the build succeeds, gracefully close the app instance this
       script launched and relaunch it with the same project path
       (positional argv, supported by AppMain collectLaunchProjectPaths).

  If the build fails the running app is left untouched and watching
  resumes. Shader-only iterations do not need this loop (see
  docs/technical/SHADER_HOT_RELOAD_2026-12-13.md); only C++ file changes
  trigger it (.cpp/.ixx/.cppm/.h/.hpp/.c/.cc/.cxx).

  State-restore limits (read before use):
    * The reopened project is the one passed via -ProjectPath at launch.
      Switching projects inside the app is not tracked.
    * Graceful close waits up to 10s. A modal save dialog keeps the app
      open; after the timeout the process is force-killed unless
      -GracefulOnly is given (restart then aborts). Prefer saving in the
      app before the build finishes. The app's AutoSaveManager recovery
      point may offer recovery on next launch after a force kill.
    * Exiting this script (Ctrl+C) leaves the app running. Pass
      -KillAppOnExit to also stop it.

.EXAMPLE
  .\tools\Watch-ArtifactDevRestart.ps1 -ProjectPath C:\work\myproject.artifactproj

.EXAMPLE
  .\tools\Watch-ArtifactDevRestart.ps1 -ProjectPath C:\work\myproject.artifactproj -BuildFirst

.NOTES
  Requires cmake on PATH (or in the preset environment). Build failures
  in unrelated translation units are reported and the loop continues.
#>
[CmdletBinding()]
param(
    [string]$ProjectPath,

    [string]$BuildDir,

    [string]$Target = 'Artifact',

    [string]$ExePath,

    [string[]]$ExeArgs,

    [string[]]$WatchDir,

    [int]$DebounceSec = 2,

    [switch]$BuildFirst,

    [switch]$SkipBuild,

    [switch]$NoLaunch,

    [switch]$DryRun,

    [switch]$GracefulOnly,

    [switch]$KillAppOnExit
)

$repoRoot = Split-Path $PSScriptRoot -Parent
if (-not $BuildDir) {
    $BuildDir = Join-Path $repoRoot 'out/build/x64-Debug-Agent-Clang24SLOC'
}
if (-not $ExePath) {
    $ExePath = Join-Path $BuildDir 'Artifact/Artifact.exe'
}
if (-not $WatchDir) {
    $WatchDir = @(
        (Join-Path $repoRoot 'Artifact/src'),
        (Join-Path $repoRoot 'Artifact/include'),
        (Join-Path $repoRoot 'ArtifactCore/src'),
        (Join-Path $repoRoot 'ArtifactCore/include'),
        (Join-Path $repoRoot 'ArtifactWidgets/src'),
        (Join-Path $repoRoot 'ArtifactWidgets/include')
    ) | Where-Object { Test-Path $_ }
}

function Write-Log([string]$Message) {
    Write-Host ("[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $Message)
}

$script:appProcess = $null

function Stop-AppProcess {
    if ($null -eq $script:appProcess) { return $true }
    try { $script:appProcess.Refresh() } catch {}
    if ($script:appProcess.HasExited) { return $true }

    Write-Log "Closing app (PID $($script:appProcess.Id))..."
    $closed = $false
    try { $closed = $script:appProcess.CloseMainWindow() } catch {}
    if ($closed) {
        [void]$script:appProcess.WaitForExit(10000)
    }
    try { $script:appProcess.Refresh() } catch {}
    if (-not $script:appProcess.HasExited) {
        if ($GracefulOnly) {
            Write-Log 'App did not close within 10s; aborting restart (-GracefulOnly).'
            return $false
        }
        Write-Warning 'App did not close gracefully; killing it (unsaved changes may be lost; autosave recovery may prompt on next launch).'
        Stop-Process -Id $script:appProcess.Id -Force -ErrorAction SilentlyContinue
        [void]$script:appProcess.WaitForExit(5000)
    }
    return $true
}

function Start-AppProcess {
    $argList = @()
    if ($ExeArgs) { $argList += $ExeArgs }
    if ($ProjectPath) { $argList += $ProjectPath }
    $script:appProcess = Start-Process -FilePath $ExePath -ArgumentList $argList -PassThru
    Write-Log "Launched $ExePath (PID $($script:appProcess.Id))"
}

function Invoke-Build {
    if ($DryRun) {
        Write-Log "[DryRun] would run: cmake --build `"$BuildDir`" --target $Target --parallel 8"
        return $true
    }
    if ($SkipBuild) {
        Write-Log 'Skipping build (-SkipBuild).'
        return $true
    }
    $env:VSLANG = '1033'
    Write-Log "Building $Target in $BuildDir ..."
    & cmake --build $BuildDir --target $Target --parallel 8
    if ($LASTEXITCODE -ne 0) {
        Write-Log "Build FAILED (exit $LASTEXITCODE); keeping current app running."
        return $false
    }
    Write-Log 'Build succeeded.'
    return $true
}

function Invoke-RebuildAndRestart([string[]]$Files) {
    $preview = ($Files | Select-Object -First 5) -join ', '
    if ($Files.Count -gt 5) { $preview += " (+$($Files.Count - 5) more)" }
    Write-Log "Source change(s): $preview"

    if (-not (Invoke-Build)) { return }
    if ($NoLaunch) { return }
    if ($DryRun) {
        Write-Log "[DryRun] would restart: $ExePath $ProjectPath"
        return
    }
    if (-not (Test-Path $ExePath)) {
        Write-Log "Exe not found: $ExePath (build first?)"
        return
    }
    if (-not (Stop-AppProcess)) { return }
    Start-AppProcess
}

# --- Watcher setup -------------------------------------------------------
$global:DevRestartChanged = [System.Collections.ArrayList]::Synchronized((New-Object System.Collections.ArrayList))
$watchers = @()
$eventAction = {
    $path = $Event.SourceEventArgs.FullPath
    $ext = [System.IO.Path]::GetExtension($path)
    if (@('.cpp', '.ixx', '.cppm', '.h', '.hpp', '.c', '.cc', '.cxx') -contains $ext) {
        [void]$global:DevRestartChanged.Add($path)
    }
}

try {
    foreach ($dir in $WatchDir) {
        if (-not (Test-Path $dir)) {
            Write-Warning "Watch dir not found, skipping: $dir"
            continue
        }
        $watcher = New-Object System.IO.FileSystemWatcher($dir)
        $watcher.IncludeSubdirectories = $true
        $watcher.NotifyFilter = [System.IO.NotifyFilters]'LastWrite, FileName, Size'
        foreach ($eventName in @('Changed', 'Created', 'Renamed')) {
            $null = Register-ObjectEvent -InputObject $watcher -EventName $eventName -Action $eventAction
        }
        $watcher.EnableRaisingEvents = $true
        $watchers += $watcher
        Write-Log "Watching $dir"
    }

    if ($BuildFirst -and -not $SkipBuild) {
        [void](Invoke-Build)
    }

    if (-not $NoLaunch -and -not $DryRun) {
        if (Test-Path $ExePath) {
            Start-AppProcess
        } else {
            Write-Log "Exe not found at startup: $ExePath (watching only; build it once, then it will launch on restart)."
        }
    } elseif ($DryRun) {
        Write-Log "[DryRun] would launch: $ExePath $ProjectPath"
    }

    Write-Log 'Waiting for C++ source changes (Ctrl+C to stop)...'
    while ($true) {
        Start-Sleep -Milliseconds 250
        if ($global:DevRestartChanged.Count -eq 0) { continue }

        # Debounce: wait until the change count is stable for DebounceSec.
        $lastCount = $global:DevRestartChanged.Count
        $stableSince = Get-Date
        while ($true) {
            Start-Sleep -Milliseconds 250
            $count = $global:DevRestartChanged.Count
            if ($count -ne $lastCount) {
                $lastCount = $count
                $stableSince = Get-Date
            } elseif (((Get-Date) - $stableSince).TotalSeconds -ge $DebounceSec) {
                break
            }
        }

        $files = @($global:DevRestartChanged.ToArray() | Sort-Object -Unique)
        $global:DevRestartChanged.Clear()
        Invoke-RebuildAndRestart -Files $files
    }
}
finally {
    foreach ($watcher in $watchers) {
        try { $watcher.EnableRaisingEvents = $false; $watcher.Dispose() } catch {}
    }
    Get-EventSubscriber | Where-Object { $_.SourceObject -is [System.IO.FileSystemWatcher] } |
        ForEach-Object { Unregister-Event -SourceIdentifier $_.Name -ErrorAction SilentlyContinue }
    if ($KillAppOnExit -and $null -ne $script:appProcess) {
        [void](Stop-AppProcess)
    }
}
