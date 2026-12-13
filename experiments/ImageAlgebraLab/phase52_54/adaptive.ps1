param([int[]]$Stages=@(52,53,54),[switch]$Small,[switch]$LargeOnly)
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
$out=Join-Path $lab '../../../output/ImageAlgebraLab/phase55'
New-Item -ItemType Directory -Force $out | Out-Null
if(!$env:VSCMD_VER){
    & 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
}
Push-Location $out
try {
    python -B "$lab/adaptive.py"
    foreach($e in 'ComposeCS','ShadeCS','FusedCS','MaskCS','ReduceCS','CachedCS','SmallCS','WaveCS','BatchCS'){
        $flags=@('-T','cs_6_0','-E',$e,'-O3')
        & "$env:VULKAN_SDK/Bin/dxc.exe" @flags -Fo "$e.dxil" "Cover.hlsl"
        & "$env:VULKAN_SDK/Bin/dxc.exe" @flags -spirv -fvk-u-shift 4 0 -fvk-b-shift 6 0 -Fo "$e.spv" "Cover.hlsl"
        & "$env:VULKAN_SDK/Bin/spirv-val.exe" "$e.spv"
    }
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "/I$lab/../include" "/I$lab" "/I$env:VULKAN_SDK/Include" adaptive.cpp "$env:VULKAN_SDK/Lib/vulkan-1.lib" /Fe:adaptive.exe
    foreach($stage in $Stages){
        if($stage -lt 52 -or $stage -gt 54){throw 'Invalid stage'}
        $scenario=@(31,33,30)[$stage-52]
        New-Item -ItemType Directory -Force "$stage" | Out-Null
        if(!$LargeOnly){
            foreach($scene in 0..6){
                New-Item -ItemType Directory -Force "$stage/$scene" | Out-Null
                Copy-Item *.spv "$stage/$scene"
                Push-Location "$stage/$scene"
                try { ..\..\adaptive.exe 257 131 $scene $scenario > check-257.txt } finally { Pop-Location }
            }
        }
        if(!$Small){
            foreach($w in 3840,7680){
                .\adaptive.exe $w ($w*9/16) 1 $scenario timing > "$stage/time-$w.txt"
                .\adaptive.exe $w ($w*9/16) 1 $scenario > "$stage/check-$w.txt"
                Write-Output "verified run $stage $w"
            }
        }
    }
} finally { Pop-Location }
