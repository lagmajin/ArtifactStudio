BIND(2) Texture2D<float4> atlas[100]:register(t0);
#ifdef __spirv__
[[vk::image_format("rgba32f")]]
#endif
BIND(3) RWTexture2D<float4> scratch:register(u1);
#ifdef PAGE_REQUEST
BIND(4) RWByteAddressBuffer requests:register(u2);
[numthreads(100,1,1)]
void main(uint n:SV_GroupIndex){
 uint side=n>=88?extra[0].y:192;
 uint level=clamp(uint(floor(log2(512.0/side))),1u,2u);
 uint cell=(n+(n>=88?extra[0].x:0))%28;
 requests.Store(4*n,n==0?0:(cell|(level<<8)));
}
#elif defined(COMPACT)
BIND(4) RWByteAddressBuffer arguments:register(u2);
groupshared uint count;
[numthreads(256,1,1)]
void main(uint lane:SV_GroupIndex){
 if(!lane)count=0;
 GroupMemoryBarrierWithGroupSync();
 for(uint i=lane;i<2040;i+=256){
  if(masks[i].w>>31){
   uint dst;
   InterlockedAdd(count,1,dst);
   scratch[uint2(dst%512,512+dst/512)]=float4(float(i),0,0,0);
  }
 }
 GroupMemoryBarrierWithGroupSync();
 if(!lane)arguments.Store3(0,uint3(8,8,count));
}
#else
float4 sprite(int n,int2 q){
#ifdef MIP_ATLAS
 int size=n>=88?int(extra[0].y):192;
 int2 pos=q-(256-size)/2;
 if(any(pos<0)||any(pos>=size))return 0;
 uint key=extra[1+n/4][n%4];
 int page=int(key&255),level=int(key>>8);
 int2 origin=int2(page%7,page/7)*512+int2(level==2?256:0,0);
 return atlas[n].Load(int3(origin+pos*(512>>level)/size,0));
#else
 if(any(q<32)||any(q>=224))return 0;
#ifdef WINDOWED
 int page=(n+(n>=88?int(extra[0].x):0))%28;
 int2 origin=int2(page%7,page/7)*512;
 return atlas[n].Load(int3(origin+(q-32)*512/192,0));
#elif defined(UHD)
 return atlas[n].Load(int3((q-32)*int2(3840,2160)/192,0));
#else
 return atlas[n].Load(int3((q-32)*4/3,0));
#endif
#endif
}
[numthreads(8,8,1)]
void main(uint3 id:SV_DispatchThreadID,uint3 group:SV_GroupID){
 int2 p=int2(id.xy);
#ifdef HORIZONTAL
 int n=96+(p.x>>8)+2*(p.y>>8);
 precise float4 c=0;
 [loop]for(int i=-R;i<=R;i++)c+=sprite(n,(p&255)+int2(i,0))*weight[i+R];
 scratch[p]=c;
#else
#ifdef INDIRECT
 uint t=(uint)scratch[int2(group.z%512,512+group.z/512)].x;
 p+=int2(t%60,t/60)*64;
 if(p.y>=2160)return;
#endif
 uint4 mask=masks[(p.y>>6)*60+(p.x>>6)];
 if((mask.w>>31)==0)return;
 mask.w&=0x7fffffffu;
#ifdef UHD
 precise float4 c=atlas[0].Load(int3(p,0));
#else
 precise float4 c=atlas[0].Load(int3(p*256/int2(3840,2160),0));
#endif
 [loop]for(int k=0;k<4;k++){
  uint bits=mask[k];
  [loop]while(bits){
   int n=k*32+firstbitlow(bits);
   bits&=bits-1;
   int4 layer=layers[n];
   int2 q=p-layer.xy;
   if(any(q<0)||any(q>=256))continue;
   precise float4 s=0;
   if(layer.w<0)s=sprite(n,q);
   else{
    int2 slot=int2(layer.w&1,layer.w>>1)*256;
    [loop]for(int j=-R;j<=R;j++){
     if(q.y+j>=0&&q.y+j<256)s+=scratch[slot+q+int2(0,j)]*weight[j+R];
    }
   }
   c=over(c,s*(float(layer.z)/256));
  }
 }
 target[p]=storeColor(c);
#endif
}
#endif
