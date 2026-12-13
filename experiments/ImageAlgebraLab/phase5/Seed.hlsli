// On a miss compute all three ages, but persist only t and t-1.
// t-2 cannot be requested on the next sequential step.
RWTexture2D<float4> SavePrevious : register(u2);
[numthreads(8,8,1)] void SeedCS(GR) {
    float4 a=spatial(g.xy*8,lane,0);
    GroupMemoryBarrierWithGroupSync();
    float4 b=spatial(g.xy*8,lane,1);
    GroupMemoryBarrierWithGroupSync();
    float4 c=spatial(g.xy*8,lane,2);
    if(any(id.xy>=Size)) return;
    Save[id.xy]=a;
    SavePrevious[id.xy]=b;
    Output[id.xy]=mix3(a,b,c);
}
