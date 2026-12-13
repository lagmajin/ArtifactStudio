#include "Producer.hlsl"
float4 src(int2 p){return Input.Load(int3(coord(p,0),0));}
#if STAGE==19
#define PAD 6
#define W 28
#define H 24
#define VERTICAL 4
#else
#define PAD 2
#define W 20
#define H 20
#define VERTICAL 2
#endif
groupshared float4 dataTile[W*H];
float4 readTap(int2 p,int2 offset,uint base,bool sharedMode){
    if(sharedMode) return dataTile[int(base)+offset.y*W+offset.x];
    return src(p+offset);
}
float3 aperture(int2 p,uint base,bool sharedMode,bool shift){
    precise float3 z=0;
    [unroll] for(int y=-4;y<=4;y++)
    [unroll] for(int x=-4;x<=4;x++){
        if(x*x+y*y<=16){
            int2 q=int2(x,y);
            if(shift){
                z.r+=readTap(p,q-int2(2,0),base,sharedMode).r;
                z.g+=readTap(p,q,base,sharedMode).g;
                z.b+=readTap(p,q+int2(2,0),base,sharedMode).b;
            }else z+=readTap(p,q,base,sharedMode).rgb;
        }
    }
    return z/49;
}
float3 meanBox(int2 p,uint base,bool sharedMode,int radius){
    precise float3 z=0;
    [unroll] for(int y=-2;y<=2;y++)
    [unroll] for(int x=-2;x<=2;x++)
        if(abs(x)<=radius && abs(y)<=radius)
            z+=readTap(p,int2(x,y),base,sharedMode).rgb;
    return z/((2*radius+1)*(2*radius+1));
}
POINT(BranchCS)
#if STAGE==19
    Output[p]=float4(aperture(p,0,false,false),src(p).a);
#else
    Output[p]=float4(meanBox(p,0,false,1),src(p).a);
#endif
}
POINT(FinishCS)
    float4 c=Current.Load(int3(p,0));
#if STAGE==19
    c.r=Current.Load(int3(wrap(p-int2(2,0)),0)).r;
    c.b=Current.Load(int3(wrap(p+int2(2,0)),0)).b;
    Output[p]=c;
#else
    precise float3 z=src(p).rgb-.5*c.rgb+.5*meanBox(p,0,false,2);
    Output[p]=float4(z,c.a);
#endif
}
float4 hand(int2 p,uint base,bool cached){
    float4 c=readTap(p,0,base,cached);
#if STAGE==19
    precise float3 z=aperture(p,base,cached,true);
#else
    precise float3 z=c.rgb-.5*meanBox(p,base,cached,1)+.5*meanBox(p,base,cached,2);
#endif
    return float4(z,c.a);
}
POINT(InlineFilterCS) Output[p]=hand(p,0,false); }
[numthreads(16,16,1)] void HandCS(GR){
    for(uint j=lane;j<W*H;j+=256)
        dataTile[j]=src(int2(g.xy*16)+int2(j%W,j/W)-int2(PAD,VERTICAL));
    GroupMemoryBarrierWithGroupSync();
    if(all(id.xy<Size))
        Output[id.xy]=hand(id.xy,(lane/16+VERTICAL)*W+lane%16+PAD,true);
}
#include "Generated.hlsli"
