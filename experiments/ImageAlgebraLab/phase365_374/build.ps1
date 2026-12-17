param()
# Builds the phase365_374 probe.
#
# The standard toolchain documented in the lab HANDOVER is the Diligent build
# tree x64-Debug-Agent-Clang24SLOC, the modified clang-cl on V: and the Vulkan
# SDK. On a machine where those are absent this script falls back to the local
# Diligent debug build, the Visual Studio clang-cl and the Windows SDK dxc, and
# says so loudly. The GPU timestamps do not depend on the host compiler, but a
# fallback run must be recorded as non-standard in the phase README.
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
$root=(Resolve-Path "$lab/../../..").Path
$stdBuild="$root/out/build/x64-Debug-Agent-Clang24SLOC"
$localBuild="$root/out/build/x64-Debug-Agent"
$stdClang='V:/clang-sloc/build/bin/clang-cl.exe'
$vsClang='C:/Program Files/Microsoft Visual Studio/18/Community/VC/Tools/Llvm/bin/clang-cl.exe'
$sdkDxc='C:/Program Files (x86)/Windows Kits/10/bin/10.0.26100.0/x64'
$b=if(Test-Path $stdBuild){$stdBuild}else{$localBuild}
$clang=if(Test-Path $stdClang){$stdClang}else{$vsClang}
$dxcDir=if($env:VULKAN_SDK){"$env:VULKAN_SDK/Bin"}else{$sdkDxc}
$pix="$b/WinPixEventRuntime/bin/x64"
$out="$root/output/ImageAlgebraLab/phase365_374"
if(!(Test-Path $b)){throw "Missing Diligent build tree: $b"}
if(!(Test-Path $clang)){throw "Missing clang-cl: $clang"}
if(!(Test-Path "$dxcDir/dxc.exe")){throw "Missing dxc: $dxcDir"}
Write-Host "build tree: $b"
Write-Host "clang-cl:   $clang"
Write-Host "dxc:        $dxcDir"
if($b -ne $stdBuild -or $clang -ne $stdClang){Write-Warning "Non-standard toolchain (fallback). Record this in the phase README."}
New-Item -ItemType Directory -Force $out | Out-Null
if(!$env:VSCMD_VER){
    & 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
}
$libs=(Get-ChildItem "$b/libs/DiligentEngine/DiligentCore" -Recurse -Filter *.lib).FullName
$old=$env:PATH
Push-Location $out
try {
    $env:PATH="$pix;$dxcDir;$old"
    Copy-Item "$lab/probe.cpp" "$out/probe.cpp" -Force
    $dxc="$dxcDir/dxc.exe"
    # The blur stage and the inherited fused tail come from existing shaders.
    & $dxc -E TileCS -T cs_6_0 -O3 -Gis -DX=16 -DEFFECT=0 -Fo full.dxil "$lab/../phase93_98/Local.hlsl"
    & $dxc -E PairCS -T cs_6_0 -O3 -Gis -DSKIP=1 -Fo skip.dxil "$lab/../phase161_165/Cached.hlsl"
    # The fifth stage variants: one define each.
    $tails=@(@('grade','0'),@('hue','1'),@('sat','2'),@('lut','3'),@('lutm','4'),@('lutt','5'),@('lutrev','6'),@('accum','7'))
    foreach($t in $tails){
        & $dxc -E PairCS -T cs_6_0 -O3 -Gis -DSKIP=1 "-DSTAGE5=$($t[1])" -Fo "$($t[0]).dxil" "$lab/FusedFifth.hlsl"
    }
    Start-Sleep -Milliseconds 500
    $flags=@('--target=x86_64-pc-windows-msvc','/std:c++latest','/O2','/EHsc','/MDd','/DPLATFORM_WIN32=1','/DNOMINMAX','/DDILIGENT_DEBUG','/DDILIGENT_DEVELOPMENT','/DD3D12_SUPPORTED=1','/DVULKAN_SUPPORTED=1','/DUSE_D3D12_LOADER=1','/DDILIGENT_ENABLE_D3D_NVAPI','/DDILIGENT_USE_PIX','/DDEBUG')
    & $clang @flags "/I$lab/../include" "/I$root/libs/DiligentEngine/DiligentCore" "$lab/probe.cpp" /Fe:probe.exe /link @libs "$pix/WinPixEventRuntime.lib" "$b/_deps/nvapi-src/amd64/nvapi64.lib" dxgi.lib dxguid.lib d3d12.lib d3dcompiler.lib user32.lib shell32.lib ole32.lib advapi32.lib comdlg32.lib
} finally { Pop-Location; $env:PATH=$old }
