$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
$out=Join-Path $lab '../../../output/ImageAlgebraLab/phase2'
New-Item -ItemType Directory -Force $out | Out-Null
& 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
Push-Location $out
try {
    python "$lab/generate.py"
    $timing=foreach($entry in Get-Content entries.txt){
        $watch=[Diagnostics.Stopwatch]::StartNew()
        & "$env:VULKAN_SDK/Bin/dxc.exe" -T cs_6_0 -E $entry -O3 -Fo "$entry.dxil" "$lab/Effects.hlsl"
        $dx=$watch.Elapsed.TotalMilliseconds
        $watch.Restart()
        & "$env:VULKAN_SDK/Bin/dxc.exe" -T cs_6_0 -E $entry -O3 -spirv -fvk-u-shift 1 0 -fvk-b-shift 2 0 -Fo "$entry.spv" "$lab/Effects.hlsl"
        $vk=$watch.Elapsed.TotalMilliseconds
        & "$env:VULKAN_SDK/Bin/spirv-val.exe" "$entry.spv"
        [pscustomobject]@{entry=$entry;dxilMs=$dx;spirvMs=$vk}
    }
    $timing | Export-Csv compile.csv -NoTypeInformation
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "/I$lab/.." "/I$env:VULKAN_SDK/Include" effects.cpp "$env:VULKAN_SDK/Lib/vulkan-1.lib" /Fe:effects.exe
} finally { Pop-Location }
