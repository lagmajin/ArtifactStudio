param()
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$lab=$PSScriptRoot
$root=(Resolve-Path "$lab/../../..").Path
$b="$root/out/build/x64-Debug-Agent-Clang24SLOC"
$pix="$b/WinPixEventRuntime/bin/x64"
$out="$root/output/ImageAlgebraLab/phase176"
New-Item -ItemType Directory -Force $out | Out-Null
if(!$env:VSCMD_VER){
    & 'C:/Program Files/Microsoft Visual Studio/18/Community/Common7/Tools/Launch-VsDevShell.ps1' -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
}
$libs=(Get-ChildItem "$b/libs/DiligentEngine/DiligentCore" -Recurse -Filter *.lib).FullName
$old=$env:PATH
Push-Location $out
try {
    $env:PATH="$pix;$env:VULKAN_SDK/Bin;$old"
    $dxc="$env:VULKAN_SDK/Bin/dxc.exe"
    & $dxc -E TileCS -T cs_6_0 -O3 -Gis -DX=16 -DEFFECT=0 -Fo blur.dxil "$lab/../phase93_98/Local.hlsl"
    # the inherited 16x16 fused kernel, used as the numerical reference
    & $dxc -E PairCS -T cs_6_0 -O3 -Gis -Fo inherited16x16.dxil "$lab/../phase161_165/Cached.hlsl"
    $keepPref=$PSNativeCommandUseErrorActionPreference
    $PSNativeCommandUseErrorActionPreference=$false
    $keepEap=$ErrorActionPreference
    $ErrorActionPreference='Continue'
    foreach($shape in @(@(16,16),@(32,8),@(32,16))){
        $x=$shape[0];$h=$shape[1]
        $out="fused$x`x$h.dxil"
        $err="$out.rejected.txt"
        & $dxc -E PairCS -T cs_6_0 -O3 -Gis "-DX=$x" "-DH=$h" -Fo $out "$lab/FusedTile.hlsl" 2> $err | Out-Null
        if($LASTEXITCODE){
            "REJECTED $x x $h (see $err)"
            Remove-Item $out -ErrorAction SilentlyContinue
        } else {
            Remove-Item $err -ErrorAction SilentlyContinue
        }
    }
    $ErrorActionPreference=$keepEap
    $PSNativeCommandUseErrorActionPreference=$keepPref
    Start-Sleep -Milliseconds 500
    $flags=@('/std:c++latest','/O2','/EHsc','/MDd','/DPLATFORM_WIN32=1','/DNOMINMAX','/DDILIGENT_DEBUG','/DDILIGENT_DEVELOPMENT','/DD3D12_SUPPORTED=1','/DVULKAN_SUPPORTED=1','/DUSE_D3D12_LOADER=1','/DDILIGENT_ENABLE_D3D_NVAPI','/DDILIGENT_USE_PIX','/DDEBUG')
    # The measurement harness of this phase lives in phase175 (the rectangle list
    # substitution) and phase177 (the tile shape variants). The standalone probe
    # written here crashed on the host side and was removed instead of leaving a
    # broken executable in the tree.
} finally { Pop-Location; $env:PATH=$old }
