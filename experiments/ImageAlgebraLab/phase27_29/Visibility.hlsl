#include "Producer.hlsl"
POINT(CoverCS)
#if STAGE==28
    bool band=p.x%4<3;
#else
    bool band=p.x%128<96;
#endif
    float a=band?(STAGE==29?1-1./4096:1):.25;
    Output[p]=float4(float3(.08,.32,.7)*a,a);
}
float4 coverAt(int2 p){
    return Older.Load(int3(wrap(p-int2(Frame%Size.x,0)),0));
}
float4 src(int2 p){return Input.Load(int3(coord(p,0),0));}
float4 blurAt(int2 p){
    precise float4 z=0;
    [unroll] for(int y=-2;y<=2;y++)
        [unroll] for(int x=-2;x<=2;x++) z+=src(p+int2(x,y));
    return z/25;
}
float4 warm(float4 v){precise float4 z=v*float4(1,.55,.25,1)*.625;return z;}
float4 cool(float4 v){precise float4 z=v*float4(.2,.65,1,1)*.375;return z;}
float4 over(float4 a,float4 b){precise float4 z=a+(1-a.a)*b;return z;}
#include "Guard.hlsli"
POINT(WarmCS) Output[p]=warm(blurAt(p+int2(LEFT_X,0))); }
POINT(CoolCS) Output[p]=cool(blurAt(p+int2(RIGHT_X,0))); }
POINT(JoinCS) Output[p]=over(coverAt(p),over(Current.Load(int3(p,0)),Previous.Load(int3(p,0)))); }
POINT(PixelCS) Output[p]=evaluateVisible(p,coverAt(p)); }
POINT(UnsafeCS)
    float4 v=coverAt(p);
    [branch] if(v.a>=.999) Output[p]=v;
    else Output[p]=evaluateVisible(p,v);
}
#define WIDTH (20+RIGHT_X-LEFT_X)
groupshared float4 samples[20*WIDTH];
groupshared uint required;
float4 fromTile(uint k){
    precise float4 z=0;
    [unroll] for(uint y=0;y<5;y++)
        [unroll] for(uint x=0;x<5;x++) z+=samples[k+y*WIDTH+x];
    return z/25;
}
void tile(uint2 p,uint2 origin,uint lane,bool skip){
    bool valid=all(p<Size);
    float4 v=0;
    if(valid) v=coverAt(p);
    if(skip){
        if(lane==0) required=0;
        GroupMemoryBarrierWithGroupSync();
        if(valid && needsLower(v)) InterlockedOr(required,1);
        GroupMemoryBarrierWithGroupSync();
        if(!required){
            if(valid) Output[p]=v;
            return;
        }
    }
    for(uint j=lane;j<20*WIDTH;j+=256)
        samples[j]=src(int2(origin)+int2(int(j%WIDTH)+LEFT_X-2,int(j/WIDTH)-2));
    GroupMemoryBarrierWithGroupSync();
    if(!valid) return;
    uint k=lane/16*WIDTH+lane%16;
    Output[p]=over(v,over(warm(fromTile(k)),cool(fromTile(k+RIGHT_X-LEFT_X))));
}
[numthreads(16,16,1)] void DenseCS(GR){tile(id.xy,g.xy*16,lane,false);}
[numthreads(16,16,1)] void SkipCS(GR){tile(id.xy,g.xy*16,lane,true);}
