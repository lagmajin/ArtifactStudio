#include "../phase99_104/Blur.hlsl"

uint2 reducedSize() { return (Size*SIDE+9)/10; }

[numthreads(16,16,1)]
void LowCS(uint3 id:SV_DispatchThreadID) {
    uint2 n=reducedSize();
    if(any(id.xy>=n)) return;
    uint2 p=((2*id.xy+1)*Size)/(2*n);
    Output[id.xy]=expanded(int2(p));
}

[numthreads(16,16,1)]
void LinearCS(uint3 id:SV_DispatchThreadID) {
    if(any(id.xy>=Size)) return;
    uint2 n=reducedSize();
    float2 pos=clamp((float2(id.xy)+0.5)*float2(n)/float2(Size)-0.5,0,float2(n-1));
    int2 lo=int2(pos),hi=min(lo+1,int2(n)-1);
    float2 f=frac(pos);
    precise float4 a=lerp(Rows.Load(int3(lo,0)),Rows.Load(int3(hi.x,lo.y,0)),f.x);
    precise float4 b=lerp(Rows.Load(int3(lo.x,hi.y,0)),Rows.Load(int3(hi,0)),f.x);
    Output[id.xy]=lerp(a,b,f.y);
}

// Leave the outermost row and column on each side intact.
uint anchor(uint i) {
#if SIDE == 9
    return i+(i>=5?1:0);
#else
    return i+(i>=2?1:0)+(i>=6?1:0);
#endif
}
bool omitted(uint x) {
#if SIDE == 9
    return x==5;
#else
    return x==2 || x==7;
#endif
}
groupshared float4 grid[100];
[numthreads(10,10,1)]
void ReconstructCS(uint3 group:SV_GroupID,uint lane:SV_GroupIndex,uint3 id:SV_DispatchThreadID) {
    if(lane<SIDE*SIDE) {
        uint2 q=uint2(anchor(lane%SIDE),anchor(lane/SIDE));
        grid[q.y*10+q.x]=expanded(int2(min(group.xy*10+q,Size-1)));
    }
    GroupMemoryBarrierWithGroupSync();
    if(any(id.xy>=Size)) return;
    uint dx=omitted(lane%10)?1:0,dy=omitted(lane/10)?10:0;
    if(dx+dy==0) {
        Output[id.xy]=grid[lane];
        return;
    }
    float4 a=grid[lane-dx-dy],b=grid[lane+dx-dy];
    float4 c=grid[lane-dx+dy],d=grid[lane+dx+dy];
    precise float4 v=((a+b)+(c+d))*0.25;
#if GUARD
    float4 spread=max(max(a,b),max(c,d))-min(min(a,b),min(c,d));
    float alpha=Background.Load(int3(id.xy,0)).a;
    [branch] if(any(spread.rgb>0.25) || spread.a>0.125 || abs(alpha-v.a)>0.125)
        v=expanded(int2(id.xy));
#endif
    Output[id.xy]=v;
}
