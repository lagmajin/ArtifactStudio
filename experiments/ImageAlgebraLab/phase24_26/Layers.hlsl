#include "Producer.hlsl"
#include "Pair.hlsli"
POINT(BackgroundCS)
    float a=float((p.x+3*p.y)%17)/16;
    Output[p]=float4(float3(.08,.32,.7)*a,a);
}
float4 src(int2 p){return Input.Load(int3(coord(p,0),0));}
float4 blurAt(int2 p){
    precise float4 z=0;
    [unroll] for(int y=-2;y<=2;y++)
        [unroll] for(int x=-2;x<=2;x++) z+=src(p+int2(x,y));
    return z/25;
}
float4 warm(float4 v){
    precise float4 z=v*float4(1,.55,.25,1)*.625;
    return z;
}
float4 cool(float4 v){
    precise float4 z=v*float4(.2,.65,1,1)*.375;
    return z;
}
float4 over(float4 a,float4 b){
    precise float4 z=a+(1-a.a)*b;
    return z;
}
float4 joinLayers(int2 p,float4 a,float4 b){
    return over(a,over(b,Older.Load(int3(p,0))));
}
POINT(WarmCS) Output[p]=warm(blurAt(p+int2(LEFT_X,0))); }
POINT(CoolCS) Output[p]=cool(blurAt(p+int2(RIGHT_X,0))); }
POINT(JoinCS) Output[p]=joinLayers(p,Current.Load(int3(p,0)),Previous.Load(int3(p,0))); }
POINT(RecomputeCS)
    Output[p]=joinLayers(p,warm(blurAt(p+int2(LEFT_X,0))),cool(blurAt(p+int2(RIGHT_X,0))));
}
POINT(SharedCS) Output[p]=blurAt(p); }
POINT(ReuseCS2)
    float4 a=Current.Load(int3(wrap(p+int2(LEFT_X,0)),0));
    float4 b=Current.Load(int3(wrap(p+int2(RIGHT_X,0)),0));
    Output[p]=joinLayers(p,warm(a),cool(b));
}
#ifdef COMPACT
#define WIDTH PACKED
#define OFFSET SECOND
#define ENTRY CompactCS
#else
#define WIDTH SPAN
#define OFFSET (RIGHT_X-LEFT_X)
#define ENTRY DenseCS
#endif
groupshared float4 samples[20*WIDTH];
float4 fromTile(uint k){
    precise float4 z=0;
    [unroll] for(uint y=0;y<5;y++)
        [unroll] for(uint x=0;x<5;x++) z+=samples[k+y*WIDTH+x];
    return z/25;
}
[numthreads(16,16,1)] void ENTRY(GR){
    for(uint j=lane;j<20*WIDTH;j+=256){
        int x=int(j%WIDTH)+LEFT_X-2;
#ifdef COMPACT
        if(j%WIDTH>=SECOND) x=int(j%WIDTH)-SECOND+RIGHT_X-2;
#endif
        samples[j]=src(int2(g.xy*16)+int2(x,int(j/WIDTH)-2));
    }
    GroupMemoryBarrierWithGroupSync();
    if(any(id.xy>=Size)) return;
    uint k=lane/16*WIDTH+lane%16;
    float4 a=fromTile(k);
#if SAME_POINT
    float4 b=a;
#else
    float4 b=fromTile(k+OFFSET);
#endif
    Output[id.xy]=joinLayers(id.xy,warm(a),cool(b));
}
