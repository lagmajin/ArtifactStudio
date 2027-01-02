#include <windows.h>
extern "C" unsigned long long localBytes();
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
 if(argc!=5)return 1;
 bool vk=!strcmp(argv[1],"vk");
 Ptr<IRenderDevice> dev;Ptr<IDeviceContext> ctx;
 if(vk){
  EngineVkCreateInfo ci;ci.EnableValidation=false;
  ci.Features.TimestampQueries=DEVICE_FEATURE_STATE_ENABLED;
  GetEngineFactoryVk()->CreateDeviceAndContextsVk(ci,&dev,&ctx);
 }else{
  EngineD3D12CreateInfo ci;ci.EnableValidation=false;
  ci.Features.TimestampQueries=DEVICE_FEATURE_STATE_ENABLED;
  GetEngineFactoryD3D12()->CreateDeviceAndContextsD3D12(ci,&dev,&ctx);
 }
 if(!dev||!ctx)return 2;
 if(!vk){
  char path[2048]{};
  GetModuleFileNameA(GetModuleHandleA("D3D12Core.dll"),path,sizeof path);
  printf("runtime %s\n",path);
 }
 printf("adapter %s\n",dev->GetAdapterInfo().Description);
 const int frames=atoi(argv[3]);if(frames<1||frames>2)return 12;
 const bool fused=!strcmp(argv[4],"fused");
 const bool fp16=!strcmp(argv[2],"16");
 TextureDesc td;td.Type=RESOURCE_DIM_TEX_2D;td.Width=3840;td.Height=2160;
 td.Format=fp16?TEX_FORMAT_RGBA16_FLOAT:TEX_FORMAT_RGBA32_FLOAT;
 td.Name="HDR";td.BindFlags=BIND_UNORDERED_ACCESS;
 Ptr<ITexture> images[4],staging[4];
 for(int i=0;i<frames*2;i++){
  td.BindFlags=i%2?BIND_RENDER_TARGET:BIND_UNORDERED_ACCESS;
  dev->CreateTexture(td,nullptr,&images[i]);if(!images[i])return 3;
 }
 td.BindFlags=BIND_NONE;td.Usage=USAGE_STAGING;td.CPUAccessFlags=CPU_ACCESS_READ;
 for(int i=0;i<frames*2;i++){dev->CreateTexture(td,nullptr,&staging[i]);if(!staging[i])return 4;}
 Ptr<IPipelineState> graphics[2];
 for(int i=0;i<frames;i++){
  auto shader=[&](bool vertex){
   unsigned code[65536];
   ShaderCreateInfo ci;
   ci.Desc.Name=vertex?"VS":"PS";
   ci.Desc.ShaderType=vertex?SHADER_TYPE_VERTEX:SHADER_TYPE_PIXEL;
   ci.EntryPoint=vertex?"vsMain":"psMain";
   ci.ByteCodeSize=load(vertex?"vs.bin":(i?"ps1.bin":"ps0.bin"),code,sizeof code);
   ci.ByteCode=code;
   Ptr<IShader> out;dev->CreateShader(ci,&out);return out;
  };
  auto vs=shader(true),ps=shader(false);if(!vs||!ps)return 13;
  GraphicsPipelineStateCreateInfo info;
  info.PSODesc.Name="Full";info.PSODesc.PipelineType=PIPELINE_TYPE_GRAPHICS;
  info.pVS=vs;info.pPS=ps;
  auto &g=info.GraphicsPipeline;
  g.PrimitiveTopology=PRIMITIVE_TOPOLOGY_TRIANGLE_LIST;
  g.NumRenderTargets=1;g.RTVFormats[0]=td.Format;
  g.RasterizerDesc.CullMode=CULL_MODE_NONE;
  g.DepthStencilDesc.DepthEnable=False;
  dev->CreateGraphicsPipelineState(info,&graphics[i]);if(!graphics[i])return 14;
 }
 Ptr<IPipelineState> p[8];
 Ptr<IShaderResourceBinding> bindings[8];
 for(int i=0;i<frames*4;i++){
  if(fused&&i%4)continue;
  char name[16];snprintf(name,sizeof name,fused?"f%d.bin":"%d.bin",i);
  unsigned code[65536];
  ShaderCreateInfo ci;ci.Desc.Name="blend";ci.Desc.ShaderType=SHADER_TYPE_COMPUTE;
  ci.EntryPoint="main";ci.ByteCodeSize=load(name,code,sizeof code);ci.ByteCode=code;
  Ptr<IShader> shader;dev->CreateShader(ci,&shader);if(!shader)return 5;
  ComputePipelineStateCreateInfo info;info.PSODesc.Name="HDR";info.pCS=shader;
  dev->CreateComputePipelineState(info,&p[i]);if(!p[i])return 6;
  auto v=p[i]->GetStaticVariableByName(SHADER_TYPE_COMPUTE,"target");if(!v)return 7;
  v->Set(images[2*(i/4)]->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS));
  p[i]->CreateShaderResourceBinding(&bindings[i],true);
 }
 Ptr<IQuery> start,end;
 QueryDesc q;q.Type=QUERY_TYPE_TIMESTAMP;
 dev->CreateQuery(q,&start);dev->CreateQuery(q,&end);
 if(!start||!end)return 8;
 auto tr=RESOURCE_STATE_TRANSITION_MODE_TRANSITION;
 double samples[24]{},wall[24]{};
 for(int j=0;j<28;j++){
  auto begin=std::chrono::steady_clock::now();
  ctx->EndQuery(start);
  for(int i=0;i<4*frames;i++){
   if(fused&&i%4)continue;
   ctx->SetPipelineState(p[i]);
   ctx->CommitShaderResources(bindings[i],tr);
   ctx->DispatchCompute(DispatchComputeAttribs{480,270,1});
  }
  for(int i=0;i<frames;i++){
   auto view=images[2*i+1]->GetDefaultView(TEXTURE_VIEW_RENDER_TARGET);
   ctx->SetRenderTargets(1,&view,nullptr,tr);
   ctx->SetPipelineState(graphics[i]);
   ctx->Draw(DrawAttribs{3,DRAW_FLAG_NONE,1,0});
   ctx->SetRenderTargets(0,nullptr,nullptr,tr);
  }
  ctx->EndQuery(end);ctx->Flush();ctx->WaitForIdle();
  QueryDataTimestamp a{},b{};
  if(!start->GetData(&a,sizeof a)||!end->GetData(&b,sizeof b)||!a.Frequency||
     a.Frequency!=b.Frequency||b.Counter<=a.Counter)return 9;
  if(j>=4)wall[j-4]=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-begin).count();
  if(j==3)printf("local %llu\n",localBytes());
  if(j>=4)samples[j-4]=1000.*double(b.Counter-a.Counter)/a.Frequency;
 }
 for(double time:wall)printf("wall_ms %.9f\n",time);
 for(double time:samples)printf("pair_ms %.9f\n",time);
 auto f=fopen("result.raw","wb");if(!f)return 10;
 for(int i=0;i<2*frames;i++){
  ctx->CopyTexture(CopyTextureAttribs{images[i],tr,staging[i],tr});
  ctx->Flush();ctx->WaitForIdle();
  MappedTextureSubresource m;
  ctx->MapTextureSubresource(staging[i],0,0,MAP_READ,MAP_FLAG_DO_NOT_WAIT,nullptr,m);
  if(!m.pData)return 11;
  for(int y=0;y<2160;y++)fwrite(static_cast<char*>(m.pData)+m.Stride*y,fp16?8:16,3840,f);
  ctx->UnmapTextureSubresource(staging[i],0,0);
 }
 fclose(f);ctx->FinishFrame();dev->IdleGPU();
 return 0;
}
