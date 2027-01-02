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
 TextureDesc td;td.Type=RESOURCE_DIM_TEX_2D;td.Width=3840;td.Height=2160;
 td.Format=fp16?TEX_FORMAT_RGBA16_FLOAT:TEX_FORMAT_RGBA32_FLOAT;
 td.Name="HDR";td.BindFlags=BIND_UNORDERED_ACCESS;
 Ptr<ITexture> images[outputs],staging[outputs];
 for(auto& t:images){dev->CreateTexture(td,nullptr,&t);if(!t)return 3;}
#ifdef LAYERS
#ifdef STREAM
#ifdef ADAPTIVE
 constexpr int textureCount=100,side=3840,rows=2160;
#else
 constexpr int textureCount=100,side=256;
#endif
 IDeviceObject* views[textureCount]{};
#else
 constexpr int textureCount=6,side=1024;
#endif
 Ptr<ITexture> inputs[textureCount],scratch;
 if(stages>1){
  auto temp=td;temp.Name="masked";temp.Format=TEX_FORMAT_RGBA32_FLOAT;
  #ifdef TILES
  if(stages==3)temp.Width=temp.Height=512;
#endif
  dev->CreateTexture(temp,nullptr,&scratch);if(!scratch)return 15;
 }
#ifdef PAGED
 double readMs=0,uploadMs=0;
#endif
 for(int i=0;i<textureCount;i++){
#ifdef PAGED
  auto loadStart=std::chrono::steady_clock::now();
#endif
  auto img=td;img.Width=img.Height=side;img.Format=TEX_FORMAT_RGBA16_FLOAT;
#ifdef ADAPTIVE
  img.Height=rows;
#else
  constexpr int rows=side;
#endif
  img.BindFlags=BIND_SHADER_RESOURCE;img.Usage=USAGE_IMMUTABLE;
  char name[32];snprintf(name,sizeof name,"input%d.raw",i);
  constexpr size_t size=side*rows*8;
  auto bytes=malloc(size);if(!bytes||load(name,bytes,size)!=size)return 16;
#ifdef PAGED
  auto uploadStart=std::chrono::steady_clock::now();
  readMs+=std::chrono::duration<double,std::milli>(uploadStart-loadStart).count();
#endif
  TextureSubResData sub{bytes,side*8};TextureData init{&sub,1};
  dev->CreateTexture(img,&init,&inputs[i]);free(bytes);if(!inputs[i])return 17;
#ifdef ADAPTIVE
  if(i%4==3){ctx->Flush();ctx->WaitForIdle();ctx->FinishFrame();dev->ReleaseStaleResources();}
#ifdef PAGED
  uploadMs+=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-uploadStart).count();
  if(i==99)printf("load_ms %.6f upload_ms %.6f\n",readMs,uploadMs);
#endif
#endif
 }
#endif
 td.BindFlags=BIND_NONE;td.Usage=USAGE_STAGING;td.CPUAccessFlags=CPU_ACCESS_READ;
 for(auto& t:staging){dev->CreateTexture(td,nullptr,&t);if(!t)return 4;}
#ifdef LIVE
#ifdef TILES
 static float profiles[300][8704];
#elif defined(ANIMATION)
 float profiles[12][8];
#else
 float profiles[3][8];
#endif
 if(load("profiles.bin",profiles,sizeof profiles)!=sizeof profiles)return 12;
 BufferDesc desc;desc.Name="Controls";desc.Size=sizeof profiles[0];desc.BindFlags=BIND_UNIFORM_BUFFER;
 Ptr<IBuffer> controls;dev->CreateBuffer(desc,nullptr,&controls);if(!controls)return 13;
 double setupMs=0;
#endif
 Ptr<IPipelineState> p[8];
 Ptr<IShaderResourceBinding> bindings[8];
#ifdef TILES
 for(int i=0;i<3;i++){
#else
 for(int i=0;i<stages;i++){
#endif
  char name[16];snprintf(name,sizeof name,"%d.bin",i);
  unsigned code[65536];
  ShaderCreateInfo ci;ci.Desc.Name="blend";ci.Desc.ShaderType=SHADER_TYPE_COMPUTE;
  ci.EntryPoint="main";ci.ByteCodeSize=load(name,code,sizeof code);ci.ByteCode=code;
#ifdef LIVE
  auto begin=std::chrono::steady_clock::now();
#endif
  Ptr<IShader> shader;dev->CreateShader(ci,&shader);if(!shader)return 5;
  ComputePipelineStateCreateInfo info;info.PSODesc.Name="HDR";info.pCS=shader;
  dev->CreateComputePipelineState(info,&p[i]);if(!p[i])return 6;
#ifdef LIVE
  auto cost=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-begin).count();
#ifdef TILES
  if(i==2)printf("newpso %.6f\n",cost);else
#endif
  setupMs+=cost;
#ifndef LAYERS
  if(i){
   auto cb=p[i]->GetStaticVariableByName(SHADER_TYPE_COMPUTE,"Controls");
   if(!cb)return 14;
   cb->Set(controls);
  }
#endif
#endif
#ifdef LAYERS
  for(Uint32 j=0;j<p[i]->GetStaticVariableCount(SHADER_TYPE_COMPUTE);j++){
   auto var=p[i]->GetStaticVariableByIndex(SHADER_TYPE_COMPUTE,j);
   ShaderResourceDesc d{};var->GetResourceDesc(d);
   if(!strcmp(d.Name,"Controls"))var->Set(controls);
   else if(!strcmp(d.Name,"target"))var->Set(images[0]->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS));
   else if(!strcmp(d.Name,"scratch"))var->Set(scratch->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS));
