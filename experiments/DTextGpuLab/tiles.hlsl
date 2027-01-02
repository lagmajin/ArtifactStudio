float4 sprite(int n,int2 q){
 if(any(q<32)||any(q>=224))return 0;
 int3 a=int3((q-32)*16/3,0);
 float4 v;
 switch(n&3){
 case 0:v=tex0.Load(a);break;
 case 1:v=tex1.Load(a);break;
 case 2:v=tex2.Load(a);break;
 default:v=tex3.Load(a);
 }
 return v*tex4.Load(a).r;
}
[numthreads(8,8,1)]
void main(uint3 id:SV_DispatchThreadID){
 int2 p=int2(id.xy);
#ifdef HORIZONTAL
 int n=96+(p.x>>8)+2*(p.y>>8);
 precise float4 c=0;
 [loop]for(int i=-R;i<=R;i++)c+=sprite(n,(p&255)+int2(i,0))*weight[i+R];
 scratch[p]=c;
#else
 uint4 mask=masks[(p.y>>6)*60+(p.x>>6)];
 if((mask.w>>31)==0)return;
 mask.w&=0x7fffffffu;
 precise float4 c=sampleAt(tex0,int2(4*p.x+512,7*p.y+640));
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
