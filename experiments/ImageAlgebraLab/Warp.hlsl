// Compile each entry separately. Integer pixel centers, same extent, distinct SRV/UAV.
Texture2D<float4> Source : register(t0);
RWTexture2D<float4> Target : register(u0);
cbuffer Params : register(b0) {
    uint2 Size;
    float Amplitude;
    uint Frame;
};
static const float G[5] = {0.0625, 0.25, 0.375, 0.25, 0.0625};
float4 fetch(int2 p) {
    return Source.Load(int3(clamp(p, int2(0,0), int2(Size)-1), 0));
}
float2 location(uint2 p) {
    float2 phase = float2(p.yx) * float2(0.017,0.011) + float(Frame)*0.05;
    return clamp(float2(p) + Amplitude*sin(phase), 0.0, float2(Size)-1.0);
}
float4 blur(int2 p) {
    float4 s = 0;
    [unroll] for(int j=0;j<5;j++)
        [unroll] for(int i=0;i<5;i++)
            s += fetch(p+int2(i,j)-2)*(G[i]*G[j]);
    return s;
}
[numthreads(8,8,1)]
void BlurCS(uint3 id:SV_DispatchThreadID) {
    if(all(id.xy<Size)) Target[id.xy]=blur(int2(id.xy));
}
[numthreads(8,8,1)]
void HorizontalCS(uint3 id:SV_DispatchThreadID) {
    if(any(id.xy>=Size)) return;
    float4 s=0;
    [unroll] for(int i=0;i<5;i++) s+=G[i]*fetch(int2(id.xy)+int2(i-2,0));
    Target[id.xy]=s;
}
[numthreads(8,8,1)]
void VerticalCS(uint3 id:SV_DispatchThreadID) {
    if(any(id.xy>=Size)) return;
    float4 s=0;
    [unroll] for(int j=0;j<5;j++) s+=G[j]*fetch(int2(id.xy)+int2(0,j-2));
    Target[id.xy]=s;
}
float4 interpolateAt(int2 b, float2 f, bool expandBlur) {
    float4 s=0;
    [unroll] for(int y=0;y<2;y++)
        [unroll] for(int x=0;x<2;x++) {
            int2 q=min(b+int2(x,y),int2(Size)-1);
            s+=(expandBlur ? blur(q) : fetch(q))*((x?f.x:1-f.x)*(y?f.y:1-f.y));
        }
    return s;
}
[numthreads(8,8,1)]
void WarpCS(uint3 id:SV_DispatchThreadID) {
    if(any(id.xy>=Size)) return;
    float2 q=location(id.xy);
    Target[id.xy]=interpolateAt(int2(q),frac(q),false);
}
[numthreads(8,8,1)]
void InlineCS(uint3 id:SV_DispatchThreadID) {
    if(any(id.xy>=Size)) return;
    float2 q=location(id.xy);
    Target[id.xy]=interpolateAt(int2(q),frac(q),true);
}
static const float Padded[7]={0,0.0625,0.25,0.375,0.25,0.0625,0};
[numthreads(8,8,1)]
void FoldCS(uint3 id:SV_DispatchThreadID) {
    if(any(id.xy>=Size)) return;
    float2 q=location(id.xy);
    float2 f=frac(q);
    float2 w[6];
    [unroll] for(int k=0;k<6;k++)
        w[k]=Padded[k+1]*(1-f)+Padded[k]*f;
    float4 s=0;
    [unroll] for(int j=0;j<6;j++) {
        float4 row=0;
        [unroll] for(int i=0;i<6;i++)
            row+=fetch(int2(q)+int2(i,j)-2)*w[i].x;
        s+=row*w[j].y;
    }
    Target[id.xy]=s;
}

