// Standalone white-balance extra pass, applied as an extra stage.
//
// phase421_424 white-balance variant of phase417_420/Grade.hlsl (vignette) and
// phase187/Grade.hlsl (affine grade): the per-pixel op is the same fixed R/B
// gain warm shift R*1.1, G*1.0, B*0.9 as FusedGrade.hlsl. File/entry/dxil names
// (Grade.hlsl, GradeCS, grade.dxil) are kept so the phase187/397/405/417
// probe.cpp/build.ps1 harness runs unchanged. This is the "independent fourth
// stage": it reads the previous result and writes a new surface, so its cost is
// a full-frame read plus write.
cbuffer Params {uint2 Size;};
Texture2D<float4> Background;
RWTexture2D<float4> Output;
#ifndef WB_AMOUNT
#define WB_AMOUNT 0.1
#endif
float3 applyWhiteBalance(float3 v){
    precise float r = v.r * (1.0 + (float)WB_AMOUNT);
    precise float b = v.b * (1.0 - (float)WB_AMOUNT);
    return float3(r, v.g, b);
}
[numthreads(16,16,1)]
void GradeCS(uint3 id:SV_DispatchThreadID){
    if(any(id.xy>=Size))return;
    precise float4 c=Background.Load(int3(int2(id.xy),0));
    precise float3 g=applyWhiteBalance(c.rgb);
    Output[int2(id.xy)]=float4(g,c.a);
}
