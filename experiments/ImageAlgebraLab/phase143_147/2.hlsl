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

float3 sampleRay(int2 p){
    return rays(uint2(clamp(p,0,int2(sizeOut)-1)),float2(.37,.28));
}
[numthreads(16,16,1)]
void main(uint3 id:SV_DispatchThreadID,uint3 lane:SV_GroupThreadID){
    int2 p=int2(id.xy);
    if(any(id.xy>=sizeOut))return;
    precise float3 L=sampleRay(p+int2(-1,0));
    precise float3 C=sampleRay(p+int2(0,0));
    precise float3 R=sampleRay(p+int2(1,0));
    precise float3 dstValue=src[p].rgb+(1-src[p].rgb)*((L+2*C+R)*.25);
    dst[p]=float4(dstValue,1);
    precise float3 warmValue=abs(R-L);
    warm[p]=float4(warmValue,1);
}
