#pragma once

#include <cstddef>
#include <cstring>
#include <span>
#include <Query.h>

#include <Buffer.h>
#include <DeviceContext.h>
#include <PipelineState.h>
#include <RenderDevice.h>
#include <Shader.h>
#include <ShaderResourceBinding.h>
#include <ShaderResourceVariable.h>
#include <Texture.h>
#include <TextureView.h>
#include <DiligentCore/Common/interface/RefCntAutoPtr.hpp>

namespace FogHdrLab {

// The caller creates the textures once and supplies tightly packed output storage.
inline bool readback(Diligent::IDeviceContext& context, Diligent::ITexture& output,
                     Diligent::ITexture& staging, std::span<std::byte> pixels)
{
    using namespace Diligent;
    const auto& desc = output.GetDesc();
    const auto& stagingDesc = staging.GetDesc();
    constexpr std::size_t rgba32fPixelBytes = 16;
    const std::size_t rowBytes = desc.Width * rgba32fPixelBytes;
    if (desc.Format != TEX_FORMAT_RGBA32_FLOAT || stagingDesc.Format != desc.Format ||
        stagingDesc.Width != desc.Width || stagingDesc.Height != desc.Height ||
        pixels.size() != rowBytes * desc.Height)
        return false;

    CopyTextureAttribs copy(&output, RESOURCE_STATE_TRANSITION_MODE_TRANSITION,
                            &staging, RESOURCE_STATE_TRANSITION_MODE_TRANSITION);
    context.CopyTexture(copy);
    context.Flush();
    context.WaitForIdle();
    MappedTextureSubresource mapped{};
    context.MapTextureSubresource(&staging, 0, 0, MAP_READ, MAP_FLAG_DO_NOT_WAIT, nullptr, mapped);
    if (!mapped.pData)
        return false;
    const bool validStride = mapped.Stride >= rowBytes;
    if (validStride) {
        const auto* source = static_cast<const std::byte*>(mapped.pData);
        for (Uint32 row = 0; row < desc.Height; ++row)
            std::memcpy(pixels.data() + row * rowBytes, source + row * mapped.Stride, rowBytes);
    }
    context.UnmapTextureSubresource(&staging, 0, 0);
    return validStride;
}

inline bool capturePass(Diligent::IRenderDevice& device,
                        Diligent::IDeviceContext& context,
                        const Diligent::ShaderCreateInfo& shaderInfo,
                        const char* constantName, const char* outputName,
                        Diligent::IBuffer& constants,
                        Diligent::ITextureView& color, Diligent::ITextureView& depth,
                        Diligent::ITexture& output, Diligent::ITexture& staging,
                        std::span<std::byte> pixels,
                        Diligent::ITextureView* lightDepth = nullptr,
                        std::span<double> gpuMilliseconds = {})
{
    using namespace Diligent;
    const auto& desc = output.GetDesc();
    RefCntAutoPtr<IShader> shader;
    device.CreateShader(shaderInfo, &shader);
    if (!shader)
        return false;

    ComputePipelineStateCreateInfo pipelineInfo;
    pipelineInfo.PSODesc.Name = "Fog HDR capture";
    pipelineInfo.PSODesc.PipelineType = PIPELINE_TYPE_COMPUTE;
    pipelineInfo.PSODesc.ResourceLayout.DefaultVariableType = SHADER_RESOURCE_VARIABLE_TYPE_MUTABLE;
    pipelineInfo.pCS = shader;
    RefCntAutoPtr<IPipelineState> pipeline;
    device.CreateComputePipelineState(pipelineInfo, &pipeline);
    if (!pipeline)
        return false;

    RefCntAutoPtr<IShaderResourceBinding> binding;
    pipeline->CreateShaderResourceBinding(&binding, true);
    if (!binding)
        return false;
    const auto bind = [&](const char* name, IDeviceObject* object) {
        auto* variable = binding->GetVariableByName(SHADER_TYPE_COMPUTE, name);
        if (!variable || !object)
            return false;
        variable->Set(object);
        return true;
    };
    if (!bind("colorTexture", &color) || !bind("depthTexture", &depth) ||
        !bind(constantName, &constants) ||
        !bind(outputName, output.GetDefaultView(TEXTURE_VIEW_UNORDERED_ACCESS)))
        return false;
    if (lightDepth && !bind("lightDepthTexture", lightDepth))
        return false;

    context.SetPipelineState(pipeline);
    context.CommitShaderResources(binding, RESOURCE_STATE_TRANSITION_MODE_TRANSITION);
    DispatchComputeAttribs dispatch;
    dispatch.ThreadGroupCountX = (desc.Width + 7) / 8;
    dispatch.ThreadGroupCountY = (desc.Height + 7) / 8;
    dispatch.ThreadGroupCountZ = 1;
    if (gpuMilliseconds.empty()) {
        context.DispatchCompute(dispatch);
    } else {
        RefCntAutoPtr<IQuery> query;
        device.CreateQuery(QueryDesc{QUERY_TYPE_DURATION}, &query);
        if (!query)
            return false;
        context.DispatchCompute(dispatch);
        context.WaitForIdle();
        for (auto& milliseconds : gpuMilliseconds) {
            context.SetPipelineState(pipeline);
            context.CommitShaderResources(binding, RESOURCE_STATE_TRANSITION_MODE_TRANSITION);
            context.BeginQuery(query);
            context.DispatchCompute(dispatch);
            context.EndQuery(query);
            context.WaitForIdle();
            QueryDataDuration result;
            if (!query->GetData(&result, sizeof(result)) || result.Frequency == 0)
                return false;
            milliseconds = 1000.0 * double(result.Duration) / double(result.Frequency);
        }
    }

    return readback(context, output, staging, pixels);
}

} // namespace FogHdrLab
