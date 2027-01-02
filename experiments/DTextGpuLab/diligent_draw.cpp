#include <windows.h>
#ifdef ALIAS_TEST
extern "C" unsigned long long localBytes();
#endif
#include <DiligentCore/Graphics/GraphicsEngine/interface/Query.h>
#include <cstdio>
#include <cstring>
#include <chrono>
#include <cstdlib>
#include <DiligentCore/Graphics/GraphicsEngineD3D12/interface/EngineFactoryD3D12.h>
#include <DiligentCore/Graphics/GraphicsEngineVulkan/interface/EngineFactoryVk.h>
#include <DiligentCore/Graphics/GraphicsEngine/interface/RenderDevice.h>
#include <DiligentCore/Graphics/GraphicsEngine/interface/DeviceContext.h>
#include <DiligentCore/Common/interface/RefCntAutoPtr.hpp>
using namespace Diligent;
template<class T> using Ptr=RefCntAutoPtr<T>;
static size_t load(const char* name,void* p,size_t cap){
 auto f=fopen(name,"rb");if(!f)abort();
 auto n=fread(p,1,cap,f);fclose(f);return n;
}
int main(int argc,char** argv){
 const bool single=argc==3 && !strcmp(argv[2],"single");
 if(argc!=2 && !single)return 1;
 bool vk=!strcmp(argv[1],"vk");
 Ptr<IRenderDevice> dev;Ptr<IDeviceContext> ctx;
 if(vk){
  EngineVkCreateInfo ci;ci.EnableValidation=false;
#ifdef GRAPH_TEST
#ifdef ALIAS_TEST
  ci.QueryPoolSizes[QUERY_TYPE_TIMESTAMP]=512;
#endif
  ci.Features.TimestampQueries=DEVICE_FEATURE_STATE_ENABLED;
  ci.Features.ShaderResourceRuntimeArrays=DEVICE_FEATURE_STATE_ENABLED;
#endif
  GetEngineFactoryVk()->CreateDeviceAndContextsVk(ci,&dev,&ctx);
 }else{
  EngineD3D12CreateInfo ci;ci.EnableValidation=false;
#ifdef GRAPH_TEST
#ifdef ALIAS_TEST
  ci.QueryPoolSizes[QUERY_TYPE_TIMESTAMP]=512;
#endif
  ci.Features.TimestampQueries=DEVICE_FEATURE_STATE_ENABLED;
  ci.Features.ShaderResourceRuntimeArrays=DEVICE_FEATURE_STATE_ENABLED;
#endif
  GetEngineFactoryD3D12()->CreateDeviceAndContextsD3D12(ci,&dev,&ctx);
 }
 if(!dev||!ctx)return 2;
 if(!vk){
  char path[2048]{};
  GetModuleFileNameA(GetModuleHandleA("D3D12Core.dll"),path,sizeof path);
  printf("runtime %s\n",path);
 }
 printf("adapter %s\n",dev->GetAdapterInfo().Description);
 auto shader=[&](bool vertex){
  unsigned code[16384];
  ShaderCreateInfo ci;
  ci.Desc.Name=vertex?"VS":"PS";
  ci.Desc.ShaderType=vertex?SHADER_TYPE_VERTEX:SHADER_TYPE_PIXEL;
  ci.EntryPoint=vertex?"vsMain":"psMain";
  ci.ByteCodeSize=load(vertex?"vs.bin":"ps.bin",code,sizeof code);
  ci.ByteCode=code;
  Ptr<IShader> out;dev->CreateShader(ci,&out);
  if(!out)abort();return out;
 };
 auto vs=shader(true),ps=shader(false);
 GraphicsPipelineStateCreateInfo info;
 info.PSODesc.Name="Quad";info.PSODesc.PipelineType=PIPELINE_TYPE_GRAPHICS;
 info.pVS=vs;info.pPS=ps;
 auto &g=info.GraphicsPipeline;
 LayoutElement elements[]={{0,0,2,VT_FLOAT32,False},{1,0,2,VT_FLOAT32,False}};
 g.InputLayout.LayoutElements=elements;g.InputLayout.NumElements=2;
 g.PrimitiveTopology=PRIMITIVE_TOPOLOGY_TRIANGLE_LIST;
 g.NumRenderTargets=1;g.RTVFormats[0]=TEX_FORMAT_RGBA8_UNORM;
 g.RasterizerDesc.CullMode=CULL_MODE_NONE;
 g.DepthStencilDesc.DepthEnable=False;
 auto &blend=g.BlendDesc.RenderTargets[0];blend.BlendEnable=True;
 blend.SrcBlend=BLEND_FACTOR_SRC_ALPHA;blend.DestBlend=BLEND_FACTOR_INV_SRC_ALPHA;
 blend.SrcBlendAlpha=BLEND_FACTOR_ONE;blend.DestBlendAlpha=BLEND_FACTOR_INV_SRC_ALPHA;
 Ptr<IPipelineState> pso;dev->CreateGraphicsPipelineState(info,&pso);
 if(!pso)return 3;
 auto buffer=[&](const char* file,Diligent::BIND_FLAGS flags,unsigned n){
  unsigned char bytes[512];if(load(file,bytes,n)!=n)abort();
  BufferDesc desc;desc.Name=file;desc.Size=n;desc.Usage=USAGE_IMMUTABLE;desc.BindFlags=flags;
  BufferData data{bytes,n};Ptr<IBuffer> b;dev->CreateBuffer(desc,&data,&b);return b;
 };
 auto vb=buffer("vb",BIND_VERTEX_BUFFER,288),ib=buffer("ib",BIND_INDEX_BUFFER,12),cb=buffer("cb",BIND_UNIFORM_BUFFER,16);
 TextureDesc td;td.Type=RESOURCE_DIM_TEX_2D;td.Width=128;td.Height=128;
 td.Format=TEX_FORMAT_RGBA8_UNORM;td.MipLevels=1;td.Name="atlas";
 td.BindFlags=BIND_SHADER_RESOURCE;td.Usage=USAGE_IMMUTABLE;
 unsigned char pixels[65536];if(load("atlas",pixels,sizeof pixels)!=sizeof pixels)return 4;
 TextureSubResData sub{pixels,512};TextureData data{&sub,1};
 Ptr<ITexture> tex,rt,read;
 dev->CreateTexture(td,&data,&tex);
#ifdef GRAPH_TEST
 Ptr<ITexture> extras[3],output;
 IDeviceObject* views[4]={tex->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE)};
 for(int i=1;i<4;i++){
  char name[]="atlas0";name[5]+=i;
  if(load(name,pixels,sizeof pixels)!=sizeof pixels)return 8;
  dev->CreateTexture(td,&data,&extras[i-1]);
  views[i]=extras[i-1]->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
 }
 Ptr<IQuery> t0,t1;
 QueryDesc query;query.Type=QUERY_TYPE_TIMESTAMP;
 dev->CreateQuery(query,&t0);dev->CreateQuery(query,&t1);
 if(!t0||!t1)return 9;
