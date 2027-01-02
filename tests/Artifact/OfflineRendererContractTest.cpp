#include <gtest/gtest.h>

#include <algorithm>
#include <cmath>
#ifdef ARTIFACT_D_ASYNC_COMPUTE
#include <chrono>
#include <cstdio>
#include <memory>
#include <thread>
#include <DeviceContext.h>
#include <Fence.h>
#include <RenderDevice.h>
#include <Texture.h>
#include <TextureView.h>
#include <RefCntAutoPtr.hpp>
extern "C" unsigned long long dg_renderer_submissions();
extern "C" unsigned long long dg_layer_creations();
extern "C" unsigned long long dg_depth_clears();
#endif

#include "DiligentHeadlessRenderer.hpp"
import Color.Float;
import Image.ImageF32x4_RGBA;
#ifdef ARTIFACT_D_ASYNC_COMPUTE
import Animation.Value;
import Frame.Position;
import Frame.Rate;
import Playback.Clock;
import Graphics.GPUcomputeContext;
import Graphics.LayerBlendPipeline;
import Layer.Blend;
import Memory.SharedPtr;

TEST(OfflineRendererContractTest, NativeDepthClearPreservesFloatValues)
{
    using namespace Diligent;
    ArtifactTest::HeadlessRenderer renderer;
    ASSERT_TRUE(renderer.initialize(97,53));
    auto device=renderer.device();
    auto ctx=renderer.immediateContext();
    auto* dsv=renderer.liveDepthStencilView();
    ASSERT_NE(dsv,nullptr);
    ASSERT_NE(renderer.liveDepthShaderResourceView(),nullptr);
    TextureDesc d;
    d.Name="Depth verification";
    d.Type=RESOURCE_DIM_TEX_2D;
    d.Width=97;
    d.Height=53;
    d.Format=TEX_FORMAT_D32_FLOAT;
    d.Usage=USAGE_STAGING;
    d.CPUAccessFlags=CPU_ACCESS_READ;
    RefCntAutoPtr<ITexture> read;
    device->CreateTexture(d,nullptr,&read);
    ASSERT_NE(read,nullptr);
    for (float value : {0.f,.375f,1.f}) {
        auto before=dg_depth_clears();
        renderer.clearDepthRenderTarget(dsv,value);
        ASSERT_EQ(dg_depth_clears(),before+1);
        ctx->SetRenderTargets(0,nullptr,nullptr,RESOURCE_STATE_TRANSITION_MODE_NONE);
        CopyTextureAttribs copy(dsv->GetTexture(),RESOURCE_STATE_TRANSITION_MODE_TRANSITION,
                                read,RESOURCE_STATE_TRANSITION_MODE_TRANSITION);
        ctx->CopyTexture(copy);
        renderer.flushAndWait(false);
        MappedTextureSubresource mapped;
        ctx->MapTextureSubresource(read,0,0,MAP_READ,MAP_FLAG_DO_NOT_WAIT,nullptr,mapped);
        ASSERT_NE(mapped.pData,nullptr);
        unsigned wrong=0;
        for(unsigned y=0;y<53;++y) {
            auto row=reinterpret_cast<const float*>(static_cast<const char*>(mapped.pData)+mapped.Stride*y);
            for(unsigned x=0;x<97;++x)wrong+=row[x]!=value;
        }
        ctx->UnmapTextureSubresource(read,0,0);
        EXPECT_EQ(wrong,0u);
    }
}

