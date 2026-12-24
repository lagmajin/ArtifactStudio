// Standalone saturation extra pass, applied as an extra stage.
//
// phase405_408 saturation variant of phase397_400/Grade.hlsl (hue) and
// phase187/Grade.hlsl (affine grade): the per-pixel op is the same Rec.709
// luma-preserving saturation y + SAT*(v-y) as FusedGrade.hlsl. File/entry/dxil
// names (Grade.hlsl, GradeCS, grade.dxil) are kept so the phase187/397
// probe.cpp/build.ps1 harness runs unchanged. This is the "independent fourth
// stage": it reads the previous result and writes a new surface, so its cost is
// a full-frame read plus write.
cbuffer Params {uint2 Size;};
Texture2D<float4> Background;
RWTexture2D<float4> Output;
static const float3 LUMA3 = float3(0.2126,0.7152,0.0722);
#ifndef SATURATION
#define SATURATION 1.3
#endif
float3 applySaturation(float3 v){
    precise float y = dot(v, LUMA3);
    precise float3 yv = float3(y,y,y);
    return yv + (float)SATURATION*(v - yv);
}
[numthreads(16,16,1)]
void GradeCS(uint3 id:SV_DispatchThreadID){
    if(any(id.xy>=Size))return;
    precise float4 c=Background.Load(int3(int2(id.xy),0));
    precise float3 g=applySaturation(c.rgb);
    Output[int2(id.xy)]=float4(g,c.a);
}
