param([switch]$Ten)
$ErrorActionPreference='Stop'
$lab=$PSScriptRoot
$root=(Resolve-Path "$lab/../../..").Path
$pix="$root/out/build/x64-Debug-Agent-Clang24SLOC/WinPixEventRuntime/bin/x64"
$old=$env:PATH
$out="$root/output/ImageAlgebraLab/phase114_116"
$effects=0..2
if($Ten){$out="$out/ten";$effects=@(0)}

Push-Location $out
try {
    $env:PATH="$pix;$env:VULKAN_SDK/Bin;$old"
    foreach($w in 257,3840,7680){
        $h=if($w -eq 257){131}else{$w*9/16}
        $n=if($w -eq 257){0}else{50}
        foreach($e in $effects){
            Write-Output "effect $e at $w"
            & ./probe.exe $w $h $n 0 $e > "$w-$e.txt"
            if($LASTEXITCODE){throw "probe $w-$e failed with $LASTEXITCODE"}
        }
    }
    python -B "$lab/report.py"
    if($LASTEXITCODE){throw 'report failed'}
} finally {Pop-Location; $env:PATH=$old}
