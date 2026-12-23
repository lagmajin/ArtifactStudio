// Phase369 stage 3: apply the per channel gain to every pixel.
//
// The colour channels are scaled by the gain, the alpha is passed through.
cbuffer Constants {uint2 Size; uint2 AreaOrigin; uint2 AreaSize; uint Mode;};
Texture2D<float4> Source;
StructuredBuffer<float4> Gain;
RWTexture2D<float4> Destination;
[numthreads(16,16,1)]
void Apply(uint3 id:SV_DispatchThreadID){
    if(any(id.xy>=Size))return;
    float4 p=Source.Load(int3(int2(id.xy),0));
    float4 g=Gain[0];
    Destination[int2(id.xy)]=float4(p.x*g.x,p.y*g.y,p.z*g.z,p.w);
}
