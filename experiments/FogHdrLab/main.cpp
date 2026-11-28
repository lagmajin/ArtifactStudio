#include "FogCapturePass.hpp"
#include "ArtifactLocalFogShader.hpp"
#include "../../Artifact/include/Render/LocalFogConstants.hpp"
#include "../../Artifact/include/Render/HeightFogDeviceDepthPass.hpp"
#include "../../Artifact/include/Render/HeightFogPerspectiveCamera.hpp"

#include <EngineFactory.h>
#include <QByteArray>
#include <QColor>
#include <QGuiApplication>
#include <QMatrix4x4>
#include <QString>
#include <QVector3D>

#include <array>
#include <algorithm>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <memory>
#include <numbers>
#include <stdexcept>
#include <string>

import Artifact.Render.DiligentDeviceManager;
import Artifact.Render.IRenderer;
import Graphics.GPUcomputeContext;
import Graphics.MeshRenderer;
import Core.Light;
import Material.Material;
import Mesh;
import Memory.SharedPtr;

namespace {
using namespace Diligent;
namespace fs = std::filesystem;
constexpr Uint32 width = 256, height = 144;
constexpr std::size_t pixelCount = width * height;

template <std::size_t Channels>
RefCntAutoPtr<ITexture> input(IRenderDevice& device, const fs::path& path,
                             TEXTURE_FORMAT format)
{
    auto values = std::make_unique<std::array<float, pixelCount * Channels>>();
    std::ifstream file(path, std::ios::binary);
    if (!file.read(reinterpret_cast<char*>(values->data()), sizeof(*values)) ||
        file.peek() != std::char_traits<char>::eof())
        throw std::runtime_error("Unexpected input size: " + path.string());
    TextureDesc desc;
    desc.Type = RESOURCE_DIM_TEX_2D;
    desc.Width = width;
    desc.Height = height;
    desc.Format = format;
    desc.Usage = USAGE_IMMUTABLE;
    desc.BindFlags = BIND_SHADER_RESOURCE;
    TextureSubResData sub;
    sub.pData = values->data();
    sub.Stride = width * Channels * sizeof(float);
    TextureData data;
    data.pSubResources = &sub;
    data.NumSubresources = 1;
    RefCntAutoPtr<ITexture> texture;
    device.CreateTexture(desc, &data, &texture);
    return texture;
}

struct CandidateConstants {
    Uint32 w = width, h = height;
    float rayLimit = 120.f;
    float tanHalfFov = std::tan(29.f * std::numbers::pi_v<float> / 180.f);
    float cameraHeight = 4.f, groundHeight = 0.f, falloff = 0.08f, extinction;
    float rgb[3] = {0.46f, 0.59f, 0.72f};
    Uint32 premultiplied = 0;
};
struct LegacyConstants {
    Uint32 w = width, h = height;
    float nearPlane = 0.f, farPlane = 120.f;
    float density, falloff = 0.08f, ground = 0.f, start = 0.f;
    float rgb[3] = {0.46f, 0.59f, 0.72f};
    float pad0 = 0.f;
    float camera[3] = {0.f, 4.f, 0.f};
    float pad1 = 0.f;
};
static_assert(sizeof(CandidateConstants) == 48 && sizeof(LegacyConstants) == 64);


template <typename Constants>
RefCntAutoPtr<IBuffer> uploadConstants(IRenderDevice& device, const Constants& value)
{
    BufferDesc desc;
    desc.Size = sizeof(value);
    desc.Usage = USAGE_IMMUTABLE;
    desc.BindFlags = BIND_UNIFORM_BUFFER;
    BufferData data;
    data.pData = &value;
    data.DataSize = sizeof(value);
    RefCntAutoPtr<IBuffer> buffer;
    device.CreateBuffer(desc, &data, &buffer);
    return buffer;
}

void run(IRenderDevice& device, IDeviceContext& context,
         const fs::path& inputs, const fs::path& captures, const fs::path& root,
         float cameraHeight)
{
    auto color = input<4>(device, inputs / "source.rgba32f", TEX_FORMAT_RGBA32_FLOAT);
    auto depth = input<1>(device, inputs / "depth.r32f", TEX_FORMAT_R32_FLOAT);
    TextureDesc desc;
    desc.Type = RESOURCE_DIM_TEX_2D;
    desc.Width = width;
    desc.Height = height;
    desc.Format = TEX_FORMAT_RGBA32_FLOAT;
    desc.BindFlags = BIND_UNORDERED_ACCESS;
    RefCntAutoPtr<ITexture> output, staging;
    device.CreateTexture(desc, nullptr, &output);
    desc.Usage = USAGE_STAGING;
    desc.BindFlags = BIND_NONE;
    desc.CPUAccessFlags = CPU_ACCESS_READ;
    device.CreateTexture(desc, nullptr, &staging);
    if (!color || !depth || !output || !staging)
        throw std::runtime_error("Unable to allocate fog textures");
    auto* colorView = color->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    auto* depthView = depth->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    if (!colorView || !depthView)
        throw std::runtime_error("Missing texture SRV");

    fs::create_directories(captures);
    auto pixels = std::make_unique<std::array<std::byte, pixelCount * 16>>();
    const auto writeCapture = [&](const char* name) {
        std::ofstream file(captures / name, std::ios::binary);
        if (!file.write(reinterpret_cast<const char*>(pixels->data()), pixels->size()))
            throw std::runtime_error(std::string("Write failed: ") + name);
    };
    const auto capture = [&](const fs::path& shaderPath, const char* constantName,
                             const char* outputName, const auto& values, const char* name,
                             ITextureView* lightDepth = nullptr,
                             std::span<double> gpuMilliseconds = {},
                             const char* embeddedSource = nullptr) {
        RefCntAutoPtr<IShaderSourceInputStreamFactory> factory;
        const auto shaderDirectory = shaderPath.parent_path().string();
        const auto shaderFile = shaderPath.filename().string();
        if (!embeddedSource)
            device.GetEngineFactory()->CreateDefaultShaderSourceStreamFactory(
                shaderDirectory.c_str(), &factory);
        ShaderCreateInfo shader;
        shader.Desc.ShaderType = SHADER_TYPE_COMPUTE;
        shader.Desc.Name = name;
        shader.SourceLanguage = SHADER_SOURCE_LANGUAGE_HLSL;
        shader.ShaderCompiler = SHADER_COMPILER_DXC;
        shader.EntryPoint = "main";
        shader.Source = embeddedSource;
        shader.FilePath = embeddedSource ? nullptr : shaderFile.c_str();
        shader.pShaderSourceStreamFactory = factory;
        auto constants = uploadConstants(device, values);
        if ((!embeddedSource && !factory) || !constants ||
            !FogHdrLab::capturePass(device, context, shader, constantName, outputName,
                                    *constants, *colorView, *depthView, *output, *staging, *pixels,
                                    lightDepth, gpuMilliseconds))
            throw std::runtime_error(std::string("Capture failed: ") + name);
        writeCapture(name);
    };

    const auto candidate = root / "experiments/FogHdrLab/heightFogAnalyticCS.hlsl";
    const auto legacy = root / "Artifact/shaders/heightFogCS.hlsl";
    capture(candidate, "FogFixtureConstants", "outputTexture",
            CandidateConstants{.cameraHeight = cameraHeight, .extinction = 0.f}, "zero.rgba32f");
    capture(candidate, "FogFixtureConstants", "outputTexture",
            CandidateConstants{.cameraHeight = cameraHeight,
                               .extinction = 0.008f * 0.7f}, "analytic.rgba32f");
    capture(legacy, "HeightFogConstants", "output",
            LegacyConstants{.density = 0.008f, .camera = {0.f, cameraHeight, 0.f}}, "legacy.rgba32f");

    // Optional paired fixtures share depth and differ only in RGB encoding.
    if (fs::exists(inputs / "straight.rgba32f") || fs::exists(inputs / "premultiplied.rgba32f")) {
        const auto captureAlpha = [&](const char* source, const char* destination, Uint32 premultiplied) {
            auto texture = input<4>(device, inputs / source, TEX_FORMAT_RGBA32_FLOAT);
            colorView = texture ? texture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE) : nullptr;
            if (!colorView)
                throw std::runtime_error("Missing alpha fixture SRV");
            capture(candidate, "FogFixtureConstants", "outputTexture",
                    CandidateConstants{.cameraHeight = cameraHeight, .extinction = 0.008f * 0.7f,
                                       .premultiplied = premultiplied}, destination);
        };
        captureAlpha("straight.rgba32f", "straight.rgba32f", 0);
        captureAlpha("premultiplied.rgba32f", "premultiplied.rgba32f", 1);
    }

