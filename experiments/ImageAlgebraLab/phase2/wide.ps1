$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
& 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
$out=Join-Path $lab '../../../output/ImageAlgebraLab/phase2/wide'
New-Item -ItemType Directory -Force $out | Out-Null
Push-Location $out
try {
    Copy-Item ../*.spv .
    python "$lab/wide.py"
    & "$env:VULKAN_SDK/Bin/dxc.exe" -T cs_6_0 -E FlowWideCS -O3 -Fo FlowWideCS.dxil "$lab/Wide.hlsl"
    & "$env:VULKAN_SDK/Bin/dxc.exe" -T cs_6_0 -E FlowWideCS -O3 -spirv -fvk-u-shift 1 0 -fvk-b-shift 2 0 -Fo FlowWideCS.spv "$lab/Wide.hlsl"
    & "$env:VULKAN_SDK/Bin/spirv-val.exe" FlowWideCS.spv
    foreach($n in 'wide','ramp'){
        & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "/I$lab/.." "/I$env:VULKAN_SDK/Include" "$n.cpp" "$env:VULKAN_SDK/Lib/vulkan-1.lib" "/Fe:$n.exe"
    }
    foreach($w in 3840,7680){
        .\wide.exe $w ($w*9/16) 64 timing > "long-$w-64.txt"
        Write-Output "time $w"
    }
    foreach($w in 3840,7680){
        .\wide.exe $w ($w*9/16) 64 > "short-$w-64.txt"
        Write-Output "raw $w"
    }
    New-Item -ItemType Directory -Force ramp | Out-Null
    Copy-Item *.spv ramp
    Push-Location ramp
    try {
        ..\ramp.exe 257 131 64 > small.txt
        ..\ramp.exe 3840 2160 64 > medium.txt
    } finally { Pop-Location }
} finally { Pop-Location }
