// Standalone 1D curves LUT extra pass, applied as an extra stage.
//
// phase401_404 LUT/Curves variant of phase397_400/Grade.hlsl (itself the hue
// variant of phase187/Grade.hlsl): the per-pixel op is a 256-entry table Load
// instead of affine grade or hue rotation. File/entry/dxil names (Grade.hlsl,
// GradeCS, grade.dxil) are kept so the phase187/397 probe.cpp/build.ps1 harness
// runs. This is the "independent fourth stage": full-frame read plus write.
cbuffer Params {uint2 Size;};
Texture2D<float4> Background;
RWTexture2D<float4> Output;
Texture2D<float4> Lut;
float3 applyCurves(float3 rgb){
    float3 u = saturate(rgb);
    int3 idx = clamp((int3)floor(u*255.0+0.5), int3(0,0,0), int3(255,255,255));
    float r = Lut.Load(int3(idx.r,0,0)).r;
    float g = Lut.Load(int3(idx.g,0,0)).g;
    float b = Lut.Load(int3(idx.b,0,0)).b;
    return float3(r,g,b);
}
[numthreads(16,16,1)]
void GradeCS(uint3 id:SV_DispatchThreadID){
    if(any(id.xy>=Size))return;
    precise float4 c=Background.Load(int3(int2(id.xy),0));
    precise float3 g=applyCurves(c.rgb);
    Output[int2(id.xy)]=float4(g,c.a);
}
