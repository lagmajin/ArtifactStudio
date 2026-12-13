Texture2D<float4> Summary : register(t3);

// Synthetic fixture only. The classifier below reads a raster texture.
[numthreads(16,16,1)] void MaskCS(uint3 id:SV_DispatchThreadID){
    uint2 p=id.xy;
    if(any(p>=Size)) return;
    int edge=int(Size.x*3/4)-abs(int(p.y%256)-128);
    float a=int(p.x)<edge ? 1.0 : 0.0;
    if(int(p.x)==edge-1 || Stage==30) a=min(a,.999);
    if(p.x%257==79 && p.y%131==53) a=0;
    Output[p]=a.xxxx;
}

groupshared uint exposed;
bool opaque(uint2 start,uint lane){
    if(!lane) exposed=0;
    GroupMemoryBarrierWithGroupSync();
    for(uint i=lane;i<400;i+=256){
        int2 p=clamp(int2(start)+int2(i%20,i/20)-2,0,int2(Size)-1);
        if(Previous.Load(int3(p,0)).x!=1.) InterlockedOr(exposed,1u);
    }
    GroupMemoryBarrierWithGroupSync();
    return exposed==0;
}
[numthreads(16,16,1)] void ReduceCS(uint3 g:SV_GroupID,uint lane:SV_GroupIndex){
    bool full=opaque(16*g.xy,lane);
    if(!lane) Output[g.xy]=full?1.:0.;
}
