$ErrorActionPreference='Stop'
$out=Join-Path $PSScriptRoot '../../../output/ImageAlgebraLab/phase87'
New-Item -ItemType Directory -Force $out | Out-Null
foreach($entry in 'ReferenceCS','ColorDeltaCS','AnchorCS','RecolorCS','BackgroundCS','MovingCS'){
    & "$env:VULKAN_SDK/Bin/dxc.exe" -E $entry -T cs_6_0 -O3 -Gis -Fo "$out/$entry.dxil" "$PSScriptRoot/Moving.hlsl"
    if($LASTEXITCODE -ne 0){ throw "DXC failed for $entry" }
    Get-Item "$out/$entry.dxil" | Select-Object Name,Length
}
