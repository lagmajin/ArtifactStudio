$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
$out="$lab/../../../output/ImageAlgebraLab/phase58"
New-Item -ItemType Directory -Force $out | Out-Null
if(!$env:VSCMD_VER){
    & 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
}
Push-Location $out
try {
    & V:/clang-sloc/build/bin/clang-cl.exe /std:c++latest /O2 /EHsc /UNDEBUG /DPLATFORM_WIN32=1 /DNOMINMAX "/I$lab/../include" "/I$lab/../../../libs/DiligentEngine/DiligentCore" "$lab/test.cpp" /Fe:record.exe
    .\record.exe
    foreach($e in 'ComposeCS','ShadeCS','FusedCS'){
        $argsDX=@('-E',$e,'-T','cs_6_0','-O3')
        & "$env:VULKAN_SDK/Bin/dxc.exe" @argsDX -Fo "$e.dxil" "$lab/Record.hlsl"
        & "$env:VULKAN_SDK/Bin/dxc.exe" @argsDX -spirv -fvk-u-shift 4 0 -fvk-b-shift 6 0 -Fo "$e.spv" "$lab/Record.hlsl"
        & "$env:VULKAN_SDK/Bin/spirv-val.exe" "$e.spv"
    }
} finally { Pop-Location }
