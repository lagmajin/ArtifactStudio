// Standalone vignette extra pass, applied as an extra stage.
//
// phase417_420 vignette variant of phase405_408/Grade.hlsl (saturation) and
// phase187/Grade.hlsl (affine grade): the per-pixel op is the same coordinate
// vignette factor 1 - AMOUNT*dot(ndc,ndc) as FusedGrade.hlsl. File/entry/dxil
// names (Grade.hlsl, GradeCS, grade.dxil) are kept so the phase187/397/405
// probe.cpp/build.ps1 harness runs unchanged. This is the "independent fourth
// stage": it reads the previous result and writes a new surface, so its cost is
// a full-frame read plus write.
cbuffer Params {uint2 Size;};
Texture2D<float4> Background;
RWTexture2D<float4> Output;
#ifndef VIGNETTE_AMOUNT
#define VIGNETTE_AMOUNT 0.25
#endif
float3 applyVignette(float3 v, uint3 pid, uint2 sz){
    float2 ndc = (float2(pid.xy)/float2(sz) - 0.5)*2.0;
    precise float d2 = dot(ndc, ndc);
    precise float f = 1.0 - (float)VIGNETTE_AMOUNT*d2;
    return v*f;
}
[numthreads(16,16,1)]
void GradeCS(uint3 id:SV_DispatchThreadID){
    if(any(id.xy>=Size))return;
    precise float4 c=Background.Load(int3(int2(id.xy),0));
    precise float3 g=applyVignette(c.rgb, id, Size);
    Output[int2(id.xy)]=float4(g,c.a);
}