TEST(OfflineRendererContractTest, NativeComputePlayback)
{
    using namespace Diligent;
    constexpr Uint32 w = 1920, h = 1080;
    ArtifactTest::HeadlessRenderer renderer;
    const auto creations=dg_layer_creations();
    ASSERT_TRUE(renderer.initialize(w,h));
    EXPECT_GT(dg_layer_creations(),creations);
    auto device = renderer.device();
    auto ctx = renderer.immediateContext();
    ASSERT_EQ(device->GetDeviceInfo().Type, RENDER_DEVICE_TYPE_D3D12);
    auto gpu = std::make_shared<ArtifactCore::GpuContext>(device.RawPtr(), ctx.RawPtr());
    ArtifactCore::LayerBlendPipeline pipeline{ArtifactCore::SharedPtr<ArtifactCore::GpuContext>(gpu)};
    ASSERT_TRUE(pipeline.initialize());
    TextureDesc d;
    d.Name = "Native playback";
    d.Type = RESOURCE_DIM_TEX_2D;
    d.Width = w;
    d.Height = h;
    d.Format = TEX_FORMAT_RGBA16_FLOAT;
    d.BindFlags = BIND_SHADER_RESOURCE | BIND_UNORDERED_ACCESS | BIND_RENDER_TARGET;
    RefCntAutoPtr<ITexture> images[3];
    const float colors[3][4] = {{2,-.5f,.25f,.5f},{0,0,0,0},{0,0,0,0}};
    for (int i=0;i<3;++i) {
        device->CreateTexture(d,nullptr,&images[i]);
        ASSERT_NE(images[i],nullptr);
        auto* rtv = images[i]->GetDefaultView(TEXTURE_VIEW_RENDER_TARGET);
        ctx->SetRenderTargets(1,&rtv,nullptr,RESOURCE_STATE_TRANSITION_MODE_TRANSITION);
        ctx->ClearRenderTarget(rtv,colors[i],
                               RESOURCE_STATE_TRANSITION_MODE_TRANSITION);
    }
    ctx->SetRenderTargets(0,nullptr,nullptr,RESOURCE_STATE_TRANSITION_MODE_NONE);
    auto* a = images[0]->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* b = images[1]->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* c = images[2]->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS);
    ArtifactCore::AnimatableValueT<float> opacityTrack;
    opacityTrack.addKeyFrame(ArtifactCore::FramePosition(0),0.f);
    opacityTrack.addKeyFrame(ArtifactCore::FramePosition(30),1.f);
    opacityTrack.addKeyFrame(ArtifactCore::FramePosition(59),.75f);
    using Clock = std::chrono::steady_clock;
    RefCntAutoPtr<IFence> retire;
    FenceDesc fenceDesc;
    fenceDesc.Name = "Headless playback retirement";
    fenceDesc.Type = FENCE_TYPE_GENERAL;
    device->CreateFence(fenceDesc,&retire);
    ASSERT_NE(retire,nullptr);
    Uint64 serial = 0;
    // Both runs use the same PSO math and resources. The baseline calls
    // the shared pipeline directly, bypassing the native queue handoff.
    for (unsigned trial=0;trial<6;++trial) {
        std::printf("Playback trial %u\n",trial);
        const bool native = trial%2 != 0;
        auto start = Clock::now();
        auto initial = dg_renderer_submissions();
        double intervals[600]{};
        for (int i=0;i<660;++i) {
            if (i==60) {
                renderer.flushAndWait();
                initial = dg_renderer_submissions();
                start = Clock::now();
            }
            const auto before = Clock::now();
            const float opacity = opacityTrack.at(ArtifactCore::FramePosition(i%60));
            // Bound the whole renderer, including fallback work. The native
            // ring alone cannot limit Diligent's outstanding frames.
            if (serial>=4 && retire->GetCompletedValue()<serial-3)
                retire->Wait(serial-3);
            device->ReleaseStaleResources(false);
            const auto normal = ArtifactCore::BlendMode::Normal;
            ASSERT_TRUE(native ? renderer.blendLayers(&pipeline,a,b,c,normal,opacity)
                               : pipeline.blend(ctx,a,b,c,normal,opacity));
            // No swap chain calls Present here. Retire transient descriptors
            // at the same frame boundary for both paths.
            ctx->EnqueueSignal(retire,++serial);
            ctx->Flush();
            ctx->FinishFrame();
            if (i>=60) intervals[i-60] = std::chrono::duration<double,std::milli>(Clock::now()-before).count();
        }
        renderer.flushAndWait();
        const double elapsed = std::chrono::duration<double>(Clock::now()-start).count();
        const auto submitted = dg_renderer_submissions()-initial;
        std::sort(intervals,intervals+600);
        std::printf("1080p %s 600 frames %.3f ms %.1f fps submit_p95=%.4f ms native=%llu fallback=%llu\n",
                    native?"async":"baseline",elapsed*1000,600/elapsed,intervals[569],submitted,
                    native?600-submitted:0ull);
        if (native) EXPECT_GT(submitted,0ull);
        else EXPECT_EQ(submitted,0ull);
        std::fflush(stdout);
    }
    // Ensure the checked frame went through D even when the timed ring was full.
    const auto initial = dg_renderer_submissions();
    // Previous frame was .75. A different value on an odd subregion catches stale output.
    ASSERT_TRUE(renderer.blendLayers(&pipeline,a,b,c,ArtifactCore::BlendMode::Normal,.5f,
                                     {1,2,w-3,h-5}));
    EXPECT_EQ(dg_renderer_submissions(),initial+1);
    RefCntAutoPtr<ITexture> read;
    d.Usage = USAGE_STAGING;
    d.BindFlags = BIND_NONE;
    d.CPUAccessFlags = CPU_ACCESS_READ;
    device->CreateTexture(d,nullptr,&read);
    ASSERT_NE(read,nullptr);
    CopyTextureAttribs copy(images[2], RESOURCE_STATE_TRANSITION_MODE_TRANSITION,
                            read, RESOURCE_STATE_TRANSITION_MODE_TRANSITION);
    ctx->CopyTexture(copy);
    renderer.flushAndWait();
    MappedTextureSubresource mapped;
    ctx->MapTextureSubresource(read,0,0,MAP_READ,MAP_FLAG_DO_NOT_WAIT,nullptr,mapped);
    ASSERT_NE(mapped.pData,nullptr);
    unsigned errors = 0;
    for (unsigned y=0;y<h;++y) {
        const auto* row = reinterpret_cast<const Uint64*>(static_cast<const char*>(mapped.pData)+mapped.Stride*y);
        for (unsigned x=0;x<w;++x) {
            const bool inside = x>=1 && x<w-2 && y>=2 && y<h-3;
            errors += row[x] != (inside ? 0x34002c00b0003800ull : 0x36002e00b2003a00ull);
        }
    }
    ctx->UnmapTextureSubresource(read,0,0);
    EXPECT_EQ(errors,0u);

    // Wall-clock playback. Measure actual sampled timeline positions separately
    // from the unpaced throughput loop, without synthesizing catch-up frames.
    ArtifactCore::PlaybackClock timeline{ArtifactCore::FrameRate(60.f)};
    constexpr int duration=300;
    int last=-1, rendered=0;
    double costs[duration]{};
    const auto firstSubmission=dg_renderer_submissions();
    const auto begin=Clock::now();
    timeline.start();
    while (Clock::now()-begin<std::chrono::seconds(8)) {
        const auto frame=timeline.currentFrame();
        if (frame>=duration) break;
        if (frame==last) {
            std::this_thread::sleep_for(std::chrono::milliseconds(1));
            continue;
        }
        ASSERT_GT(frame,last);
        last=static_cast<int>(frame);
        const auto before=Clock::now();
        if (retire->GetCompletedValue()<serial-3) retire->Wait(serial-3);
        device->ReleaseStaleResources(false);
        const float alpha=opacityTrack.at(ArtifactCore::FramePosition(last%60));
        ASSERT_TRUE(renderer.blendLayers(&pipeline,a,b,c,ArtifactCore::BlendMode::Normal,alpha));
        ctx->EnqueueSignal(retire,++serial);
        ctx->Flush();
        ctx->FinishFrame();
        costs[rendered++]=std::chrono::duration<double,std::milli>(Clock::now()-before).count();
    }
    const auto endFrame=timeline.currentFrame();
    timeline.stop();
    renderer.flushAndWait();
    const auto seconds=std::chrono::duration<double>(Clock::now()-begin).count();
    ASSERT_GE(endFrame,duration);
    ASSERT_GT(rendered,0);
    std::sort(costs,costs+rendered);
    std::printf("PlaybackClock 60Hz %.3fs sampled=%d skipped=%d native=%llu cpu_p95=%.3fms max=%.3fms\n",
                seconds,rendered,duration-rendered,dg_renderer_submissions()-firstSubmission,
                costs[(rendered*95-1)/100],costs[rendered-1]);
}

