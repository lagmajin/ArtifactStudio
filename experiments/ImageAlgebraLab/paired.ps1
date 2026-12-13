# Paired comparison reuses the two single-dispatch slots in the timing probe.
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
& 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
Push-Location (Join-Path $lab '../../output/ImageAlgebraLab')
try {
    $src=Get-Content -Raw "$lab/probe.cpp"
    $src=$src.Replace('"InlineCS","FoldCS"','"OrderedCS","OrderedCS"').Replace('"inline","fold"','"wide384","wide512"')
    $src=$src.Replace('"%s.spv",names[i]', 'i==4?"capacity384/%s.spv":i==5?"capacity512/%s.spv":"%s.spv",names[i]')
    [IO.File]::WriteAllText((Join-Path (Get-Location) 'paired.cpp'),$src)
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "/I$lab" "/I$env:VULKAN_SDK/Include" paired.cpp "$env:VULKAN_SDK/Lib/vulkan-1.lib" /Fe:paired.exe
    foreach($w in 3840,7680){
        foreach($a in 64,8){
            .\paired.exe $w ($w*9/16) $a timing > "paired-$w-$a.txt"
            Write-Output "$w $a"
        }
    }
} finally { Pop-Location }
