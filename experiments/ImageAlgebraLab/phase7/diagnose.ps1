$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
$out=Join-Path $lab '../../../output/ImageAlgebraLab/phase7/diag'
New-Item -ItemType Directory -Force $out | Out-Null
Push-Location $out
try {
    Copy-Item ../*.spv .
    $s=Get-Content "$lab/Adaptive.hlsl" -Raw
    $s=$s.Replace('    for(uint n=lane;n<144;n+=64) {', '    if(all(p<Size)) Output[p]=float4(float(useFull),0,0,1); return; for(uint n=lane;n<144;n+=64) {')
    $a=$s.IndexOf('return; for(uint n=lane;')
    if($a -lt 0){throw 'instrumentation'}
    $s=$s.Substring(0,$a)+$s.Substring($s.IndexOf('}', $s.IndexOf('Output[p]=z;')))
    [IO.File]::WriteAllText((Join-Path $out 'flags.hlsl'),$s)
    foreach($e in 'AdaptiveCS','ColorCS'){
        & "$env:VULKAN_SDK/Bin/dxc.exe" -I "$lab/../phase5" -I "$lab/../phase6" -T cs_6_0 -E $e -O3 -spirv -fvk-u-shift 4 0 -fvk-b-shift 6 0 -Fo "$e.spv" flags.hlsl
        & "$env:VULKAN_SDK/Bin/spirv-val.exe" "$e.spv"
    }
    $s=Get-Content "$lab/Adaptive.hlsl" -Raw
    $s=$s.Replace('if(useFull!=0)','if(Padding.x!=0)')
    [IO.File]::WriteAllText((Join-Path $out 'force.hlsl'),$s)
    & "$env:VULKAN_SDK/Bin/dxc.exe" -I "$lab/../phase5" -I "$lab/../phase6" -T cs_6_0 -E CenterCS -O3 -spirv -fvk-u-shift 4 0 -fvk-b-shift 6 0 -Fo CenterCS.spv force.hlsl
    foreach($scene in 0..4){
        ..\adaptive.exe 257 131 $scene > "check-$scene.txt"
        New-Item -ItemType Directory -Force "$scene" | Out-Null
        foreach($name in 'adaptive','color','center'){
            Copy-Item "$name-*.raw" "$scene"
        }
        Write-Output "flags $scene"
    }
} finally { Pop-Location }
