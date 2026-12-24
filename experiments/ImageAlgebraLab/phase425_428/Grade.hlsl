// Standalone sepia / channel-mixer extra pass, applied as an extra stage.
//
// phase425_428 sepia variant of phase421_424/Grade.hlsl (white balance) and
// phase187/Grade.hlsl (affine grade): the per-pixel op is the same fixed 3x3
// sepia matrix as FusedGrade.hlsl. File/entry/dxil names (Grade.hlsl, GradeCS,
// grade.dxil) are kept so the phase187/397/405/417/421 probe.cpp/build.ps1
// harness runs unchanged. This is the "independent fourth stage": it reads the
// previous result and writes a new surface, so its cost is a full-frame read
// plus write.
cbuffer Params {uint2 Size;};
Texture2D<float4> Background;
RWTexture2D<float4> Output;
float3 applySepia(float3 v){
    precise float r = 0.393*v.r + 0.769*v.g + 0.189*v.b;
    precise float g = 0.349*v.r + 0.686*v.g + 0.168*v.b;
    precise float b = 0.272*v.r + 0.534*v.g + 0.131*v.b;
    return float3(r, g, b);
}
[numthreads(16,16,1)]
void GradeCS(uint3 id:SV_DispatchThreadID){
    if(any(id.xy>=Size))return;
    precise float4 c=Background.Load(int3(int2(id.xy),0));
    precise float3 g=applySepia(c.rgb);
    Output[int2(id.xy)]=float4(g,c.a);
}
