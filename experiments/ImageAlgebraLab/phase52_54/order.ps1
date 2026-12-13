$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
if(!$env:VSCMD_VER){
    & 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
}
Push-Location "$lab/../../../output/ImageAlgebraLab/phase55"
try {
    $s=Get-Content adaptive.cpp -Raw
    if(!$s.Contains('U mode=timingOnly?(step+j)%7:j;')){throw 'Unexpected loop'}
    [IO.File]::WriteAllText("$PWD/order.cpp",$s.Replace('U mode=timingOnly?(step+j)%7:j;','U mode=timingOnly?(step+j)%7:j; if(timingOnly && (mode==1 || mode==2)) mode=3-mode;'))
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "/I$lab" "/I$lab/../include" "/I$env:VULKAN_SDK/Include" order.cpp "$env:VULKAN_SDK/Lib/vulkan-1.lib" /Fe:order.exe
    foreach($stage in 52,54){
        $scenario=if($stage -eq 52){31}else{30}
        foreach($w in 3840,7680){
            .\order.exe $w ($w*9/16) 1 $scenario timing > "$stage/order-$w.txt"
        }
    }
} finally { Pop-Location }
