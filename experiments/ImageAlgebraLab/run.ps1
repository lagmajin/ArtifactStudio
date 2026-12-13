param([switch]$CompileOnly)
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
$out=Join-Path $lab '../../output/ImageAlgebraLab'
New-Item -ItemType Directory -Force $out | Out-Null
& 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
Push-Location $out
try {
    foreach($entry in 'BlurCS','WarpCS','HorizontalCS','VerticalCS','InlineCS','FoldCS','TileCS','SharedBlurCS','OrderedCS'){
        & "$env:VULKAN_SDK/Bin/dxc.exe" -T cs_6_0 -E $entry -O3 -Fo "$entry.dxil" "$lab/Warp.hlsl"
        & "$env:VULKAN_SDK/Bin/dxc.exe" -T cs_6_0 -E $entry -O3 -spirv -fvk-u-shift 1 0 -fvk-b-shift 2 0 -Fo "$entry.spv" "$lab/Warp.hlsl"
        & "$env:VULKAN_SDK/Bin/spirv-val.exe" "$entry.spv"
    }
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "/I$env:VULKAN_SDK/Include" "$lab/probe.cpp" "$env:VULKAN_SDK/Lib/vulkan-1.lib" /Fe:probe.exe
    if(!$CompileOnly) {
        foreach($size in @(@(257,131),@(3840,2160),@(7680,4320))) {
            foreach($a in 8,64) {
                .\probe.exe $size[0] $size[1] $a | Tee-Object -FilePath "$($size[0])-$a.txt"
            }
        }
    }
} finally { Pop-Location }
