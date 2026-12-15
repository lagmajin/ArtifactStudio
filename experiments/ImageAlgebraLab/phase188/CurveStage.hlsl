// A standalone per channel curve, applied as an extra pass.
//
// The pass reads the previous stage result and writes a new surface. The curve
// is a variable width table per channel sampled with a linear interpolation.
cbuffer Params {uint2 Size;};
Texture2D<float4> Background;
Texture2D<float4> Curve;
RWTexture2D<float4> Output;

float curve1(float v,int ch){
    uint width,height;
    Curve.GetDimensions(width,height);
    precise float t=saturate(v)*float(width-1);
    precise float i0=floor(t);
    precise float f=t-i0;
    precise int x0=int(i0);
    precise int x1=min(x0+1,int(width)-1);
    precise float a=Curve.Load(int3(x0,ch,0)).r;
    precise float b=Curve.Load(int3(x1,ch,0)).r;
    return lerp(a,b,f);
}

[numthreads(16,16,1)]
void CurveCS(uint3 id:SV_DispatchThreadID){
    if(any(id.xy>=Size))return;
    precise float4 c=Background.Load(int3(int2(id.xy),0));
    precise float3 curved=float3(curve1(c.r,0),curve1(c.g,1),curve1(c.b,2));
    Output[int2(id.xy)]=float4(curved,c.a);
}
