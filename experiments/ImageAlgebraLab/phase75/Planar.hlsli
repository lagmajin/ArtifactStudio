// Same 400 RGBA samples, separate component arrays, identical tap order.
groupshared float red[400], green[400], blue[400], alpha[400];
[numthreads(16,16,1)] void PlanarCS(uint3 g:SV_GroupID,uint lane:SV_GroupIndex){
    uint2 start=16*(g.xy+Area.origin);
    for(uint i=lane;i<400;i+=256){
        int2 q=clamp(int2(start)+int2(i%20,i/20)-2,0,int2(Size)-1);
        float4 v=composeAt(q);
        red[i]=v.r;green[i]=v.g;blue[i]=v.b;alpha[i]=v.a;
    }
    GroupMemoryBarrierWithGroupSync();
    uint2 p=start+uint2(lane%16,lane/16);
    if(any(p>=Size)) return;
    precise float4 z=0;
    [unroll] for(uint y=0;y<5;y++){
        [unroll] for(uint x=0;x<5;x++){
            uint i=(lane/16+y)*20+lane%16+x;
            z+=float4(red[i],green[i],blue[i],alpha[i]);
        }
    }
    z/=25;
    Output[p]=float4(z.rgb*.73,z.a);
}
