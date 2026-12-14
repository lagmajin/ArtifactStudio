cbuffer Params { uint2 Size; };
Texture2D<float4> Background;
RWTexture2D<float4> Output;
static const float W[9]={1,8,28,56,70,56,28,8,1};
// Logical origins relative to the output tile: rows (-8,-12), plane (-8,-8).
groupshared float4 rows[32*32];
groupshared float4 plane[32*24];
[numthreads(16,8,1)]
void FusedCS(uint3 gid:SV_GroupID,uint lane:SV_GroupIndex,uint3 id:SV_DispatchThreadID){
    int2 origin=int2(gid.xy)*int2(16,8);
    int2 last=int2(Size)-1;
    for(int k=lane;k<1024;k+=128){
        int2 p=origin+int2(k%32-8,k/32-12);
        p.x=clamp(p.x,0,last.x);
        precise float4 s=0;
        [unroll] for(int i=0;i<9;i++)
            s+=W[i]*Background.Load(int3(clamp(p+int2(i-4,0),0,last),0));
        rows[k]=s/256;
    }
    GroupMemoryBarrierWithGroupSync();
    for(int k=lane;k<768;k+=128){
        int y=clamp(origin.y+k/32-8,0,last.y)-origin.y+8;
        precise float4 s=0;
        [unroll] for(int i=0;i<9;i++)s+=W[i]*rows[(y+i)*32+k%32];
        plane[k]=s/256;
    }
    GroupMemoryBarrierWithGroupSync();
    // Glow horizontal, logical origin (-4,-8). Clamp the center before filtering.
    for(int k=lane;k<576;k+=128){
        int x=clamp(origin.x+k%24-4,0,last.x)-origin.x+4;
        precise float3 s=0;
        [unroll] for(int i=0;i<9;i++)s+=W[i]*max(plane[(k/24)*32+x+i].rgb-1,0);
        rows[k]=float4(s/256,0);
    }
    GroupMemoryBarrierWithGroupSync();
    // Only the owner reads its own center, so the inner rectangle can be overwritten.
    for(int k=lane;k<384;k+=128){
        int y=clamp(origin.y+k/24-4,0,last.y)-origin.y+4;
        precise float3 s=0;
        [unroll] for(int i=0;i<9;i++)s+=W[i]*rows[(y+i)*24+k%24].rgb;
        int center=(k/24+4)*32+k%24+4;
        float4 c=plane[center];
        precise float3 glow=c.rgb+.5*(s/256);
        plane[center]=float4(glow,c.a);
    }
    GroupMemoryBarrierWithGroupSync();
    for(int k=lane;k<256;k+=128){
        precise float3 s=0;
        [unroll] for(int i=0;i<9;i++)s+=W[i]*plane[(k/16+4)*32+k%16+4+i].rgb;
        rows[k]=float4(s/256,0);
    }
    GroupMemoryBarrierWithGroupSync();
    if(any(id.xy>=Size))return;
    precise float3 s=0;
    [unroll] for(int i=0;i<9;i++)s+=W[i]*rows[lane+16*i].rgb;
    float4 c=plane[(lane/16+8)*32+lane%16+8];
    precise float3 sharp=c.rgb+.75*(c.rgb-s/256);
    Output[id.xy]=float4(sharp,c.a);
}
