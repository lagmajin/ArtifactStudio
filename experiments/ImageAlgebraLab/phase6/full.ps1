$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
& 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
Push-Location (Join-Path $lab '../../../output/ImageAlgebraLab/phase6')
try {
    $s=Get-Content relax.cpp -Raw
    $start=$s.IndexOf('    double times[9]')
    $end=$s.IndexOf('    vkDestroyQueryPool')
    if($start -lt 0 -or $end -le $start){throw 'unexpected runner'}
    $s="#include <initializer_list>"+"`n"+$s.Substring(0,$start)+(Get-Content "$lab/full.inc" -Raw)+$s.Substring($end)
    [IO.File]::WriteAllText((Join-Path (Get-Location) 'full.cpp'),$s)
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "/I$env:VULKAN_SDK/Include" full.cpp "$env:VULKAN_SDK/Lib/vulkan-1.lib" /Fe:full.exe
    foreach($w in 257,3840,7680){
        $h=if($w -eq 257){131}else{$w*9/16}
        .\full.exe $w $h | Tee-Object -FilePath "full-$w.txt"
    }
} finally { Pop-Location }
