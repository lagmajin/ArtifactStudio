$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
& 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
Push-Location (Join-Path $lab '../../../output/ImageAlgebraLab/phase3/crossover')
try {
    $s=(Get-Content sine.cpp -Raw).Replace('std::abs(params.a)>64','std::abs(params.a)>512')
    [IO.File]::WriteAllText((Join-Path (Get-Location) 'heavy.cpp'),$s)
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "/I$lab/.." "/I$env:VULKAN_SDK/Include" heavy.cpp "$env:VULKAN_SDK/Lib/vulkan-1.lib" /Fe:heavy.exe
    foreach($n in 256,512){
        .\heavy.exe 3840 2160 $n timing > "long-$n.txt"
        Get-Content "long-$n.txt" | Select-Object -First 5 | ForEach-Object {$_ -replace ' ms .* median',' median'}
    }
    foreach($n in 256,512){ .\heavy.exe 3840 2160 $n > "short-$n.txt" }
} finally { Pop-Location }
