#define NARROW 1
#include "Packed.hlsl"

groupshared float3 lower[256],upper[256];
static const float3 levels=float3(2046,2047,1023);
[numthreads(16,16,1)] void LocalCS(GR){
    uint2 p=id.xy;
    bool valid=all(p<Size);
    float4 v=0;
    if(valid) v=Input.Load(int3(p,0));
    bool keep=v.a==1 && all(v.rgb>=-.25) && all(v.rgb<=1);
    lower[lane]=keep?v.rgb:2;
    upper[lane]=keep?v.rgb:-1;
    GroupMemoryBarrierWithGroupSync();
    for(uint stride=128;stride;stride>>=1){
        if(lane<stride){
            lower[lane]=min(lower[lane],lower[lane+stride]);
            upper[lane]=max(upper[lane],upper[lane+stride]);
        }
        GroupMemoryBarrierWithGroupSync();
    }
    float3 lo=lower[0],stepSize=max(upper[0]-lo,0)/levels;
    if(lane==0){
        uint2 cell=g.xy*uint2(2,1);
        Output[cell]=float4(lo,0);
        Output[cell+uint2(1,0)]=float4(stepSize,0);
    }
    if(!valid) return;
    uint word=0xffffffffu;
    if(keep){
        uint3 u=uint3(clamp(round((v.rgb-lo)/max(stepSize,1e-30)),0,levels));
        word=u.x|(u.y<<11)|(u.z<<22);
    }
    Encoded[p]=word;
}
float4 readLocal(int2 p){
    int3 q=int3(wrap(p),0);
    uint word=Codes.Load(q);
    float4 v;
    [branch] if(word==0xffffffffu) v=Input.Load(q);
    else{
        int3 cell=int3((q.xy/16)*int2(2,1),0);
        float3 lo=Previous.Load(cell).rgb;
        float3 stepSize=Previous.Load(cell+int3(1,0,0)).rgb;
        uint3 u=uint3(word&2047,(word>>11)&2047,word>>22);
        v=float4(lo+stepSize*u,1);
    }
    return float4(v.rgb*Gain,v.a);
}
#include "LocalBody.hlsli"
[numthreads(16,16,1)] void LocalReadCS(GR){localFilter(id.xy,g.xy*16,lane);}
