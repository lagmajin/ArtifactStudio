param([ValidateSet(24,25,26)][int]$Stage=24,[switch]$Small)
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
$out=Join-Path $lab '../../../output/ImageAlgebraLab/phase24_26'
$out=Join-Path $out $Stage
$sceneId=1
$shader='Layers.hlsl'
New-Item -ItemType Directory -Force $out | Out-Null
if(!$env:VSCMD_VER){
    & 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
}
Push-Location $out
try {
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "/I$lab/../include" "$lab/compile.cpp" /Fe:compile.exe
    .\compile.exe $Stage
    python -B "$lab/generate.py"
    foreach($e in Get-Content entries.txt){
        $flags=@('-I',".",'-I',"$lab/../phase12",'-I',"$lab/../phase11",'-I',"$lab/../phase10",'-I',"$lab/../phase89",'-I',"$lab/../phase7",'-I',"$lab/../phase5",'-I',"$lab/../phase6",'-T','cs_6_0','-E',$e,'-O3',"-DSTAGE=$Stage")
        if($e -eq 'CompactCS'){ $flags+='-DCOMPACT=1' }
        & "$env:VULKAN_SDK/Bin/dxc.exe" @flags -Fo "$e.dxil" "$lab/$shader"
        & "$env:VULKAN_SDK/Bin/dxc.exe" @flags -spirv -fvk-u-shift 4 0 -fvk-b-shift 6 0 -Fo "$e.spv" "$lab/$shader"
        & "$env:VULKAN_SDK/Bin/spirv-val.exe" "$e.spv"
    }
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "/I$env:VULKAN_SDK/Include" adaptive.cpp "$env:VULKAN_SDK/Lib/vulkan-1.lib" /Fe:adaptive.exe
    foreach($scene in 0..6){
        New-Item -ItemType Directory -Force "$scene" | Out-Null
        Copy-Item *.spv "$scene"
        Push-Location "$scene"
        try { ..\adaptive.exe 257 131 $scene > check-257.txt } finally { Pop-Location }
    }
    if(!$Small){
        foreach($w in 3840,7680){
            foreach($scene in @($sceneId)){
                .\adaptive.exe $w ($w*9/16) $scene timing > "$scene/time-$w.txt"
                Write-Output "timed $w $scene"
            }
        }
        foreach($w in 3840,7680){
            foreach($scene in @($sceneId)){ .\adaptive.exe $w ($w*9/16) $scene > "$scene/check-$w.txt" }
        }
    }
} finally { Pop-Location }
