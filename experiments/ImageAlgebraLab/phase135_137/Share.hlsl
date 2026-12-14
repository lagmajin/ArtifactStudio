// 0 and 1 recompute, 2 writes light, 3 and 4 consume, 5 shares registers.
Texture2D<float4> src, saved;
RWTexture2D<float4> dst, warm;
SamplerState samplerLinearClamp;
cbuffer Params {uint2 sizeOut; uint2 unused;};
[numthreads(16,16,1)]
void main(uint3 id:SV_DispatchThreadID){
    uint2 p=id.xy;
    if(any(p>=sizeOut))return;
#if PASS == 3 || PASS == 4
    float3 v=saved[p].rgb;
#else
    float2 uv=(p+.5)/sizeOut;
    precise float3 v=0;
    [unroll] for(int i=1;i<=TAPS;i++){
        float2 q=lerp(uv,float2(.37,.28),i*(.18/TAPS));
        float3 bright=saturate((src.SampleLevel(samplerLinearClamp,q,0).rgb-.55)/.45);
        v+=bright*((TAPS+1-i)*(1.2/(TAPS*(TAPS+1))));
    }
#endif
#if PASS == 2
    dst[p]=float4(v,1);
#else
    float3 c=src[p].rgb;
#if PASS == 0 || PASS == 3 || PASS == 5
    precise float3 a=c+(1-c)*v;
    dst[p]=float4(a,1);
#endif
#if PASS == 1 || PASS == 4 || PASS == 5
    precise float3 b=c+(1-c)*(v*float3(1,.6,.25));
    warm[p]=float4(b,1);
#endif
#endif
}
