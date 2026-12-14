$ErrorActionPreference='Stop'
$lab=$PSScriptRoot
$root=(Resolve-Path "$lab/../../..").Path
$pix="$root/out/build/x64-Debug-Agent-Clang24SLOC/WinPixEventRuntime/bin/x64"
$src="$root/output/ImageAlgebraLab/phase99_104"
$old=$env:PATH
New-Item -ItemType Directory -Force "$src/reuse" | Out-Null
Push-Location "$src/reuse"
try {
    $env:PATH="$pix;$env:VULKAN_SDK/Bin;$old"
    Copy-Item "$src/probe.exe","$src/probe.cpp" .
    foreach($e in 3,4){
        foreach($i in 0,2,4){Copy-Item "$src/$e-$i.dxil" .}
        & "$env:VULKAN_SDK/Bin/dxc.exe" -E SharedCS -T cs_6_0 -O3 -Gis "-DEFFECT=$e" -Fo "$e-3.dxil" "$lab/Reuse.hlsl"
        if($LASTEXITCODE){throw "shader $e"}
        foreach($w in 257,3840,7680){
            $h=if($w -eq 257){131}else{$w*9/16}
            $n=if($w -eq 257){0}else{50}
            & ./probe.exe $w $h $n 0 $e > "$w-$e.txt"
            if($LASTEXITCODE){throw "probe $w-$e"}
        }
    }
    python -B "$lab/report.py" --reuse
    if($LASTEXITCODE){throw 'report failed'}
} finally {Pop-Location; $env:PATH=$old}
