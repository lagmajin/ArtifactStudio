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
#ifdef TILES
extern "C" int frameHash(void*,unsigned);
#endif
template<class T> using Ptr=RefCntAutoPtr<T>;
static size_t load(const char* name,void* p,size_t cap){
 auto f=fopen(name,"rb");if(!f)abort();
 auto n=fread(p,1,cap,f);fclose(f);return n;
}
int main(int argc,char** argv){
#ifdef FUSION
#ifdef LIVE
 if(argc!=5)return 1;
 const int phase=atoi(argv[4]);if(phase<0||phase>2)return 1;
#else
 if(argc!=4)return 1;
#endif
 const int stages=atoi(argv[3]);if(stages<1||stages>8)return 1;
 constexpr int outputs=1;
#else
 if(argc!=3)return 1;
 constexpr int stages=8,outputs=2;
#endif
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
 const bool fp16=!strcmp(argv[2],"16");
 TextureDesc td;td.Type=RESOURCE_DIM_TEX_2D;td.Width=7680;td.Height=4320;
 td.Format=fp16?TEX_FORMAT_RGBA16_FLOAT:TEX_FORMAT_RGBA32_FLOAT;
 td.Name="HDR";td.BindFlags=BIND_UNORDERED_ACCESS;
 Ptr<ITexture> images[outputs],staging[outputs];
 for(auto& t:images){dev->CreateTexture(td,nullptr,&t);if(!t)return 3;}
 using Clock=std::chrono::steady_clock;
 auto elapsed=[](Clock::time_point t){return std::chrono::duration<double,std::milli>(Clock::now()-t).count();};
 auto initial=Clock::now();
 Ptr<ITexture> banks[2];
 double upload=0;
 for(unsigned bank=0;bank<2;bank++){
  TextureDesc desc=td;desc.Type=RESOURCE_DIM_TEX_2D_ARRAY;desc.ArraySize=2000;
  unsigned side=bank?256:128;
  desc.Width=desc.Height=side;desc.MipLevels=2;desc.BindFlags=BIND_SHADER_RESOURCE;desc.Usage=USAGE_IMMUTABLE;
  size_t size=size_t(side)*side*10*2000;
  auto bytes=static_cast<unsigned char*>(malloc(size));
  if(!bytes||load(bank?"../fine.raw":"../coarse.raw",bytes,size)!=size)return 16;
  static TextureSubResData data[4000];
  auto at=bytes;
  for(int i=0;i<4000;i++){
   unsigned w=side>>(i%2);
   data[i]=TextureSubResData{at,w*8};at+=w*w*8;
  }
  auto stamp=Clock::now();
  TextureData init{data,4000};
  dev->CreateTexture(desc,&init,&banks[bank]);if(!banks[bank])return 17;
  ctx->Flush();ctx->WaitForIdle();ctx->FinishFrame();dev->ReleaseStaleResources();
  upload+=elapsed(stamp);free(bytes);
 }
 printf("initial %.6f upload %.6f\n",elapsed(initial),upload);
 td.Usage=USAGE_STAGING;td.BindFlags=BIND_NONE;td.CPUAccessFlags=CPU_ACCESS_READ;
 dev->CreateTexture(td,nullptr,&staging[0]);if(!staging[0])return 18;
 BufferDesc bd;bd.Name="params";bd.Size=2016;bd.BindFlags=BIND_UNIFORM_BUFFER;
 Ptr<IBuffer> cb;dev->CreateBuffer(bd,nullptr,&cb);
 SamplerDesc sd;sd.MinFilter=sd.MagFilter=sd.MipFilter=FILTER_TYPE_LINEAR;
 sd.AddressU=sd.AddressV=sd.AddressW=TEXTURE_ADDRESS_CLAMP;
 Ptr<ISampler> sampler;dev->CreateSampler(sd,&sampler);
 unsigned code[65536];
 ShaderCreateInfo ci;ci.Desc.Name="scrub";ci.Desc.ShaderType=SHADER_TYPE_COMPUTE;
 ci.EntryPoint="main";ci.ByteCodeSize=load("ref.bin",code,sizeof code);ci.ByteCode=code;
 auto begin=Clock::now();
 Ptr<IShader> shader;dev->CreateShader(ci,&shader);if(!shader)return 5;
 ComputePipelineStateCreateInfo info;info.PSODesc.Name="HDR";info.pCS=shader;
 Ptr<IPipelineState> pipe;dev->CreateComputePipelineState(info,&pipe);if(!pipe)return 6;
 printf("pso %.6f\n",elapsed(begin));
 auto bind=[&](const char* name,IDeviceObject* obj){
  auto v=pipe->GetStaticVariableByName(SHADER_TYPE_COMPUTE,name);
  if(!v){printf("missing %s\n",name);return false;}v->Set(obj);return true;
 };
 if(!bind("Controls",cb)||!bind("target",images[0]->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS))||
    !bind("coarse",banks[0]->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE))||
    !bind("firstBank",banks[1]->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE))||!bind("linearMip",sampler))return 7;
 Ptr<IShaderResourceBinding> binding;pipe->CreateShaderResourceBinding(&binding,true);
 Ptr<IQuery> start,end;QueryDesc q;q.Type=QUERY_TYPE_TIMESTAMP;dev->CreateQuery(q,&start);dev->CreateQuery(q,&end);
 auto tr=RESOURCE_STATE_TRANSITION_MODE_TRANSITION;
 static unsigned profiles[300][504];
 if(load("plan.bin",profiles,sizeof profiles)!=sizeof profiles)return 12;
 auto frameStart=Clock::now();double samples[300],idleMs=0;
 for(int j=0;j<300;j++){
  if(phase==2 && j!=0 && j!=99 && j!=149 && j!=150 && j!=201 && j!=299)continue;
  for(int ideal=0;ideal<(phase==2?2:1);++ideal){
  if(ideal)for(unsigned n=0;n<500;n++)
   profiles[j][4+n]=((n*7+profiles[j][0]/16)%5)>=2?1:0;
  ctx->UpdateBuffer(cb,0,2016,profiles[j],tr);
  ctx->SetPipelineState(pipe);ctx->CommitShaderResources(binding,tr);
  ctx->EndQuery(start);ctx->DispatchCompute(DispatchComputeAttribs{960,540,1});ctx->EndQuery(end);
  ctx->Flush();auto waitStart=Clock::now();ctx->WaitForIdle();idleMs+=elapsed(waitStart);
  QueryDataTimestamp a{},b{};
  if(!start->GetData(&a,sizeof a)||!end->GetData(&b,sizeof b)||!a.Frequency||b.Counter<=a.Counter)return 9;
  samples[j]=1000.*double(b.Counter-a.Counter)/a.Frequency;
  if(j==20||j==299)printf("budget 0 usage %llu\n",localBytes());
  if(!phase)continue;
  ctx->CopyTexture(CopyTextureAttribs{images[0],tr,staging[0],tr});
  ctx->Flush();ctx->WaitForIdle();
  MappedTextureSubresource m;
  ctx->MapTextureSubresource(staging[0],0,0,MAP_READ,MAP_FLAG_DO_NOT_WAIT,nullptr,m);
  if(!m.pData||!frameHash(m.pData,unsigned(m.Stride)))return 11;
  if(phase==2){
   char name[64];snprintf(name,sizeof name,"quality-%d-%d.raw",j,ideal);
   auto out=fopen(name,"wb");if(!out)return 13;
   if(fwrite(m.pData,61440,4320,out)!=4320)return 14;
   fclose(out);
  }
  ctx->UnmapTextureSubresource(staging[0],0,0);
  }
 }
 printf("wall %.6f\n",elapsed(frameStart));
 printf("idle_ms %.6f\n",idleMs);
 for(double t:samples)printf("sample 0 %.9f 0\n",t);
 ctx->FinishFrame();dev->IdleGPU();
}