    TextureDesc deviceDepthDesc;
    deviceDepthDesc.Type = RESOURCE_DIM_TEX_2D;
    deviceDepthDesc.Width = width;
    deviceDepthDesc.Height = height;
    deviceDepthDesc.Format = TEX_FORMAT_D32_FLOAT;
    deviceDepthDesc.BindFlags = BIND_DEPTH_STENCIL | BIND_SHADER_RESOURCE;
    RefCntAutoPtr<ITexture> deviceDepth;
    device.CreateTexture(deviceDepthDesc, nullptr, &deviceDepth);
    if (!deviceDepth)
        throw std::runtime_error("Unable to allocate device depth");
    TextureViewDesc srvDesc{"Fog device-depth SRV", TEXTURE_VIEW_SHADER_RESOURCE,
                            RESOURCE_DIM_TEX_2D, TEX_FORMAT_R32_FLOAT};
    RefCntAutoPtr<ITextureView> deviceDepthSrv;
    deviceDepth->CreateView(srvDesc, &deviceDepthSrv);
    auto* dsv = deviceDepth->GetDefaultView(TEXTURE_VIEW_DEPTH_STENCIL);
    if (!dsv || !deviceDepthSrv)
        throw std::runtime_error("Missing device-depth views");
    colorView = color->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    depthView = deviceDepthSrv.RawPtr();
    constexpr float nearPlane = 0.1f, farPlane = 120.f;
    constexpr float a = farPlane / (farPlane - nearPlane);
    constexpr float b = -nearPlane * a;
    const float tanHalfFov = std::tan(29.f * std::numbers::pi_v<float> / 180.f);
    const auto& ndc = device.GetDeviceInfo().NDC;
    if (ndc.ZtoDepthScale == 0.f || ndc.YtoVScale == 0.f)
        throw std::runtime_error("Missing device clip-space conversion");
    const Artifact::HeightFogDeviceDepthConstants params{
        {tanHalfFov * width / height, 0, 0, 0, 0, tanHalfFov, 0, 0,
         0, cameraHeight / b, 0, 1 / b, 0, -cameraHeight * a / b, 1, -a / b},
        {0, cameraHeight, 0}, 0.008f * 0.7f, {0.46f, 0.59f, 0.72f}, 0.08f,
        width, height, 0.f, 1.f, 1.f / ndc.ZtoDepthScale,
        -ndc.GetZtoDepthBias() / ndc.ZtoDepthScale, 0, 1.f / ndc.YtoVScale};
    Artifact::HeightFogDeviceDepthPass deviceDepthPass;
    auto* fogOutput = output->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS);
    if (!fogOutput || !deviceDepthPass.initialize(device))
        throw std::runtime_error("Unable to initialize device-depth fog");
    const auto captureDeviceDepth = [&](const auto& values, const char* filename) {
        if (!deviceDepthPass.dispatch(context, *colorView, *depthView, *fogOutput, values) ||
            !FogHdrLab::readback(context, *output, *staging, *pixels))
            throw std::runtime_error(std::string("Capture failed: ") + filename);
        writeCapture(filename);
    };
    const auto captureDepth = [&](float value, const char* filename) {
        context.ClearDepthStencil(dsv, CLEAR_DEPTH_FLAG, value, 0,
                                  RESOURCE_STATE_TRANSITION_MODE_TRANSITION);
        captureDeviceDepth(params, filename);
    };
    captureDepth(1.f, "device-depth-clear.rgba32f");
    captureDepth(a + b / 12.f, "device-depth-plane.rgba32f");

    // Match the perspective matrix and Y flip of ArtifactCameraLayer.
    QMatrix4x4 projection;
    projection.perspective(58.f, float(width) / height, nearPlane, farPlane);
    projection(1, 1) = -projection(1, 1);
    QMatrix4x4 view;
    view.lookAt(QVector3D(0, cameraHeight, 0), QVector3D(0, cameraHeight, -1),
                QVector3D(0, 1, 0));
    const QMatrix4x4 viewProjection = projection * view;
    auto rasterParams = params;
    if (!Artifact::setHeightFogPerspectiveCamera(rasterParams, view, projection, ndc))
        throw std::runtime_error("Invalid raster fixture camera");
    struct RasterConstants {
        float viewProjection[16];
        float cameraHeight, halfWidth, halfHeight, pad;
    };
    RasterConstants rasterValues{{}, cameraHeight, 12 * tanHalfFov * width / height,
                                 12 * tanHalfFov, 0};
    std::memcpy(rasterValues.viewProjection, viewProjection.constData(),
                sizeof(rasterValues.viewProjection));
    auto rasterConstants = uploadConstants(device, rasterValues);

    // Rasterize the left half, leaving an exact clear-depth boundary at x=128.
    ShaderCreateInfo vertexInfo;
    vertexInfo.Desc.Name = "Fog depth fixture VS";
    vertexInfo.Desc.ShaderType = SHADER_TYPE_VERTEX;
    vertexInfo.SourceLanguage = SHADER_SOURCE_LANGUAGE_HLSL;
    vertexInfo.ShaderCompiler = SHADER_COMPILER_DXC;
    vertexInfo.EntryPoint = "main";
    vertexInfo.Source = R"hlsl(
