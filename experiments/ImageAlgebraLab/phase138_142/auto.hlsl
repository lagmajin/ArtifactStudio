Texture2D<float4> src;
RWTexture2D<float4> dst, warm;
SamplerState samplerLinearClamp;
cbuffer Params {uint2 sizeOut; uint2 unused;};
float3 rays(uint2 p,float2 center){
    float2 uv=(p+.5)/sizeOut;
    precise float3 v=0;
    [unroll] for(int i=1;i<=TAPS;i++){
        float2 q=lerp(uv,center,i*(.18/TAPS));
        float3 bright=saturate((src.SampleLevel(samplerLinearClamp,q,0).rgb-.55)/.45);
        v+=bright*((TAPS+1-i)*(1.2/(TAPS*(TAPS+1))));
    }
    return v;
}
[numthreads(16,16,1)]
void main(uint3 id:SV_DispatchThreadID){
    uint2 p=id.xy;
    if(any(p>=sizeOut))return;
        precise float3 v0=src[p].rgb;
    precise float3 v1=1-v0;
    precise float3 v2=rays(p,float2(.37,.28));
    precise float3 v3=v1*v2;
    precise float3 v4=v0+v3;
    dst[p]=float4(v4,1);
    precise float3 v5=float3(1,.6,.25);
    precise float3 v6=v2*v5;
    precise float3 v7=v1*v6;
    precise float3 v8=v0+v7;
    warm[p]=float4(v8,1);
}
