$ErrorActionPreference='Stop'
$out=Join-Path $PSScriptRoot '../../../output/ImageAlgebraLab/phase88_92'
New-Item -ItemType Directory -Force $out | Out-Null
foreach($entry in 'DirectCS','BasisCS','LinearCS','AdaptiveCS','TiledBasisCS','TiledDirectCS'){
    & "$env:VULKAN_SDK/Bin/dxc.exe" -E $entry -T cs_6_0 -O3 -Gis -Fo "$out/$entry.dxil" "$PSScriptRoot/Tone.hlsl"
    if($LASTEXITCODE -ne 0){ throw "DXC failed for $entry" }
    Get-Item "$out/$entry.dxil" | Select-Object Name,Length
}