cbuffer RasterCamera : register(b0)
{
    column_major float4x4 viewProjection;
    float cameraHeight;
    float halfWidth;
    float halfHeight;
    float pad;
};
float4 main(uint id : SV_VertexID) : SV_Position
{
    const float2 positions[6] = {
        float2(-1, -1), float2(-1, 1), float2(0, 1),
        float2(-1, -1), float2(0, 1), float2(0, -1)
    };
    const float2 p = positions[id];
    return mul(viewProjection, float4(p.x * halfWidth, cameraHeight + p.y * halfHeight, -12, 1));
})hlsl";
    RefCntAutoPtr<IShader> vertex;
    device.CreateShader(vertexInfo, &vertex);
    if (!vertex)
        throw std::runtime_error("Unable to compile the depth fixture vertex shader");
    GraphicsPipelineStateCreateInfo rasterInfo;
    rasterInfo.PSODesc.Name = "Fog depth fixture";
    rasterInfo.PSODesc.PipelineType = PIPELINE_TYPE_GRAPHICS;
    rasterInfo.pVS = vertex;
    auto& graphics = rasterInfo.GraphicsPipeline;
    graphics.NumRenderTargets = 0;
    graphics.DSVFormat = TEX_FORMAT_D32_FLOAT;
    graphics.PrimitiveTopology = PRIMITIVE_TOPOLOGY_TRIANGLE_LIST;
    graphics.RasterizerDesc.CullMode = CULL_MODE_NONE;
    graphics.DepthStencilDesc.DepthEnable = true;
    graphics.DepthStencilDesc.DepthWriteEnable = true;
    graphics.DepthStencilDesc.DepthFunc = COMPARISON_FUNC_LESS;
    RefCntAutoPtr<IPipelineState> rasterPipeline;
    device.CreateGraphicsPipelineState(rasterInfo, &rasterPipeline);
    if (!rasterPipeline || !rasterConstants)
        throw std::runtime_error("Unable to create the depth fixture pipeline");
    auto* cameraVariable = rasterPipeline->GetStaticVariableByName(SHADER_TYPE_VERTEX, "RasterCamera");
    if (!cameraVariable)
        throw std::runtime_error("Missing raster camera binding");
    cameraVariable->Set(rasterConstants);
    RefCntAutoPtr<IShaderResourceBinding> rasterBinding;
    rasterPipeline->CreateShaderResourceBinding(&rasterBinding, true);
    if (!rasterBinding)
        throw std::runtime_error("Unable to create raster binding");
    context.ClearDepthStencil(dsv, CLEAR_DEPTH_FLAG, 1.f, 0,
                              RESOURCE_STATE_TRANSITION_MODE_TRANSITION);
    context.SetRenderTargets(0, nullptr, dsv, RESOURCE_STATE_TRANSITION_MODE_TRANSITION);
    const Viewport viewport{width, height};
    context.SetViewports(1, &viewport, width, height);
    context.SetPipelineState(rasterPipeline);
    context.CommitShaderResources(rasterBinding, RESOURCE_STATE_TRANSITION_MODE_TRANSITION);
    context.Draw(DrawAttribs{6, DRAW_FLAG_VERIFY_ALL});
    context.SetRenderTargets(0, nullptr, nullptr, RESOURCE_STATE_TRANSITION_MODE_NONE);
    captureDeviceDepth(rasterParams, "device-depth-raster.rgba32f");
    auto denseParams = rasterParams;
    denseParams.extinction *= 50.f;
    captureDeviceDepth(denseParams, "dense-geometry-only.rgba32f");
    denseParams.backgroundDistance = 120.f;
    captureDeviceDepth(denseParams, "dense-with-background.rgba32f");

    if (cameraHeight == 4.f) {
        depthView = depth->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
        // Rasterize the shutter into the top half of a light-space DSV.
        constexpr Uint32 shadowSize = 64;
        TextureDesc lightDepthDesc;
        lightDepthDesc.Type = RESOURCE_DIM_TEX_2D;
        lightDepthDesc.Width = shadowSize;
        lightDepthDesc.Height = shadowSize;
        lightDepthDesc.Format = TEX_FORMAT_D32_FLOAT;
        lightDepthDesc.BindFlags = BIND_DEPTH_STENCIL | BIND_SHADER_RESOURCE;
        RefCntAutoPtr<ITexture> lightDepth;
        device.CreateTexture(lightDepthDesc, nullptr, &lightDepth);
        if (!lightDepth)
            throw std::runtime_error("Unable to create the light-depth fixture");
        auto* lightDsv = lightDepth->GetDefaultView(TEXTURE_VIEW_DEPTH_STENCIL);
        TextureViewDesc lightSrvDesc{"Fog light-depth SRV", TEXTURE_VIEW_SHADER_RESOURCE,
                                     RESOURCE_DIM_TEX_2D, TEX_FORMAT_R32_FLOAT};
        RefCntAutoPtr<ITextureView> lightDepthView;
        lightDepth->CreateView(lightSrvDesc, &lightDepthView);
        if (!lightDsv || !lightDepthView)
            throw std::runtime_error("Missing light-depth views");

        ShaderCreateInfo shutterInfo;
        shutterInfo.Desc.Name = "Local fog shutter";
        shutterInfo.Desc.ShaderType = SHADER_TYPE_VERTEX;
        shutterInfo.SourceLanguage = SHADER_SOURCE_LANGUAGE_HLSL;
        shutterInfo.ShaderCompiler = SHADER_COMPILER_DXC;
        shutterInfo.EntryPoint = "main";
        shutterInfo.Source = R"hlsl(
float4 main(uint id : SV_VertexID) : SV_Position
{
    const float2 p[6] = {float2(-1,0), float2(1,0), float2(1,1),
                         float2(-1,0), float2(1,1), float2(-1,1)};
    return float4(p[id], 24.0 / 120.0, 1);
})hlsl";
        RefCntAutoPtr<IShader> shutter;
        device.CreateShader(shutterInfo, &shutter);
        if (!shutter)
            throw std::runtime_error("Unable to compile the fog shutter");
        GraphicsPipelineStateCreateInfo shutterPipelineInfo;
        shutterPipelineInfo.PSODesc.Name = "Local fog light depth";
        shutterPipelineInfo.PSODesc.PipelineType = PIPELINE_TYPE_GRAPHICS;
        shutterPipelineInfo.pVS = shutter;
        auto& shutterGraphics = shutterPipelineInfo.GraphicsPipeline;
        shutterGraphics.NumRenderTargets = 0;
        shutterGraphics.DSVFormat = TEX_FORMAT_D32_FLOAT;
        shutterGraphics.PrimitiveTopology = PRIMITIVE_TOPOLOGY_TRIANGLE_LIST;
        shutterGraphics.RasterizerDesc.CullMode = CULL_MODE_NONE;
        shutterGraphics.DepthStencilDesc.DepthEnable = true;
        shutterGraphics.DepthStencilDesc.DepthWriteEnable = true;
        shutterGraphics.DepthStencilDesc.DepthFunc = COMPARISON_FUNC_LESS;
        RefCntAutoPtr<IPipelineState> shutterPipeline;
        device.CreateGraphicsPipelineState(shutterPipelineInfo, &shutterPipeline);
        if (!shutterPipeline)
            throw std::runtime_error("Unable to create the fog shutter pipeline");
        context.ClearDepthStencil(lightDsv, CLEAR_DEPTH_FLAG, 1.f, 0,
                                  RESOURCE_STATE_TRANSITION_MODE_TRANSITION);
        context.SetRenderTargets(0, nullptr, lightDsv, RESOURCE_STATE_TRANSITION_MODE_TRANSITION);
        const Viewport shadowViewport{shadowSize, shadowSize};
        context.SetViewports(1, &shadowViewport, shadowSize, shadowSize);
        context.SetPipelineState(shutterPipeline);
        context.Draw(DrawAttribs{6, DRAW_FLAG_VERIFY_ALL});
        context.SetRenderTargets(0, nullptr, nullptr, RESOURCE_STATE_TRANSITION_MODE_NONE);
        using Artifact::LocalFogConstants;
        const auto fixtureConstants = [](Uint32 mode, float time) {
            return LocalFogConstants{
                .w = width, .h = height, .mode = mode, .time = time,
                .worldToLightClip = {
                .5f, 0, 0, 0, 0, 1, 0, 0, -.02f, .07f, 1.f / 120.f, 0,
                (15.f + .04f * 12.f) / 2.f, -3.f - .07f * 12.f, 0, 1},
                .lightClipToTexture = {.5f, -.5f, 1.f, 0.f},
                .sampleCount = 128,
                .cameraPosition = {0.f, 4.f, 0.f},
                .volumeLow = {-18.f, -1.f, 12.f},
                .extinctionAtFullDensity = 0.12f,
                .volumeHigh = {18.f, 4.f, 52.f},
                .windSpeed = 5.f,
                .fogTint = {0.46f, 0.59f, 0.72f},
                .rayLimit = 120.f,
                .beamTint = {3.f, 2.3f, 1.5f},
                .tanHalfFov = std::tan(29.f * std::numbers::pi_v<float> / 180.f),
                .beamShape = {-15.f, 0.04f, 3.f, -0.07f},
            };
        };
        const auto captureLocal = [&](const LocalFogConstants& values, const char* name,
                                      ITextureView* lightMap, std::span<double> timing = {}) {
            capture({}, "LocalFogConstants", "outputTexture", values, name, lightMap,
                    timing, Artifact::localFogShader);
        };
        captureLocal(
                fixtureConstants(0, 0.f), "local.rgba32f", lightDepthView);
        captureLocal(
                fixtureConstants(1, 0.f), "wind-0.rgba32f", lightDepthView);
        captureLocal(
                fixtureConstants(1, 0.75f), "wind-075.rgba32f", lightDepthView);
        captureLocal(
                fixtureConstants(2, 0.75f), "beam-075.rgba32f", lightDepthView);
        captureLocal(
                fixtureConstants(3, 0.75f), "shadow-075.rgba32f", lightDepthView);
        for (Uint32 samples : {128u, 256u}) {
            auto values = fixtureConstants(3, 0.75f);
            values.sampleCount = samples;
            for (int frame = 0; frame < 3; ++frame) {
                values.time = float(frame) * 0.25f;
                const auto frameName = "shadow-" + std::to_string(samples) +
                    "-frame-" + std::to_string(frame) + ".rgba32f";
                captureLocal(values,
                        frameName.c_str(), lightDepthView);
            }
            values.time = 0.75f;
            std::array<double, 21> milliseconds{};
            const auto name = "timed-shadow-" + std::to_string(samples) + ".rgba32f";
            captureLocal(
                    values, name.c_str(), lightDepthView, milliseconds);
            std::sort(milliseconds.begin(), milliseconds.end());
            std::cout << "Fog " << samples << " samples: median " << milliseconds[10]
                      << " ms, P95 " << milliseconds[19] << " ms\n";
        }
        for (Uint32 frame = 0; frame < 4; ++frame) {
            // The top-half shutter covers 20, 24, 28, then 32 rows.
            const Viewport movingViewport{shadowSize, 40u + 8u * frame};
            context.ClearDepthStencil(lightDsv, CLEAR_DEPTH_FLAG, 1.f, 0,
                                      RESOURCE_STATE_TRANSITION_MODE_TRANSITION);
            context.SetRenderTargets(0, nullptr, lightDsv, RESOURCE_STATE_TRANSITION_MODE_TRANSITION);
            context.SetViewports(1, &movingViewport, shadowSize, shadowSize);
            context.SetPipelineState(shutterPipeline);
            context.Draw(DrawAttribs{6, DRAW_FLAG_VERIFY_ALL});
            context.SetRenderTargets(0, nullptr, nullptr, RESOURCE_STATE_TRANSITION_MODE_NONE);
            auto values = fixtureConstants(3, 0.75f);
            values.sampleCount = 256;
            const auto name = "moving-shadow-" + std::to_string(frame) + ".rgba32f";
            captureLocal(values,
                    name.c_str(), lightDepthView);
        }

        // Ask the application renderer to build a map from an authored caster.
        Artifact::ArtifactIRenderer shadowRenderer{RefCntAutoPtr<IRenderDevice>(&device),
                                                    RefCntAutoPtr<IDeviceContext>(&context), nullptr};
        shadowRenderer.setViewportSize(float(shadowSize), float(shadowSize));
        shadowRenderer.setCanvasSize(float(shadowSize), float(shadowSize));
        TextureDesc casterTargetDesc = lightDepthDesc;
        casterTargetDesc.Format = TEX_FORMAT_RGBA32_FLOAT;
        casterTargetDesc.BindFlags = BIND_RENDER_TARGET;
        RefCntAutoPtr<ITexture> casterTarget;
        device.CreateTexture(casterTargetDesc, nullptr, &casterTarget);
        if (!casterTarget)
            throw std::runtime_error("Unable to allocate the caster color target");
        shadowRenderer.setOverrideRTV(casterTarget->GetDefaultView(TEXTURE_VIEW_RENDER_TARGET));
        shadowRenderer.setOverrideDSV(lightDsv);
        ArtifactCore::Light sun(ArtifactCore::LightType::Directional);
        sun.setCastsShadows(true);
        shadowRenderer.setSceneLights({sun});
        auto shadowValues = fixtureConstants(3, 0.75f);
        QMatrix4x4 lightProjection;
        for (int row = 0; row < 4; ++row)
            for (int col = 0; col < 4; ++col)
                lightProjection(row, col) = shadowValues.worldToLightClip[col * 4 + row];
        shadowRenderer.beginShadowMapFrame(lightProjection, &sun);
        QMatrix4x4 actualLightProjection;
        if (shadowRenderer.currentShadowMap(actualLightProjection))
            throw std::runtime_error("Shadow map exposed before rendering");
        auto caster = ArtifactCore::makeShared<ArtifactCore::Mesh>();
        caster->setVertexCount(4);
        auto positions = caster->vertexAttributes().add<QVector3D>("position");
        constexpr float centerX = -15.f + 0.04f * 12.f, centerY = 3.f - 0.07f * 12.f;
        (*positions)[0] = QVector3D(centerX - 2, centerY, 24);
        (*positions)[1] = QVector3D(centerX + 2, centerY, 24);
        (*positions)[2] = QVector3D(centerX + 2, centerY + 1, 24);
        (*positions)[3] = QVector3D(centerX - 2, centerY + 1, 24);
        // The mesh shadow pipeline uses clockwise front faces.
        caster->addPolygon({0, 2, 1});
        caster->addPolygon({0, 3, 2});
        ArtifactCore::Material material;
        material.setAlphaMode(ArtifactCore::MaterialAlphaMode::Opaque);
        shadowRenderer.drawMesh(QStringLiteral("FogHdrLab/shutter"), *caster, material, QMatrix4x4());
        shadowRenderer.renderShadowMapFrame();
        auto* renderedShadow = shadowRenderer.currentShadowMap(actualLightProjection);
        if (!renderedShadow || actualLightProjection != lightProjection)
            throw std::runtime_error("Renderer did not provide a matching shadow map");
        std::memcpy(shadowValues.worldToLightClip, actualLightProjection.constData(),
                    sizeof(shadowValues.worldToLightClip));
        shadowRenderer.unbindColorTargetsForCompute();
        captureLocal(shadowValues,
                "renderer-shadow-075.rgba32f", renderedShadow);

        // Re-express the camera fixture in the beam's coordinate system.
        // Reversing X puts the beam on the clear-depth half.
        QMatrix4x4 toBeam;
        toBeam(0, 0) = -1.f;
        toBeam(1, 1) = -1.f;
        toBeam(2, 2) = -1.f;
        toBeam(1, 3) = 8.f;
        bool invertible = false;
        const auto cameraInverse = viewProjection.inverted(&invertible);
        if (!invertible)
            throw std::runtime_error("Invalid camera for the beam fixture");
        const auto beamInverse = toBeam * cameraInverse;
        std::memcpy(shadowValues.inverseViewProjection, beamInverse.constData(),
                    sizeof(shadowValues.inverseViewProjection));
        shadowValues.cameraDepthToClip[0] = rasterParams.vToClipScale;
        shadowValues.cameraDepthToClip[1] = rasterParams.scale;
        shadowValues.cameraDepthToClip[2] = rasterParams.bias;
        shadowValues.cameraDepthToClip[3] = rasterParams.clearDepth;
        shadowValues.useDeviceDepth = 1;
        depthView = deviceDepthSrv.RawPtr();
        captureLocal(shadowValues,
                "device-depth-shadow.rgba32f", renderedShadow);
        auto* localOutput = output->GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS);
        if (!localOutput ||
            !shadowRenderer.prepareLocalFog() ||
            !shadowRenderer.applyLocalFog(colorView, depthView, localOutput,
                                           renderedShadow, shadowValues) ||
            !FogHdrLab::readback(context, *output, *staging, *pixels))
            throw std::runtime_error("Unable to capture the shared local fog pass");
        writeCapture("shared-local-pass-shadow.rgba32f");
        shadowValues.mode = 2;
        captureLocal(shadowValues,
                "device-depth-beam.rgba32f", renderedShadow);
        shadowValues.mode = 1;
        captureLocal(shadowValues,
                "scene-light-off.rgba32f", renderedShadow);
        shadowValues.mode = 4;
        captureLocal(shadowValues,
                "scene-light-shadowed.rgba32f", renderedShadow);
        context.ClearDepthStencil(lightDsv, CLEAR_DEPTH_FLAG, 1.f, 0,
                                  RESOURCE_STATE_TRANSITION_MODE_TRANSITION);
        captureLocal(shadowValues,
                "scene-light-clear.rgba32f", lightDepthView);
        // Keep the camera and medium fixed, but move the test light frustum
        // entirely away from the fog volume.
        auto outsideLightValues = shadowValues;
        outsideLightValues.worldToLightClip[12] += 100.f;
        captureLocal(outsideLightValues,
                "scene-light-outside.rgba32f", lightDepthView);
        outsideLightValues.windSpeed = 0.f;
        captureLocal(outsideLightValues,
                "scene-light-still-outside.rgba32f", lightDepthView);
        outsideLightValues.mode = 0;
        captureLocal(outsideLightValues,
                "scene-light-still-off.rgba32f", lightDepthView);
        shadowRenderer.beginShadowMapFrame(lightProjection, nullptr);
        if (shadowRenderer.currentShadowMap(actualLightProjection))
            throw std::runtime_error("Previous shadow map was exposed in a new frame");
        shadowRenderer.destroy();
        auto deviceValues = fixtureConstants(0, 0.f);
        if (!Artifact::setLocalFogPerspectiveCamera(deviceValues, view, projection, ndc,
                                                       rasterParams.clearDepth))
            throw std::runtime_error("Invalid local fog camera");
        deviceValues.volumeLow[2] = -52.f;
        deviceValues.volumeHigh[2] = -4.f;
        deviceValues.volumeHigh[1] = 8.f;
        depthView = deviceDepthSrv.RawPtr();
        captureLocal(
                deviceValues, "local-device-depth.rgba32f", lightDepthView);
        if (fs::exists(inputs / "premultiplied.rgba32f")) {
            auto alphaFixture = input<4>(device, inputs / "premultiplied.rgba32f",
                                         TEX_FORMAT_RGBA32_FLOAT);
            auto* alphaView = alphaFixture
                ? alphaFixture->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE) : nullptr;
            if (!alphaView)
                throw std::runtime_error("Missing premultiplied local fog fixture");
            auto* originalColor = colorView;
            colorView = alphaView;
            deviceValues.premultiplied = 1;
            captureLocal(deviceValues, "local-premultiplied-rgba.rgba32f", lightDepthView);
            deviceValues.outputStraightRgba = 1;
            captureLocal(deviceValues, "local-straight-bgra.rgba32f", lightDepthView);
            colorView = originalColor;
        }
    }

    // Exercise the production mesh shader with a linear float color target.
    TextureDesc meshColorDesc;
    meshColorDesc.Type = RESOURCE_DIM_TEX_2D;
    meshColorDesc.Width = width;
    meshColorDesc.Height = height;
    meshColorDesc.Format = TEX_FORMAT_RGBA32_FLOAT;
    meshColorDesc.BindFlags = BIND_RENDER_TARGET | BIND_SHADER_RESOURCE;
    RefCntAutoPtr<ITexture> meshColor;
    device.CreateTexture(meshColorDesc, nullptr, &meshColor);
    if (!meshColor)
        throw std::runtime_error("Unable to create HDR mesh color target");
    auto* meshRtv = meshColor->GetDefaultView(TEXTURE_VIEW_RENDER_TARGET);
    colorView = meshColor->GetDefaultView(TEXTURE_VIEW_SHADER_RESOURCE);
    if (!meshRtv || !colorView)
        throw std::runtime_error("Missing HDR mesh color views");
    ArtifactCore::GpuContext gpuContext(&device, &context);
    ArtifactCore::MeshRenderer mesh(gpuContext);
    mesh.setRenderTargetFormat(TEX_FORMAT_RGBA32_FLOAT);
    mesh.initialize(1, 3, 3);
    const float vertices[]{-6, cameraHeight - 4, -12, 6, cameraHeight - 4, -12,
                            0, cameraHeight + 4, -12};
    const float normals[]{0, 0, 1, 0, 0, 1, 0, 0, 1};
    const float uv[]{0, 0, 1, 0, 0.5f, 1};
    const std::uint32_t indices[]{0, 1, 2};
    mesh.updateMeshGeometry(vertices, normals, uv, indices);
    mesh.setViewMatrix(view.constData());
    mesh.setProjectionMatrix(projection.constData());
    mesh.setEmissionColor(QColor(Qt::white), 4.f);
    ArtifactCore::InstanceData instance{};
    for (int index : {0, 5, 10, 15}) {
        instance.transform[index] = 1.f;
        instance.previousTransform[index] = 1.f;
    }
    for (float& channel : instance.color)
        channel = 1.f;
    instance.weight = 1.f;
    mesh.updateInstanceData(&instance, 1);
    const float clearColor[4]{0, 0, 0, 0};
    context.SetRenderTargets(1, &meshRtv, dsv, RESOURCE_STATE_TRANSITION_MODE_TRANSITION);
    context.ClearRenderTarget(meshRtv, clearColor, RESOURCE_STATE_TRANSITION_MODE_TRANSITION);
    context.ClearDepthStencil(dsv, CLEAR_DEPTH_FLAG, 1.f, 0,
                              RESOURCE_STATE_TRANSITION_MODE_TRANSITION);
    context.SetViewports(1, &viewport, width, height);
    mesh.prepare(&context);
    mesh.draw(&context, 1);
    context.SetRenderTargets(0, nullptr, nullptr, RESOURCE_STATE_TRANSITION_MODE_NONE);
    if (!FogHdrLab::readback(context, *meshColor, *staging, *pixels))
        throw std::runtime_error("Unable to read HDR mesh color");
    writeCapture("mesh-unfogged.rgba32f");
    captureDeviceDepth(rasterParams, "mesh-fogged.rgba32f");
    Artifact::ArtifactIRenderer renderer{RefCntAutoPtr<IRenderDevice>(&device),
                                         RefCntAutoPtr<IDeviceContext>(&context), nullptr};
    if (renderer.device().RawPtr() != &device ||
        renderer.immediateContext().RawPtr() != &context || !renderer.prepareHeightFog())
        throw std::runtime_error("Unable to prepare the shared offscreen renderer for fog");
    const bool applied = renderer.applyHeightFog(
        colorView, depthView, fogOutput, view, projection,
        QVector3D(0.46f, 0.59f, 0.72f), 0.008f * 0.7f, 0.08f, 0.f, 1.f, false);
    if (!applied || !FogHdrLab::readback(context, *output, *staging, *pixels))
        throw std::runtime_error("Unable to capture the renderer fog output");
    writeCapture("renderer-mesh-fogged.rgba32f");
    renderer.destroy();
}
} // namespace

int main(int argc, char** argv)
{
    qputenv("QT_QPA_PLATFORM", QByteArrayLiteral("offscreen"));
    QGuiApplication app(argc, argv);
    if (argc != 4 && argc != 5) {
        std::cerr << "Usage: ArtifactFogHdrLab <repo-root> <input-dir> <capture-dir> [camera-height]\n";
        return 2;
    }
    Diligent::RefCntAutoPtr<Diligent::IRenderDevice> device;
    Diligent::RefCntAutoPtr<Diligent::IDeviceContext> context;
    if (!Artifact::acquireSharedRenderDeviceForCurrentBackend(device, context)) {
        std::cerr << "Unable to initialize the offscreen GPU device\n";
        return 1;
    }
    int result = 0;
    try {
        std::size_t consumed = 0;
        const std::string heightArg = argc == 5 ? argv[4] : "4";
        const float cameraHeight = std::stof(heightArg, &consumed);
        if (consumed != heightArg.size() || !std::isfinite(cameraHeight))
            throw std::runtime_error("Invalid camera height");
        run(*device, *context, argv[2], argv[3], argv[1], cameraHeight);
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        result = 1;
    }
    context.Release();
    device.Release();
    Artifact::releaseSharedRenderDevice();
    return result;
}
