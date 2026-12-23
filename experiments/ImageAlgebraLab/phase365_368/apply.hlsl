// Phase365 stage 3: apply the gain to every pixel.
//
// The gain is clamp(key / luminance, 0.25, 4.0) with key = 0.18, where the
// luminance is the Rec.709 weighted mean of the averaged RGB. Only the colour
// channels are scaled, the alpha is passed through.
cbuffer Constants {uint2 Size; uint2 AreaOrigin; uint2 AreaSize;};
Texture2D<float4> Source;
StructuredBuffer<float4> Mean;
RWTexture2D<float4> Destination;
[numthreads(16,16,1)]
void Apply(uint3 id:SV_DispatchThreadID){
    if(any(id.xy>=Size))return;
    float4 c=Source.Load(int3(int2(id.xy),0));
    float3 mean=Mean[0].rgb;
    float lum=dot(mean,float3(0.2126,0.7152,0.0722));
    float gain=clamp(0.18/max(lum,1e-8),0.25,4.0);
    Destination[int2(id.xy)]=float4(c.rgb*gain,c.a);
}
