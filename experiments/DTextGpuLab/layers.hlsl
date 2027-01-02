RWStructuredBuffer<uint> buf : register(u0);
uint4 unpackRGBA(uint x){
 return uint4(x,x>>8,x>>16,x>>24)&255;
}
[numthreads(8,8,1)]
void main(uint3 id:SV_DispatchThreadID){
 uint w=buf[0]&0x7fffffff,h=buf[1],n=w*h;
 if(id.x>=w||id.y>=h)return;
 int2 uv=int2(id.xy)-int2(buf[2],buf[3]);
 uint index=id.y*w+id.x;
 uint backOffset=(buf[0]>>31)!=0 ? 4+2*n : 4;
 uint4 back=unpackRGBA(buf[backOffset+index]);
 uint4 front=0;
 if(all(uv>=0)&&all(uv<int2(w,h)))
  front=unpackRGBA(buf[4+n+uv.y*w+uv.x]);
 uint4 rgba=front+(back*(255-front.a)+127)/255;
 buf[4+2*n+index]=rgba.r|(rgba.g<<8)|(rgba.b<<16)|(rgba.a<<24);
}
