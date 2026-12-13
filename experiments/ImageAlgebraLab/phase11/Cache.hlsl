#include "Wide.hlsl"

// The translated 20x20 patch over ages 0..2 spans 31x22 with row warp.
groupshared float4 sourcePatch[31*22];
float4 cached(uint2 local,uint age){
    uint dt=Frame-timeAt(age);
    return sourcePatch[(local.y+dt)*31+local.x+3*dt];
}
float4 loadPatch(int2 p,uint mode){
    int3 q=int3(wrap(p),0);
    float4 v;
    if(mode==0) v=Input.Load(q);
    else{
        v=Current.Load(q);
        if(mode==1){
            [branch] if(any(abs(v.rgb)>2) || (v.a>0 && v.a<1) || !all(isfinite(v)))
                v=Input.Load(q);
        }
    }
    return float4(v.rgb*Gain,v.a);
}
void filterPatch(uint2 p,uint2 origin,uint i,uint mode){
    int2 base=wrap(int2(origin)-int2((3*Frame)%Size.x,Frame%Size.y)-int2(7,2));
    for(uint n=i;n<682;n+=256)
        sourcePatch[n]=loadPatch(base+int2(n%31,n/31),mode);
    GroupMemoryBarrierWithGroupSync();
    for(uint j=i;j<400;j+=256){
        uint2 local=uint2(j%20,j/20);
        int y=wrap(int2(origin)+int2(local)-2).y;
        if(Warp==0 || (y&8)==0) local.x+=5;
        panel[j]=mix3(cached(local,0),cached(local,1),cached(local,2));
    }
    GroupMemoryBarrierWithGroupSync();
    for(uint h=i;h<320;h+=256){
        uint k=h/16*20+h%16;
        horizontal[h]=(panel[k]+panel[k+4])*.0625+(panel[k+1]+panel[k+3])*.25+panel[k+2]*.375;
    }
    GroupMemoryBarrierWithGroupSync();
    if(any(p>=Size)) return;
    Output[p]=(horizontal[i]+horizontal[i+64])*.0625+
              (horizontal[i+16]+horizontal[i+48])*.25+horizontal[i+32]*.375;
}
#define PATCH(name,m) [numthreads(16,16,1)] void name(GR){filterPatch(id.xy,g.xy*16,lane,m);}
PATCH(CacheCS,0)
PATCH(ProtectCS,1)
PATCH(LowCS,2)
