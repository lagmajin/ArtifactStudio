$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
& 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
$out=Join-Path $lab '../../../output/ImageAlgebraLab/phase2/temporal'
New-Item -ItemType Directory -Force $out | Out-Null
Push-Location $out
try {
    Copy-Item ../*.spv .
    $s=Get-Content ../effects.cpp -Raw
    $s=$s.Replace('if(argc!=4 && argc!=5)','if(argc!=5)').Replace('timingOnly=argc==5','timingOnly=false').Replace('timingOnly?30:5, reps=timingOnly?200:20','0, reps=2').Replace('float(std::atof(argv[3])),17','float(std::atof(argv[3])),U(std::atoi(argv[4]))')
    if(!$s.Contains('U(std::atoi(argv[4]))')){throw 'frame substitution failed'}
    [IO.File]::WriteAllText((Join-Path $out 'sequence.cpp'),$s)
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "/I$lab/.." "/I$env:VULKAN_SDK/Include" sequence.cpp "$env:VULKAN_SDK/Lib/vulkan-1.lib" /Fe:sequence.exe
    python -B "$lab/temporal.py"
} finally { Pop-Location }
