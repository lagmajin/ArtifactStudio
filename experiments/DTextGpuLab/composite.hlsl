RWStructuredBuffer<uint> buf : register(u0);
uint coverage(int2 d,uint i){
 int2 wh=int2(buf[i+5],buf[i+6]);
 int c=buf[i+2],s=buf[i+3];
 int2 uv=int2(c*d.x+s*d.y,c*d.y-s*d.x)+wh*128;
 if(any(uv<0)||any(uv>=wh*256))return 0;
 uint at=128+buf[i+4]+(uv.x>>8)+672*(uv.y>>8);
 uint2 f=uint2(uv)&255;
 uint a=buf[at]*(256-f.x)+buf[at+1]*f.x;
 uint b=buf[at+672]*(256-f.x)+buf[at+673]*f.x;
 return (a*(256-f.y)+b*f.y+32768)>>16;
}
[numthreads(8,8,1)]
void main(uint3 id:SV_DispatchThreadID){
 if(id.x>=960||id.y>=540)return;
 uint3 rgb=uint3(9,14,25);
 [loop] for(uint i=0;i<96;i+=8){
  int2 d=int2(id.xy)-int2(buf[i],buf[i+1]);
  if(any(abs(d)>56))continue;
  uint tint=buf[i+7];
  uint a=(coverage(d,i)*(tint>>24)+127)/255;
  rgb=(rgb*(255-a)+(uint3(tint,tint>>8,tint>>16)&255)*a+127)/255;
 }
 buf[51200+id.y*960+id.x]=0xff000000|rgb.x|(rgb.y<<8)|(rgb.z<<16);
}
