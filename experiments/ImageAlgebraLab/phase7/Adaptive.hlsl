#include "Relax.hlsl"

// One 8x8 input tile per group. The prototype stores one float4 per tile.
groupshared uint flags;
[numthreads(8,8,1)]
void ClassifyCS(GR) {
    if(lane==0) flags=0;
    GroupMemoryBarrierWithGroupSync();
    if(all(id.xy<Size)){
        float4 v=Input.Load(int3(id.xy,0));
        bool high=any(abs(v.rgb)>2);
        bool edge=v.a>0 && v.a<1;
        if(high || edge) InterlockedOr(flags,(high?1u:0u)|(edge?2u:0u));
    }
    GroupMemoryBarrierWithGroupSync();
    if(lane==0) Output[g.xy]=float4(float(flags),0,0,0);
}

groupshared uint useFull;
void adaptive(uint2 p,uint2 origin,uint lane,bool centerOnly,bool rgbOnly){
    if(lane==0) useFull=0;
    GroupMemoryBarrierWithGroupSync();
    // Inclusive support is [-7,+15] x [-2,+11] relative to the translated origin.
    // On odd extents an edge cell can be shorter than 8. Check every involved
    // tile by indexing the unwrapped cell intervals on each side of the seam.
    if(lane<20){
        int2 lo=int2(origin)-int2((3*Frame)%Size.x,Frame%Size.y)-int2(7,2);
        lo=wrap(wrap(lo));
        uint2 n=uint2(lane%5,lane/5);
        uint2 start=uint2(lo)/8;
        uint2 end=uint2(lo)+uint2(22,13);
        uint2 dims=(Size+7)/8;
        uint2 extra=uint2(end.x>=Size.x?(end.x-Size.x)/8+1:0,
                          end.y>=Size.y?(end.y-Size.y)/8+1:0);
        uint2 before=min(end,Size-1)/8-start+1;
        uint2 cell=uint2(n.x<before.x?start.x+n.x:n.x-before.x,
                         n.y<before.y?start.y+n.y:n.y-before.y);
        bool valid=all(n<before+extra);
        if(centerOnly){
            cell=uint2(coord(int2(origin)+4,0))/8;
            valid=lane==0;
        }
        if(valid && all(cell<dims)){
            uint bits=uint(Previous.Load(int3(cell,0)).x);
            if((bits & (rgbOnly?1u:3u))!=0) InterlockedOr(useFull,1u);
        }
    }
    GroupMemoryBarrierWithGroupSync();
    for(uint n=lane;n<144;n+=64) {
        int2 r=int2(origin)+int2(n%12,n/12)-2;
        [branch] if(useFull!=0)
            pixels[n]=mix3(readValue(r,0,0),readValue(r,1,0),readValue(r,2,0));
        else
            pixels[n]=mix3(readValue(r,0,1),readValue(r,1,1),readValue(r,2,1));
    }
    GroupMemoryBarrierWithGroupSync();
    if(any(p>=Size)) return;
    precise float4 z=0;
    [unroll] for(uint y=0;y<5;y++)
        [unroll] for(uint x=0;x<5;x++)
            z+=pixels[(lane/8+y)*12+lane%8+x]*(K[x]*K[y]);
    Output[p]=z;
}
[numthreads(8,8,1)] void AdaptiveCS(GR){ adaptive(id.xy,g.xy*8,lane,false,false); }
[numthreads(8,8,1)] void ColorCS(GR){ adaptive(id.xy,g.xy*8,lane,false,true); }
[numthreads(8,8,1)] void CenterCS(GR){ adaptive(id.xy,g.xy*8,lane,true,false); }
