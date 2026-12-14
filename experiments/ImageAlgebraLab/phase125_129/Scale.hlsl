Texture2D<float4> src;
SamplerState samplerLinearClamp;
RWTexture2D<float4> dst;
cbuffer Params { uint2 sizeOut, sizeIn; };
#if AMD
#define A_GPU 1
#define A_HLSL 1
#include "ffx_a.h"
AF4 FsrEasuRF(AF2 p){return src.GatherRed(samplerLinearClamp,p);}
AF4 FsrEasuGF(AF2 p){return src.GatherGreen(samplerLinearClamp,p);}
AF4 FsrEasuBF(AF2 p){return src.GatherBlue(samplerLinearClamp,p);}
#define FSR_EASU_F 1
#include "ffx_fsr1.h"
#endif
[numthreads(16,16,1)]
void main(uint3 id:SV_DispatchThreadID){
    if(any(id.xy>=sizeOut))return;
#if AMD
    uint4 a,b,c,d;
    FsrEasuCon(a,b,c,d,sizeIn.x,sizeIn.y,sizeIn.x,sizeIn.y,sizeOut.x,sizeOut.y);
    float3 rgb;
    FsrEasuF(rgb,id.xy,a,b,c,d);
    dst[id.xy]=float4(rgb,1);
#else
    dst[id.xy]=src.SampleLevel(samplerLinearClamp,(id.xy+.5)/sizeOut,0);
#endif
}
