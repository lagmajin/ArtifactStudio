$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
$out=Join-Path $lab '../../../output/ImageAlgebraLab/phase5/joint'
New-Item -ItemType Directory -Force $out | Out-Null
& 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
Push-Location $out
try {
    Copy-Item ../*.spv .
    foreach($e in 'FirstCS','JointCS') {
        & "$env:VULKAN_SDK/Bin/dxc.exe" -T cs_6_0 -E $e -O3 -Fo "$e.dxil" "$lab/Joint.hlsl"
        & "$env:VULKAN_SDK/Bin/dxc.exe" -T cs_6_0 -E $e -O3 -spirv -fvk-u-shift 4 0 -fvk-b-shift 6 0 -Fo "$e.spv" "$lab/Joint.hlsl"
        & "$env:VULKAN_SDK/Bin/spirv-val.exe" "$e.spv"
    }
    $s=(Get-Content ../temporal.cpp -Raw).Replace('"InlineCS"','"FirstCS"').Replace('"inline"','"first"').Replace('"ringCold"','"joint"').Replace('.75f','.73f')
    $s=$s.Replace('"ReuseCS"};','"ReuseCS","JointCS"};').Replace('pipe[9]','pipe[10]')
    $start=$s.IndexOf('VkPipeline pipe[10]')
    if($start -lt 0 -or !$s.Contains('"JointCS"};')){throw 'shader list'}
    $end=$s.IndexOf('char path[64]', $start)
    $s=$s.Substring(0,$start)+$s.Substring($start,$end-$start).Replace('i<9','i<10')+$s.Substring($end)
    $s=$s.Replace('dispatch(1,1); sync(); dispatch(2,2); sync(); dispatch(6,5);','dispatch(9,4);')
    if(!$s.Contains('dispatch(9,4);')){throw 'dispatch'}
    [IO.File]::WriteAllText((Join-Path $out 'joint.cpp'),$s)
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "/I$lab" "/I$env:VULKAN_SDK/Include" joint.cpp "$env:VULKAN_SDK/Lib/vulkan-1.lib" /Fe:joint.exe
    .\joint.exe 257 131 > check-257.txt
    foreach($w in 3840,7680){ .\joint.exe $w ($w*9/16) timing > "time-$w.txt"; Write-Output "timed $w" }
    foreach($w in 3840,7680){ .\joint.exe $w ($w*9/16) > "check-$w.txt"; Write-Output "checked $w" }
} finally { Pop-Location }
