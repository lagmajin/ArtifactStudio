#ifdef __spirv__
#define B(n) [[vk::binding(n,0)]]
[[vk::image_format("rgba16f")]]
#else
#define B(n)
#endif
B(0) RWTexture2D<float4> target:register(u0);
B(1) cbuffer Controls:register(b0){uint4 params;uint4 owners[256];uint4 errorWeight[500];};
B(2) Texture2DArray<float4> coarse:register(t0);
B(3) Texture2DArray<float4> firstBank:register(t1);
#ifndef REFERENCE
B(4) Texture2DArray<float4> secondBank:register(t2);
B(5) RWByteAddressBuffer feedback:register(u1);
#endif
B(6) SamplerState linearMip:register(s0);
uint key(uint n){return n*4+((params.x/(5+n%17)+n)%4);}
uint priority(uint n){return 1+((n*7+params.x/16)%5);}
#ifdef RANK
groupshared uint pageTable[2000];
groupshared uint demand[512];
[numthreads(512,1,1)]
void main(uint lane:SV_GroupIndex){
 for(uint i=lane;i<2000;i+=512)pageTable[i]=0;
 GroupMemoryBarrierWithGroupSync();
 for(uint s=lane;s<1024;s+=512){
  uint owner=owners[s/4][s%4];
  if(owner)pageTable[owner-1]=s+1;
 }
 GroupMemoryBarrierWithGroupSync();
 uint request=0;
 if(lane<500){
  uint current=key(lane);
  uint slot=priority(lane)>=3?pageTable[current]:0;
  feedback.Store(2000+4*lane,slot);
  uint time=params.z;
  uint k=lane*4+((time/(5+lane%17)+lane)%4);
  uint weight=errorWeight[k/4][k%4];
  uint rank=1+((lane*7+time/16)%5);
  if(rank>=3 && !pageTable[k]){
   uint side=100+rank*12;
   uint score=min(2097151u,(weight*side*side)>>8);
   request=(score<<11)|(k+1);
  }
 }
 demand[lane]=request;
 GroupMemoryBarrierWithGroupSync();
 // Bitonic network, one writer for each pair.
 [loop]for(uint block=2;block<=512;block*=2){
  [loop]for(uint step=block/2;step;step/=2){
   uint other=lane^step;
   if(other>lane){
    uint a=demand[lane],b=demand[other];
    bool descending=(lane&block)==0;
    demand[lane]=descending?max(a,b):min(a,b);
    demand[other]=descending?min(a,b):max(a,b);
   }
   GroupMemoryBarrierWithGroupSync();
  }
 }
 if(lane<500)feedback.Store(lane*4,demand[lane]);
}
#else
[numthreads(8,8,1)]
void main(uint3 id:SV_DispatchThreadID){
 // 20 columns, 25 rows. Heights alternate between 172 and 173.
 uint2 cell=id.xy*uint2(20,25)/uint2(7680,4320);
 uint n=cell.x+20*cell.y;
 int2 p=int2(id.xy)-int2(cell.x*384+192,(cell.y*4320+2160)/25);
 int side=100+int(priority(n))*12;
 p.x-=int((params.x+n*5)%97)-48;
 float4 c=float4(-0.03125,0.03125,0.0625,1);
 if(all(abs(p)<side/2)){
  float2 uv=(float2(p)+0.5)/float(side)+0.5;
  uint k=key(n),slot=feedback.Load(2000+4*n);
  float lod=log2(256.0/side);
  float4 v;
  if(slot==0)v=coarse.SampleLevel(linearMip,float3(uv,k),max(0.0,lod-1));
#ifdef REFERENCE
  else v=firstBank.SampleLevel(linearMip,float3(uv,k),lod);
#else
  else if(slot<=512)v=firstBank.SampleLevel(linearMip,float3(uv,slot-1),lod);
  else v=secondBank.SampleLevel(linearMip,float3(uv,slot-513),lod);
#endif
  c=v+c*(1-v.a);
 }
 target[id.xy]=c;
}
#endif
