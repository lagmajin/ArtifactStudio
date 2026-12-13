$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
if(!$env:VSCMD_VER){
    & 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
}
Push-Location "$lab/../../../output/ImageAlgebraLab/phase55"
try {
    $s=Get-Content adaptive.cpp -Raw
    $s=$s.Replace('timingOnly?7u:6u','timingOnly?1u:6u').Replace('timingOnly?(step+j)%7:j','timingOnly?U(std::atoi(argv[5])):j')
    if(!$s.Contains('timingOnly?U(std::atoi(argv[5])):j')){throw 'loop'}
    [IO.File]::WriteAllText("$PWD/solo.cpp",$s)
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc "/I$lab" "/I$lab/../include" "/I$env:VULKAN_SDK/Include" solo.cpp "$env:VULKAN_SDK/Lib/vulkan-1.lib" /Fe:solo.exe
    foreach($stage in 52,54){
        $scenario=if($stage -eq 52){31}else{30}
        foreach($round in 0,1){
            $ids=if($round){5..1}else{1..5}
            foreach($id in $ids){
                .\solo.exe 7680 4320 1 $scenario $id > "$stage/solo-$round-$id.txt"
            }
        }
    }
    python -B "$lab/solo.py"
} finally { Pop-Location }