TEST(OfflineRendererContractTest, AllNativeBlendModesMatchSharedPipeline)
{
    using namespace Diligent;
    constexpr unsigned w=17,h=9;
    ArtifactTest::HeadlessRenderer renderer;
    ASSERT_TRUE(renderer.initialize(w,h));
    auto device = renderer.device();
    auto ctx = renderer.immediateContext();
    ASSERT_EQ(device->GetDeviceInfo().Type, RENDER_DEVICE_TYPE_D3D12);
    auto gpu = std::make_shared<ArtifactCore::GpuContext>(device.RawPtr(),ctx.RawPtr());
    ArtifactCore::LayerBlendPipeline pipeline{ArtifactCore::SharedPtr<ArtifactCore::GpuContext>(gpu)};
    ASSERT_TRUE(pipeline.initialize());
    TextureDesc desc;
    desc.Name="Blend comparison";
    desc.Type=RESOURCE_DIM_TEX_2D;
    desc.Format=TEX_FORMAT_RGBA32_FLOAT;
    desc.Width=w;
    desc.Height=h;
    desc.BindFlags=BIND_SHADER_RESOURCE | BIND_UNORDERED_ACCESS | BIND_RENDER_TARGET;
    RefCntAutoPtr<ITexture> images[4], reads[2];
    const float colors[2][4]={{.25f,.75f,.5f,.625f},{.125f,.375f,.25f,.5f}};
    for(auto& t:images) {
        device->CreateTexture(desc,nullptr,&t);
        ASSERT_NE(t,nullptr);
    }
    desc.Usage=USAGE_STAGING;
    desc.BindFlags=BIND_NONE;
    desc.CPUAccessFlags=CPU_ACCESS_READ;
    for(unsigned i=0;i<2;++i) {
        auto* rtv=images[i]->GetDefaultView(TEXTURE_VIEW_RENDER_TARGET);
        ctx->SetRenderTargets(1,&rtv,nullptr,RESOURCE_STATE_TRANSITION_MODE_TRANSITION);
        ctx->ClearRenderTarget(rtv,colors[i],RESOURCE_STATE_TRANSITION_MODE_TRANSITION);
        device->CreateTexture(desc,nullptr,&reads[i]);
        ASSERT_NE(reads[i],nullptr);
    }
    ctx->SetRenderTargets(0,nullptr,nullptr,RESOURCE_STATE_TRANSITION_MODE_NONE);
    auto* a=images[0]->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* b=images[1]->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    for(unsigned i=0;i<34;++i) {
        SCOPED_TRACE(i);
        const auto mode=static_cast<ArtifactCore::BlendMode>(i);
        const auto initial=dg_renderer_submissions();
        ASSERT_TRUE(pipeline.blend(ctx,a,b,images[2]->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS),mode,.75f));
        ASSERT_TRUE(renderer.blendLayers(&pipeline,a,b,images[3]->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS),mode,.75f));
        ASSERT_EQ(dg_renderer_submissions(),initial+1);
        for(unsigned j=0;j<2;++j) {
            CopyTextureAttribs copy(images[j+2],RESOURCE_STATE_TRANSITION_MODE_TRANSITION,
                                    reads[j],RESOURCE_STATE_TRANSITION_MODE_TRANSITION);
            ctx->CopyTexture(copy);
        }
        renderer.flushAndWait();
        MappedTextureSubresource mapped[2];
        for(unsigned j=0;j<2;++j) {
            ctx->MapTextureSubresource(reads[j],0,0,MAP_READ,MAP_FLAG_DO_NOT_WAIT,nullptr,mapped[j]);
            ASSERT_NE(mapped[j].pData,nullptr);
        }
        unsigned mismatches=0;
        for(unsigned y=0;y<h;++y) {
            auto row=[&](unsigned j){
                return reinterpret_cast<const float*>(static_cast<const char*>(mapped[j].pData)+y*mapped[j].Stride);
            };
            for(unsigned x=0;x<w*4;++x)
                mismatches+=!(std::abs(row(0)[x]-row(1)[x])<=1.e-5f);
        }
        for(auto& t:reads)ctx->UnmapTextureSubresource(t,0,0);
        EXPECT_EQ(mismatches,0u);
        ctx->FinishFrame();
        device->ReleaseStaleResources(false);
    }
}
#endif