groupshared uint loX, loY, hiX, hiY;
groupshared float4 pixels[256];
// Separable control. Run WarpCS on this output.
groupshared float4 strip[96];
[numthreads(8,8,1)]
void SharedBlurCS(uint3 id:SV_DispatchThreadID, uint lane:SV_GroupIndex,
                  uint3 group:SV_GroupID) {
    for(uint n=lane;n<144;n+=64)
        pixels[n]=fetch(int2(group.xy*8)+int2(n%12,n/12)-2);
    GroupMemoryBarrierWithGroupSync();
    for(uint m=lane;m<96;m+=64) {
        float4 h=0;
        [unroll] for(uint k=0;k<5;k++)
            h+=pixels[(m/8)*12+m%8+k]*G[k];
        strip[m]=h;
    }
    GroupMemoryBarrierWithGroupSync();
    if(any(id.xy>=Size)) return;
    float4 v=0;
    [unroll] for(uint j=0;j<5;j++)
        v+=strip[lane+8*j]*G[j];
    Target[id.xy]=v;
}
groupshared float4 blurred[256];
void tiled(uint3 id, uint lane, bool preserveOrder) {
    bool valid=all(id.xy<Size);
    float2 q=location(min(id.xy,Size-1));
    uint2 b=uint2(q);
    if(lane==0) {
        loX=Size.x;
        loY=Size.y;
        hiX=hiY=0;
    }
    GroupMemoryBarrierWithGroupSync();
    InterlockedMin(loX,b.x);
    InterlockedMin(loY,b.y);
    InterlockedMax(hiX,b.x);
    InterlockedMax(hiY,b.y);
    GroupMemoryBarrierWithGroupSync();
    uint2 origin=uint2(loX,loY);
    uint2 extent=uint2(hiX,hiY)-origin+6;
    bool cached=extent.x*extent.y<=256;
    if(cached) {
        for(uint n=lane;n<extent.x*extent.y;n+=64)
            pixels[n]=fetch(int2(origin)+int2(n%extent.x,n/extent.x)-2);
    }
    GroupMemoryBarrierWithGroupSync();
    if(preserveOrder) {
        if(cached) {
            uint2 inner=extent-4;
            for(uint r=lane;r<inner.x*inner.y;r+=64) {
                uint start=(r/inner.x)*extent.x+r%inner.x;
                float4 z=0;
                [unroll] for(uint y=0;y<5;y++)
                    [unroll] for(uint x=0;x<5;x++)
                        z+=pixels[start+y*extent.x+x]*(G[x]*G[y]);
                blurred[r]=z;
            }
            GroupMemoryBarrierWithGroupSync();
            if(valid) {
                float2 t=frac(q);
                float4 result=0;
                [unroll] for(uint j=0;j<2;j++)
                    [unroll] for(uint i=0;i<2;i++) {
                        uint2 pos=min(b+uint2(i,j),Size-1)-origin;
                        result+=blurred[pos.y*inner.x+pos.x]*((i?t.x:1-t.x)*(j?t.y:1-t.y));
                    }
                Target[id.xy]=result;
            }
        } else if(valid) Target[id.xy]=interpolateAt(int2(b),frac(q),true);
        return;
    }
    if(!valid) return;
    float2 f=frac(q);
    float2 w[6];
    [unroll] for(int k=0;k<6;k++)
        w[k]=Padded[k+1]*(1-f)+Padded[k]*f;
    float4 s=0;
    [unroll] for(int j=0;j<6;j++) {
        float4 row=0;
        [unroll] for(int i=0;i<6;i++) {
            uint2 localPos=b-origin+uint2(i,j);
            float4 value;
            if(cached) value=pixels[(localPos.y*extent.x+localPos.x)%256];
            else value=fetch(int2(b)+int2(i,j)-2);
            row+=value*w[i].x;
        }
        s+=row*w[j].y;
    }
    Target[id.xy]=s;
}
[numthreads(8,8,1)]
void TileCS(uint3 id:SV_DispatchThreadID, uint lane:SV_GroupIndex) {
    tiled(id,lane,false);
}
[numthreads(8,8,1)]
void OrderedCS(uint3 id:SV_DispatchThreadID, uint lane:SV_GroupIndex) {
    tiled(id,lane,true);
}
