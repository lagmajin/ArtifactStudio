#include "Joint.hlsl"

// Current is a preconverted RGBA16F view. Input always points at the FP32 source.
// The format changes at storage only. Arithmetic after Load is FP32.
float4 readValue(int2 p,uint age,uint strategy) {
    int3 q=int3(coord(p,age),0);
    float4 c;
    if(strategy==0) c=Input.Load(q);
    else {
        c=Current.Load(q);
        if(strategy==2) {
            [branch] if(any(abs(c.rgb)>2.0) || !all(isfinite(c))) c=Input.Load(q);
        }
    }
    return float4(c.rgb*Gain,c.a);
}
groupshared float4 rows[96];
void filterAt(uint2 p,uint2 origin,uint lane,uint strategy,bool separate,bool coarse) {
    for(uint n=lane;n<144;n+=64) {
        int2 r=int2(origin)+int2(n%12,n/12)-2;
        pixels[n]=mix3(readValue(r,0,strategy),readValue(r,1,strategy),readValue(r,2,strategy));
    }
    GroupMemoryBarrierWithGroupSync();
    if(separate) {
        for(uint j=lane;j<96;j+=64) {
            float4 v=0;
            [unroll] for(uint i=0;i<5;i++)
                v+=pixels[(j/8)*12+j%8+i]*K[i];
            rows[j]=v;
        }
        GroupMemoryBarrierWithGroupSync();
    }
    if(any(p>=Size)) return;
    float4 z=0;
    if(separate) {
        [unroll] for(uint k=0;k<5;k++) z+=rows[lane+k*8]*K[k];
    } else if(coarse) {
        // Negative control: replace the kernel by a 3x3 tent.
        [unroll] for(uint y=1;y<=3;y++)
            [unroll] for(uint x=1;x<=3;x++)
                z+=pixels[(lane/8+y)*12+lane%8+x]*(x==2?.5:.25)*(y==2?.5:.25);
    } else {
        [unroll] for(uint y=0;y<5;y++)
            [unroll] for(uint x=0;x<5;x++)
                z+=pixels[(lane/8+y)*12+lane%8+x]*(K[x]*K[y]);
    }
    Output[p]=z;
}
[numthreads(8,8,1)] void SeparateCS(GR) { filterAt(id.xy,g.xy*8,lane,0,true,false); }
[numthreads(8,8,1)] void HalfCS(GR) { filterAt(id.xy,g.xy*8,lane,1,false,false); }
[numthreads(8,8,1)] void HalfSepCS(GR) { filterAt(id.xy,g.xy*8,lane,1,true,false); }
[numthreads(8,8,1)] void GuardCS(GR) { filterAt(id.xy,g.xy*8,lane,2,false,false); }
[numthreads(8,8,1)] void TentCS(GR) { filterAt(id.xy,g.xy*8,lane,1,false,true); }
