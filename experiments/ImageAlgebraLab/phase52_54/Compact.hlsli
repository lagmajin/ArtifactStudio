// WG is specialized by the entry point. All lanes take the same early returns.
void compact(uint2 tile,uint lane,uint wg){
    if(!Reset && Summary.Load(int3(tile,0)).x==1.) return;
    uint2 start=16*tile;
    for(uint i=lane;i<400;i+=wg){
        int2 p=clamp(int2(start)+int2(i%20,i/20)-2,0,int2(Size)-1);
        samples[i]=composeAt(p);
    }
    GroupMemoryBarrierWithGroupSync();
    for(uint j=lane;j<256;j+=wg){
        uint2 p=start+uint2(j%16,j/16);
        if(all(p<Size)){
            precise float4 z=0;
            [unroll] for(uint y=0;y<5;y++)
                [unroll] for(uint x=0;x<5;x++)
                    z+=samples[(j/16+y)*20+j%16+x];
            z/=25;
            Output[p]=float4(z.rgb*Gain,z.a);
        }
    }
}
[numthreads(64,1,1)] void SmallCS(uint3 g:SV_GroupID,uint lane:SV_GroupIndex){
    compact(g.xy+Area.origin,lane,64);
}
[numthreads(32,1,1)] void WaveCS(uint3 g:SV_GroupID,uint lane:SV_GroupIndex){
    compact(g.xy+Area.origin,lane,32);
}
[numthreads(64,1,1)] void BatchCS(uint3 g:SV_GroupID,uint lane:SV_GroupIndex){
    uint2 base=uint2((Area.origin.x&65535)+4*g.x,Area.origin.y+g.y);
    uint end=Area.origin.x>>16;
    for(uint k=0;k<4 && base.x+k<end;k++){
        compact(base+uint2(k,0),lane,64);
        GroupMemoryBarrierWithGroupSync();
    }
}
