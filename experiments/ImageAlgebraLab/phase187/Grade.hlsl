// A standalone per channel affine grade, applied as an extra pass.
//
// The pass reads the previous stage result and writes a new surface. It is the
// "fourth stage" variant of the experiment: the cost of adding a stage that
// touches every pixel once, instead of folding the grade into the last stage.
cbuffer Params {uint2 Size;};
Texture2D<float4> Background;
RWTexture2D<float4> Output;
#ifndef GRADE_GAIN
#define GRADE_GAIN float3(1.02,1.0,0.98)
#endif
#ifndef GRADE_LIFT
#define GRADE_LIFT float3(0.01,-0.005,0.02)
#endif
[numthreads(16,16,1)]
void GradeCS(uint3 id:SV_DispatchThreadID){
    if(any(id.xy>=Size))return;
    precise float4 c=Background.Load(int3(int2(id.xy),0));
    precise float3 g=c.rgb*GRADE_GAIN+GRADE_LIFT;
    Output[int2(id.xy)]=float4(g,c.a);
}