TEST(OfflineRendererContractTest, ClearProducesTransparentReadback)
{
    constexpr int width = 16;
    constexpr int height = 12;
    ArtifactTest::HeadlessRenderer renderer;
    renderer.initializeHeadless(width, height);
    if (!renderer.isInitialized()) {
        GTEST_SKIP() << "Diligent headless GPU is unavailable on this host";
    }

    renderer.setClearColor(ArtifactCore::FloatColor(0.0f, 0.0f, 0.0f, 0.0f));
    renderer.clear();
    renderer.flushAndWait();

    const auto image = renderer.readbackToImageF32();
    ASSERT_EQ(image.width(), width);
    ASSERT_EQ(image.height(), height);
    for (int y = 0; y < height; ++y) {
        for (int x = 0; x < width; ++x) {
            const auto pixel = image.getPixel(x, y);
            EXPECT_FLOAT_EQ(pixel.r(), 0.0f) << "pixel=" << x << "," << y;
            EXPECT_FLOAT_EQ(pixel.g(), 0.0f) << "pixel=" << x << "," << y;
            EXPECT_FLOAT_EQ(pixel.b(), 0.0f) << "pixel=" << x << "," << y;
            EXPECT_FLOAT_EQ(pixel.a(), 0.0f) << "pixel=" << x << "," << y;
        }
    }

    renderer.destroy();
}

