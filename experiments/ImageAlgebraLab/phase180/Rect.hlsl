// Expand an editor reported rectangle list into the tiles that have to be recomputed.
// A pixel depends on inputs within RADIUS pixels, so a changed pixel makes every
// output within RADIUS pixels stale. A tile is recomputed when it holds one of those
// outputs, that is when the tile rectangle meets the rectangle dilated by RADIUS.
cbuffer Params {uint2 Size;};
StructuredBuffer<uint4> Rects;      // [0].x = count, then (x0,y0,x1,y1) per entry
RWByteAddressBuffer Args;
RWStructuredBuffer<uint> Indices;
static const int RADIUS=12;

[numthreads(64,1,1)]
void RectExpand(uint3 id:SV_DispatchThreadID){
    int2 grid=int2((Size+15)/16);
    uint total=uint(grid.x*grid.y);
    if(id.x>=total)return;
    int2 tile=int2(int(id.x)%grid.x,int(id.x)/grid.x);
    int2 t0=tile*16;
    int2 t1=min(t0+15,int2(Size)-1);
    uint count=Rects[0].x;
    uint hit=0;
    for(uint r=0;r<count && hit==0;r++){
        uint4 q=Rects[1+r];
        int2 d0=int2(q.xy)-RADIUS;
        int2 d1=int2(q.zw)+RADIUS;
        if(all(t1>=d0)&&all(t0<=d1))hit=1;
    }
    if(hit){
        uint slot;
        Args.InterlockedAdd(0,1,slot);
        Indices[slot]=id.x;
    }
}
