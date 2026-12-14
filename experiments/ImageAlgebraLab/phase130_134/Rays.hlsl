// 0 native, 1 small color, 2 small light, 3 color EASU, 4 light EASU, 5 light linear
Texture2D<float4> src;
Texture2D<float4> original;
SamplerState samplerLinearClamp;
RWTexture2D<float4> dst;
cbuffer Params { uint2 sizeOut, sizeIn; };
#if PASS == 3 || PASS == 4
#define A_GPU 1
#define A_HLSL 1
#include "ffx_a.h"
AF4 FsrEasuRF(AF2 p){return src.GatherRed(samplerLinearClamp,p);}
AF4 FsrEasuGF(AF2 p){return src.GatherGreen(samplerLinearClamp,p);}
AF4 FsrEasuBF(AF2 p){return src.GatherBlue(samplerLinearClamp,p);}
#define FSR_EASU_F 1
#include "ffx_fsr1.h"
#endif
float3 screen(float3 base,float3 light){
    return base+(1-base)*light;
}
[numthreads(16,16,1)]
void main(uint3 id:SV_DispatchThreadID){
    uint2 size = (PASS==1 || PASS==2) ? sizeIn : sizeOut;
    if(any(id.xy>=size))return;
    float2 uv=(id.xy+.5)/size;
    float3 v=0;
#if PASS <= 2
    [unroll] for(int i=1;i<=32;i++){
        float2 q=lerp(uv,float2(.37,.28),i*(.18/32));
        float3 bright=saturate((src.SampleLevel(samplerLinearClamp,q,0).rgb-.55)/.45);
        v+=bright*((33-i)*(.6/528));
    }
#if PASS == 0
    v=screen(src[id.xy].rgb,v);
#elif PASS == 1
    v=screen(src.SampleLevel(samplerLinearClamp,uv,0).rgb,v);
#endif
#elif PASS == 5
    v=src.SampleLevel(samplerLinearClamp,uv,0).rgb;
#else
    uint4 a,b,c,d;
    FsrEasuCon(a,b,c,d,sizeIn.x,sizeIn.y,sizeIn.x,sizeIn.y,sizeOut.x,sizeOut.y);
    FsrEasuF(v,id.xy,a,b,c,d);
#endif
#if PASS >= 4
    v=screen(original[id.xy].rgb,v);
#endif
    dst[id.xy]=float4(v,1);
}
