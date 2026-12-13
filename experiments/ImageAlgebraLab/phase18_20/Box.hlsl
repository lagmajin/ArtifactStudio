#include "Producer.hlsl"
float4 src(int2 p){return Input.Load(int3(coord(p,0),0));}
POINT(HorizontalCS)
    precise float3 s=0;
    [unroll] for(int x=-16;x<=16;x++) s+=src(p+int2(x,0)).rgb;
    Output[p]=float4(s/33,src(p).a);
}
POINT(VerticalCS)
    precise float3 s=0;
    [unroll] for(int y=-16;y<=16;y++) s+=Current.Load(int3(wrap(p+int2(0,y)),0)).rgb;
    Output[p]=float4(s/33,Current.Load(int3(p,0)).a);
}
groupshared float3 patch40[1600],strip[320];
[numthreads(8,8,1)] void TileBoxCS(GR){
    for(uint j=lane;j<1600;j+=64)
        patch40[j]=src(int2(g.xy*8)+int2(j%40,j/40)-16).rgb;
    GroupMemoryBarrierWithGroupSync();
    for(uint k=lane;k<320;k+=64){
        precise float3 a=0;
        [unroll] for(uint x=0;x<33;x++) a+=patch40[k/8*40+k%8+x];
        strip[k]=a/33;
    }
    GroupMemoryBarrierWithGroupSync();
    if(any(id.xy>=Size)) return;
    precise float3 b=0;
    [unroll] for(uint y=0;y<33;y++) b+=strip[lane+y*8];
    Output[id.xy]=float4(b/33,src(id.xy).a);
}
// 16x16 outputs. One thread produces four adjacent horizontal sums.
groupshared float3 rows48[768];
[numthreads(16,16,1)] void SlideCS(GR){
    if(lane<192){
        uint k=lane*4;
        int2 p=int2(g.xy*16)+int2(k%16,k/16)-16;
        precise float3 a=0;
        [unroll] for(int x=0;x<33;x++) a+=src(p+int2(x,0)).rgb;
        rows48[k]=a/33;
        [unroll] for(int d=1;d<4;d++){
            a-=src(p+int2(d-1,0)).rgb;
            a+=src(p+int2(d+32,0)).rgb;
            rows48[k+d]=a/33;
        }
    }
    GroupMemoryBarrierWithGroupSync();
    if(any(id.xy>=Size)) return;
    precise float3 b=0;
    [unroll] for(uint y=0;y<33;y++) b+=rows48[lane+y*16];
    Output[id.xy]=float4(b/33,src(id.xy).a);
}
groupshared float4 lineData[768];
void axisPass(uint2 p,uint2 origin,uint i,bool vertical){
    int2 step=vertical?int2(0,1):int2(1,0);
    for(uint j=i;j<768;j+=256){
        int2 q=int2(origin)+(vertical?int2(j%16,j/16):int2(j%48,j/48))-16*step;
        lineData[j]=vertical?Current.Load(int3(wrap(q),0)):src(q);
    }
    GroupMemoryBarrierWithGroupSync();
    if(any(p>=Size)) return;
    precise float3 a=0;
    uint k=vertical?i:(i/16*48+i%16),stride=vertical?16:1;
    [unroll] for(uint x=0;x<33;x++) a+=lineData[k+x*stride].rgb;
    Output[p]=float4(a/33,lineData[k+16*stride].a);
}
[numthreads(16,16,1)] void AxisXCS(GR){axisPass(id.xy,g.xy*16,lane,false);}
[numthreads(16,16,1)] void AxisYCS(GR){axisPass(id.xy,g.xy*16,lane,true);}
