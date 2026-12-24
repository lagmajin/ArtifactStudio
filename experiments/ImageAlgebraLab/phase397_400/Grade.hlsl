// Standalone hue-rotation extra pass, applied as an extra stage.
//
// phase397_400 hue variant of phase187/Grade.hlsl: the per-channel affine grade
// is replaced by the same Rec.709 luma-axis hue rotation as FusedGrade.hlsl.
// File/entry/dxil names (Grade.hlsl, GradeCS, grade.dxil) are kept so the
// phase187 probe.cpp/build.ps1 harness runs unchanged. This is the "independent
// fourth stage" form: it reads the previous result and writes a new surface, so
// its cost is a full-frame read plus write.
cbuffer Params {uint2 Size;};
Texture2D<float4> Background;
RWTexture2D<float4> Output;
static const float3 LUMA3 = float3(0.2126,0.7152,0.0722);
#ifndef HUE_ANGLE
#define HUE_ANGLE 0.5235987756
#endif
float3 hueRotate(float3 v){
    float3 k = normalize(LUMA3);
    precise float c = cos((float)HUE_ANGLE);
    precise float s = sin((float)HUE_ANGLE);
    precise float3 vc = v*c;
    precise float3 kv = cross(k,v);
    precise float3 ks = kv*s;
    precise float3 kd = k*dot(k,v)*(1.0-c);
    return vc+ks+kd;
}
[numthreads(16,16,1)]
void GradeCS(uint3 id:SV_DispatchThreadID){
    if(any(id.xy>=Size))return;
    precise float4 c=Background.Load(int3(int2(id.xy),0));
    precise float3 g=hueRotate(c.rgb);
    Output[int2(id.xy)]=float4(g,c.a);
}