#ifdef ALIAS_TEST
 Ptr<IQuery> times[161];
 for(auto& q:times){dev->CreateQuery(query,&q);if(!q)return 9;}
#endif
#endif
 td.Width=960;td.Height=540;td.Name="rt";td.BindFlags=BIND_RENDER_TARGET;td.Usage=USAGE_DEFAULT;
 dev->CreateTexture(td,nullptr,&rt);
#ifdef GRAPH_TEST
 td.Name="graph-output";td.BindFlags=BIND_SHADER_RESOURCE;dev->CreateTexture(td,nullptr,&output);
#ifdef ALIAS_TEST
 Ptr<ITexture> temp[3];
 for(auto& t:temp){dev->CreateTexture(td,nullptr,&t);if(!t)return 12;}
#endif
#endif
 td.Name="read";td.BindFlags=BIND_NONE;td.Usage=USAGE_STAGING;td.CPUAccessFlags=CPU_ACCESS_READ;
 dev->CreateTexture(td,nullptr,&read);
 SamplerDesc sd;sd.MinFilter=sd.MagFilter=sd.MipFilter=FILTER_TYPE_LINEAR;
 sd.AddressU=sd.AddressV=sd.AddressW=TEXTURE_ADDRESS_CLAMP;
 Ptr<ISampler> sampler;dev->CreateSampler(sd,&sampler);
 auto bind=[&](SHADER_TYPE stage,const char* name,IDeviceObject* obj){
  auto v=pso->GetStaticVariableByName(stage,name);if(!v){printf("missing %s\n",name);exit(5);}v->Set(obj);
 };
 bind(SHADER_TYPE_VERTEX,"Transform",cb);
#ifdef GRAPH_TEST
 auto array=pso->GetStaticVariableByName(SHADER_TYPE_PIXEL,"atlas");
 if(!array)return 10;
 array->SetArray(views,0,4);
