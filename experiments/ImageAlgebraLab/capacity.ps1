# Run after run.ps1. Independent scratch directories keep baseline binaries intact.
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
$out=Join-Path $lab '../../output/ImageAlgebraLab'
$source=Get-Content -Raw "$lab/Warp.hlsl"
foreach($n in 384,512) {
    $folder=Join-Path $out "capacity$n"
    New-Item -ItemType Directory -Force $folder | Out-Null
    Copy-Item "$out/*.spv","$out/probe.exe" $folder
    Push-Location $folder
    try {
        $variant=$source.Replace('pixels[256]',"pixels[$n]").Replace('blurred[256]',"blurred[$n]").Replace('<=256',"<=$n").Replace('%256',"%$n")
        [IO.File]::WriteAllText((Join-Path $folder 'variant.hlsl'),$variant)
        foreach($entry in 'TileCS','OrderedCS') {
            & "$env:VULKAN_SDK/Bin/dxc.exe" -T cs_6_0 -E $entry -O3 -spirv -fvk-u-shift 1 0 -fvk-b-shift 2 0 -Fo "$entry.spv" variant.hlsl
            & "$env:VULKAN_SDK/Bin/spirv-val.exe" "$entry.spv"
        }
        foreach($w in 3840,7680) {
            foreach($a in 64,8) {
                .\probe.exe $w ($w*9/16) $a timing > "long-$w-$a.txt"
                Write-Output "$n $w $a"
            }
        }
        .\probe.exe 257 131 64 > small.txt
        python "$lab/compare.py"
    } finally { Pop-Location }
}
