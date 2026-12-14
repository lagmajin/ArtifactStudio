// FRONT: blur then glow. Otherwise: glow then unsharp.
cbuffer Params { uint2 Size; };
Texture2D<float4> Background;
RWTexture2D<float4> Output;
static const float W[9]={1,8,28,56,70,56,28,8,1};
#define P (X+8)
#define N (X*16)
groupshared float4 rows[P*32];
groupshared float4 plane[P*24];

[numthreads(X,16,1)]
void PairCS(uint3 gid:SV_GroupID,uint lane:SV_GroupIndex,uint3 id:SV_DispatchThreadID){
    int2 o=int2(gid.xy)*int2(X,16);
    int2 last=int2(Size)-1;
    for(int k=lane;k<P*32;k+=N){
        int2 p=o+int2(k%P-4,k/P-8);
        p.x=clamp(p.x,0,last.x);
        precise float4 s=0;
        [unroll] for(int i=0;i<9;i++){
            float4 c=Background.Load(int3(clamp(p+int2(i-4,0),0,last),0));
#if !FRONT
            c=float4(max(c.rgb-1,0),0);
#endif
            s+=W[i]*c;
        }
        rows[k]=s/256;
    }
    GroupMemoryBarrierWithGroupSync();
    for(int k=lane;k<P*24;k+=N){
        int2 p=clamp(o+int2(k%P-4,k/P-4),0,last);
        int y=p.y-o.y+4;
        precise float4 s=0;
        [unroll] for(int i=0;i<9;i++)s+=W[i]*rows[(y+i)*P+k%P];
#if FRONT
        plane[k]=s/256;
#else
        float4 c=Background.Load(int3(p,0));
        precise float3 glow=c.rgb+.5*(s.rgb/256);
        plane[k]=float4(glow,c.a);
#endif
    }
    GroupMemoryBarrierWithGroupSync();
    for(int k=lane;k<X*24;k+=N){
        precise float3 s=0;
        [unroll] for(int i=0;i<9;i++){
            float3 c=plane[(k/X)*P+k%X+i].rgb;
#if FRONT
            c=max(c-1,0);
#endif
            s+=W[i]*c;
        }
        rows[k]=float4(s/256,0);
    }
    GroupMemoryBarrierWithGroupSync();
    if(any(id.xy>=Size))return;
    precise float3 s=0;
    [unroll] for(int i=0;i<9;i++)s+=W[i]*rows[lane+X*i].rgb;
    float4 center=plane[(lane/X+4)*P+lane%X+4];
#if FRONT
    precise float3 rgb=center.rgb+.5*(s/256);
#else
    precise float3 rgb=center.rgb+.75*(center.rgb-s/256);
#endif
    Output[id.xy]=float4(rgb,center.a);
}