TEST(OfflineRendererContractTest, HeadlessRenderProducesRequestedPixels)
{
    constexpr int width = 32;
    constexpr int height = 24;
    ArtifactTest::HeadlessRenderer renderer;
    renderer.initializeHeadless(width, height);
    if (!renderer.isInitialized()) {
        GTEST_SKIP() << "Diligent headless GPU is unavailable on this host";
    }

    renderer.setClearColor(ArtifactCore::FloatColor(0.0f, 0.0f, 0.0f, 0.0f));
    renderer.clear();
    renderer.drawSolidRect(8.0f, 6.0f, 16.0f, 12.0f,
                           ArtifactCore::FloatColor(0.9f, 0.1f, 0.05f, 1.0f));
    renderer.flushAndWait();

    const auto image = renderer.readbackToImageF32();
    ASSERT_EQ(image.width(), width);
    ASSERT_EQ(image.height(), height);

    int renderedPixelCount = 0;
    int minX = width;
    int minY = height;
    int maxX = -1;
    int maxY = -1;
    for (int y = 0; y < height; ++y) {
        for (int x = 0; x < width; ++x) {
            const auto pixel = image.getPixel(x, y);
            if (std::isfinite(pixel.r()) && std::isfinite(pixel.g()) &&
                std::isfinite(pixel.b()) && std::isfinite(pixel.a()) &&
                pixel.r() > 0.5f && pixel.r() > pixel.g() * 2.0f &&
                pixel.a() > 0.5f) {
                ++renderedPixelCount;
                minX = std::min(minX, x);
                minY = std::min(minY, y);
                maxX = std::max(maxX, x);
                maxY = std::max(maxY, y);
            }
        }
    }
    EXPECT_GE(renderedPixelCount, 140)
        << "offline render/readback should contain the submitted rectangle";
    EXPECT_LE(renderedPixelCount, 240)
        << "submitted rectangle should not cover most of the render target";
    EXPECT_NEAR(minX, 8, 1);
    EXPECT_NEAR(minY, 6, 1);
    EXPECT_NEAR(maxX, 23, 1);
    EXPECT_NEAR(maxY, 17, 1);

    renderer.destroy();
}
