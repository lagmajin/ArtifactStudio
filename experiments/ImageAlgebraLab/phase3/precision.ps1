$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
$out=Join-Path $lab '../../../output/ImageAlgebraLab/phase3/precision'
New-Item -ItemType Directory -Force $out | Out-Null
Push-Location $out
try {
    Copy-Item ../*.spv,../sand.exe .
    $s=Get-Content "$lab/Sand.hlsl" -Raw
    $s=$s.Replace('if(mode==0) return height(a)-height(b);','if(mode==0) { precise float d0=height(a)-height(b); return d0; }')
    [IO.File]::WriteAllText((Join-Path $out 'precise.hlsl'),$s)
    & "$env:VULKAN_SDK/Bin/dxc.exe" -T cs_6_0 -E DirectCS -O3 -spirv -fvk-u-shift 1 0 -fvk-b-shift 2 0 -Fo DirectCS.spv precise.hlsl
    & "$env:VULKAN_SDK/Bin/spirv-val.exe" DirectCS.spv
    foreach($steps in 0,16,64){
        .\sand.exe 257 131 $steps > "small-$steps.txt"
        $ref=(Get-FileHash "257x131_${steps}_reference.raw").Hash
        $direct=(Get-FileHash "257x131_${steps}_direct.raw").Hash
        Write-Output "$steps match $($ref -eq $direct)"
    }
} finally { Pop-Location }