#ifdef STREAM
   else if(!strncmp(d.Name,"atlas",5)){
    for(int z=0;z<textureCount;z++)views[z]=inputs[z]->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    var->SetArray(views,0,textureCount);
   }
#endif
   else if(!strncmp(d.Name,"tex",3)&&d.Name[3]>='0'&&d.Name[3]<='5')
    var->Set(inputs[d.Name[3]-'0']->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE));
   else return 18;
  }
#else
  auto v=p[i]->GetStaticVariableByName(SHADER_TYPE_COMPUTE,"target");if(!v)return 7;
  v->Set(images[outputs==1?0:i/4]->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS));
#endif
  p[i]->CreateShaderResourceBinding(&bindings[i],true);
 }
#ifdef LIVE
 printf("pso %.6f\n",setupMs);
#endif
 Ptr<IQuery> start,end;
 QueryDesc q;q.Type=QUERY_TYPE_TIMESTAMP;
 dev->CreateQuery(q,&start);dev->CreateQuery(q,&end);
 if(!start||!end)return 8;
 auto tr=RESOURCE_STATE_TRANSITION_MODE_TRANSITION;
#ifdef TILES
#ifdef ADAPTIVE
 auto frameStart=std::chrono::steady_clock::now();
#endif
 double samples[300]{};
 const bool capture=phase==1;
 for(int j=0;j<300;j++){
#else
 double samples[24]{};
#ifdef ANIMATION
 const bool capture=phase==1;
 for(int j=0;j<(capture?12:36);j++){
#else
 for(int j=0;j<28;j++){
#endif
#endif
#ifdef LIVE
#ifndef RING
  ctx->UpdateBuffer(controls,0,32,profiles[j<4?phase:(j-3+phase)%3],tr);
#endif
#endif
  ctx->EndQuery(start);
#ifdef RING
#ifdef TILES
  {
   ctx->UpdateBuffer(controls,0,sizeof profiles[0],profiles[j],tr);
#elif defined(ANIMATION)
  {
   ctx->UpdateBuffer(controls,0,32,profiles[j%12],tr);
#else
  for(int slot=0;slot<3;slot++){
   ctx->UpdateBuffer(controls,0,32,profiles[(phase+slot+1+j)%3],tr);
#endif
#endif
#ifdef TILES
  for(int pass=0;pass<2;pass++){
#ifdef FEEDBACK
   unsigned sourceFrame;
   std::memcpy(&sourceFrame,&profiles[j][2140*4+2],sizeof sourceFrame);
   int i=pass==0 && sourceFrame>=150?2:pass;
#else
   int i=pass==0 && j>=150?2:pass;
#endif
#elif defined(FUSION)
  for(int i=0;i<stages;i++){
#else
  for(int i:{0,1,4,5,2,3,6,7}){
#endif
   ctx->SetPipelineState(p[i]);
   ctx->CommitShaderResources(bindings[i],tr);
#ifdef TILES
   if(pass==0)ctx->DispatchCompute(DispatchComputeAttribs{64,64,1});else
#endif
   ctx->DispatchCompute(DispatchComputeAttribs{480,270,1});
  }
#ifdef RING
  }
#endif
  ctx->EndQuery(end);ctx->Flush();ctx->WaitForIdle();
  QueryDataTimestamp a{},b{};
  if(!start->GetData(&a,sizeof a)||!end->GetData(&b,sizeof b)||!a.Frequency||
     a.Frequency!=b.Frequency||b.Counter<=a.Counter)return 9;
#ifdef TILES
  if(j==20||j==299)printf("local %llu\n",localBytes());
  samples[j]=1000.*double(b.Counter-a.Counter)/a.Frequency;
  if(!capture)continue;
#elif defined(ANIMATION)
  if(j==11)printf("local %llu\n",localBytes());
  if(j>=12)samples[j-12]=1000.*double(b.Counter-a.Counter)/a.Frequency;
  if(!capture)continue;
  char filename[32];snprintf(filename,sizeof filename,"%d.raw",j);
  auto f=fopen(filename,"wb");if(!f)return 10;
#else
  if(j==3)printf("local %llu\n",localBytes());
  if(j>=4)samples[j-4]=1000.*double(b.Counter-a.Counter)/a.Frequency;
 }
 for(double time:samples)printf("pair_ms %.9f\n",time);
 auto f=fopen("result.raw","wb");if(!f)return 10;
 #endif
 for(int i=0;i<outputs;i++){
  ctx->CopyTexture(CopyTextureAttribs{images[i],tr,staging[i],tr});
  ctx->Flush();ctx->WaitForIdle();
  MappedTextureSubresource m;
  ctx->MapTextureSubresource(staging[i],0,0,MAP_READ,MAP_FLAG_DO_NOT_WAIT,nullptr,m);
  if(!m.pData)return 11;
#ifdef TILES
  if(!frameHash(m.pData,unsigned(m.Stride)))return 23;
#else
  for(int y=0;y<2160;y++)fwrite(static_cast<char*>(m.pData)+m.Stride*y,fp16?8:16,3840,f);
  #endif
  ctx->UnmapTextureSubresource(staging[i],0,0);
 }
 #ifndef TILES
 fclose(f);
 #endif
#ifdef ANIMATION
 }
#ifdef ADAPTIVE
 printf("wall %.6f\n",std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-frameStart).count());
#endif
 if(!capture)for(double time:samples)printf("gpu_ms %.9f\n",time);
#endif
 ctx->FinishFrame();dev->IdleGPU();
 return 0;
}