#else
 bind(SHADER_TYPE_PIXEL,"atlas",tex->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
#endif
 bind(SHADER_TYPE_PIXEL,"linearClamp",sampler);
 Ptr<IShaderResourceBinding> srb;pso->CreateShaderResourceBinding(&srb,true);
 auto rtv=rt->GetDefaultView(TEXTURE_VIEW_RENDER_TARGET);
 auto tr=RESOURCE_STATE_TRANSITION_MODE_TRANSITION;
 auto batch=[&](int n){
#ifdef GRAPH_TEST
#ifdef ALIAS_TEST
  int k=0;ctx->EndQuery(times[k++]);
#else
  ctx->EndQuery(t0);
#endif
#endif
  for(int j=0;j<n;j++){
   ctx->SetRenderTargets(1,&rtv,nullptr,tr);
   float clear[]={0.0f,0.0f,0.0f,0.0f};
   ctx->ClearRenderTarget(rtv,clear,tr);ctx->SetPipelineState(pso);
   ctx->CommitShaderResources(srb,tr);
   IBuffer* buf=vb;Uint64 offset=0;ctx->SetVertexBuffers(0,1,&buf,&offset,tr,SET_VERTEX_BUFFERS_FLAG_RESET);
   ctx->SetIndexBuffer(ib,0,tr);
   ctx->Draw(DrawAttribs{6,DRAW_FLAG_NONE,1,0});
   DrawIndexedAttribs ix;ix.NumIndices=6;ix.IndexType=VT_UINT16;ix.BaseVertex=6;
   if(!single)ctx->DrawIndexed(ix);
   if(!single)ctx->Draw(DrawAttribs{6,DRAW_FLAG_NONE,4,12});
#ifdef GRAPH_TEST
   ctx->SetRenderTargets(0,nullptr,nullptr,tr);
#ifdef ALIAS_TEST
   ctx->EndQuery(times[k++]);
   ITexture* source=rt;
   for(auto& t:temp){
    ctx->CopyTexture(CopyTextureAttribs{source,tr,t,tr});
    ctx->EndQuery(times[k++]);source=t;
   }
   ctx->CopyTexture(CopyTextureAttribs{source,tr,output,tr});
   ctx->EndQuery(times[k++]);
#else
   ctx->CopyTexture(CopyTextureAttribs{rt,tr,output,tr});
#endif
#endif
  }
#ifdef GRAPH_TEST
#ifdef ALIAS_TEST
  if(k!=5*n+1)exit(10);
#else
  ctx->EndQuery(t1);
#endif
#endif
  ctx->Flush();ctx->WaitForIdle();
#ifdef GRAPH_TEST
#ifdef ALIAS_TEST
  QueryDataTimestamp prev{};
  double us[5]{};
  for(int i=0;i<k;++i){
   QueryDataTimestamp cur{};
   if(!times[i]->GetData(&cur,sizeof cur)||!cur.Frequency)exit(11);
   if(i){
    if(cur.Counter<prev.Counter||cur.Frequency!=prev.Frequency)exit(11);
    us[(i-1)%5]+=1e6*double(cur.Counter-prev.Counter)/cur.Frequency/n;
   }
   prev.Counter=cur.Counter;prev.Frequency=cur.Frequency;
  }
  if(n==32){
   printf("profile %.9f %.9f %.9f %.9f %.9f\n",us[0],us[1],us[2],us[3],us[4]);
   printf("gpu_us %.9f\n",us[0]+us[1]+us[2]+us[3]+us[4]);
  }
#else
  QueryDataTimestamp a{},b{};
  if(!t0->GetData(&a,sizeof a)||!t1->GetData(&b,sizeof b)||!a.Frequency||
     a.Frequency!=b.Frequency||b.Counter<=a.Counter)exit(11);
  if(n==32)printf("gpu_us %.9f\n",1e6*double(b.Counter-a.Counter)/a.Frequency/n);
#endif
#endif
 };
 batch(8);
#ifdef ALIAS_TEST
 printf("local %llu\n",localBytes());
#endif
 for(int j=0;j<9;j++){
  auto start=std::chrono::steady_clock::now();batch(32);
  printf("batch %.6f\n",std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-start).count());
 }
 ctx->SetRenderTargets(0,nullptr,nullptr,tr);
#ifdef GRAPH_TEST
 ctx->CopyTexture(CopyTextureAttribs{output,tr,read,tr});
#else
 ctx->CopyTexture(CopyTextureAttribs{rt,tr,read,tr});
#endif
 ctx->Flush();ctx->WaitForIdle();
 MappedTextureSubresource mapped;
 ctx->MapTextureSubresource(read,0,0,MAP_READ,MAP_FLAG_DO_NOT_WAIT,nullptr,mapped);
 if(!mapped.pData)return 6;
 auto f=fopen("reference.raw","wb");if(!f)return 7;
 for(int i=0;i<540;i++)fwrite(static_cast<char*>(mapped.pData)+i*mapped.Stride,4,960,f);
 fclose(f);ctx->UnmapTextureSubresource(read,0,0);
 ctx->FinishFrame();dev->IdleGPU();
 return 0;
}
