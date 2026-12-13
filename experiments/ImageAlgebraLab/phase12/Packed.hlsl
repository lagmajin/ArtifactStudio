#include "Cache.hlsl"

// These resource slots are unused by the patch filter and encoder entry points.
Texture2D<uint> Codes : register(t3);
RWTexture2D<uint> Encoded : register(u1);
#ifdef NARROW
static const float3 Scale=float3(1600,1600,800);
static const float Limit=1;
#else
static const float3 Scale=float3(1364,1364,682);
#define Limit 1.25
#endif
float3 decodeRGB(uint word){
    uint3 u=uint3(word&2047,(word>>11)&2047,word>>22);
    return float3(u)/Scale-.25;
}
void encode(uint2 p,bool strict){
    if(any(p>=Size)) return;
    float4 v=Input.Load(int3(p,0));
    uint word=0xffffffffu;
    if(v.a==1 && all(v.rgb>=-.25) && all(v.rgb<=Limit)){
        uint3 u=uint3(round((v.rgb+.25)*Scale));
        word=u.x|(u.y<<11)|(u.z<<22);
        if(strict && any(abs(decodeRGB(word)-v.rgb)>1.0/8192))
            word=0xffffffffu;
    }
    Encoded[p]=word;
}
[numthreads(16,16,1)] void PackCS(GR){encode(id.xy,false);}
[numthreads(16,16,1)] void StrictCS(GR){encode(id.xy,true);}
float4 unpackSource(int2 p){
    int3 q=int3(wrap(p),0);
    uint word=Codes.Load(q);
    float4 v;
    [branch] if(word==0xffffffffu) v=Input.Load(q);
    else v=float4(decodeRGB(word),1);
    return float4(v.rgb*Gain,v.a);
}
// Include the identical spatial and temporal reduction from phase 11.
#include "PackedBody.hlsli"
[numthreads(16,16,1)] void DecodeCS(GR){packedFilter(id.xy,g.xy*16,lane);}
