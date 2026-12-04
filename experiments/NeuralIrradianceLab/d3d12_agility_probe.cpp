#include <windows.h>
#include <d3d12.h>
#include <dxgi1_4.h>
#include <winver.h>

#include <DiligentCore/Graphics/GraphicsEngineD3D12/interface/EngineFactoryD3D12.h>
#include <DiligentCore/Graphics/GraphicsEngineD3D12/interface/RenderDeviceD3D12.h>

#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <iterator>
#include <sstream>
#include <string>

extern "C" __declspec(dllexport) const UINT D3D12SDKVersion = 621;
extern "C" __declspec(dllexport) const char* D3D12SDKPath = ".\\";

namespace
{

std::string JsonEscape(const std::string& value)
{
    std::string escaped;
    escaped.reserve(value.size());
    for (const unsigned char ch : value)
    {
        switch (ch)
        {
            case '"': escaped += "\\\""; break;
            case '\\': escaped += "\\\\"; break;
            case '\n': escaped += "\\n"; break;
            case '\r': escaped += "\\r"; break;
            case '\t': escaped += "\\t"; break;
            default:
                if (ch >= 0x20)
                    escaped += static_cast<char>(ch);
                break;
        }
    }
    return escaped;
}

std::string HResultString(HRESULT value)
{
    std::ostringstream stream;
    stream << "0x" << std::uppercase << std::hex << std::setw(8) << std::setfill('0')
           << static_cast<std::uint32_t>(value);
    return stream.str();
}

std::string WideToUtf8(const wchar_t* value)
{
    if (value == nullptr || value[0] == L'\0')
        return {};
    const int needed = WideCharToMultiByte(CP_UTF8, 0, value, -1, nullptr, 0, nullptr, nullptr);
    if (needed <= 1)
        return {};
    std::string result(static_cast<size_t>(needed), '\0');
    WideCharToMultiByte(CP_UTF8, 0, value, -1, result.data(), needed, nullptr, nullptr);
    result.pop_back();
    return result;
}

std::string ModulePath(HMODULE module)
{
    if (module == nullptr)
        return {};
    wchar_t path[32768]{};
    const DWORD length = GetModuleFileNameW(module, path, static_cast<DWORD>(std::size(path)));
    return length == 0 || length >= std::size(path) ? std::string{} : WideToUtf8(path);
}

std::string FileVersion(const std::string& path)
{
    if (path.empty())
        return {};
    const int wideLength = MultiByteToWideChar(CP_UTF8, 0, path.c_str(), -1, nullptr, 0);
    if (wideLength <= 0)
        return {};
    std::wstring widePath(static_cast<size_t>(wideLength), L'\0');
    MultiByteToWideChar(CP_UTF8, 0, path.c_str(), -1, widePath.data(), wideLength);

    DWORD ignored = 0;
    const DWORD versionSize = GetFileVersionInfoSizeW(widePath.c_str(), &ignored);
    if (versionSize == 0)
        return {};
    std::string versionData(versionSize, '\0');
    if (!GetFileVersionInfoW(widePath.c_str(), 0, versionSize, versionData.data()))
        return {};
    VS_FIXEDFILEINFO* info = nullptr;
    UINT infoSize = 0;
    if (!VerQueryValueW(versionData.data(), L"\\", reinterpret_cast<void**>(&info), &infoSize) ||
        info == nullptr || infoSize < sizeof(VS_FIXEDFILEINFO))
        return {};

    std::ostringstream stream;
    stream << HIWORD(info->dwFileVersionMS) << '.' << LOWORD(info->dwFileVersionMS) << '.'
           << HIWORD(info->dwFileVersionLS) << '.' << LOWORD(info->dwFileVersionLS);
    return stream.str();
}

bool WriteResult(const std::string& result)
{
    const std::filesystem::path outputPath{"temp/NeuralIrradianceLab/rd2/agility_capability.json"};
    std::error_code error;
    std::filesystem::create_directories(outputPath.parent_path(), error);
    if (error)
    {
        std::cerr << "Could not create result directory: " << error.message() << '\n';
        return false;
    }
    std::ofstream output{outputPath, std::ios::binary};
    output << result << '\n';
    return output.good();
}

HRESULT QueryDriverVersion(const Diligent::IRenderDeviceD3D12* device, LARGE_INTEGER& version)
{
    IDXGIFactory4* factory = nullptr;
    HRESULT hr = CreateDXGIFactory1(IID_PPV_ARGS(&factory));
    if (FAILED(hr))
        return hr;

    const LUID deviceLuid = device->GetD3D12Device()->GetAdapterLuid();
    for (UINT index = 0;; ++index)
    {
        IDXGIAdapter1* adapter = nullptr;
        hr = factory->EnumAdapters1(index, &adapter);
        if (hr == DXGI_ERROR_NOT_FOUND)
            break;
        if (FAILED(hr))
            break;
        DXGI_ADAPTER_DESC1 description{};
        hr = adapter->GetDesc1(&description);
        if (SUCCEEDED(hr) && description.AdapterLuid.HighPart == deviceLuid.HighPart &&
            description.AdapterLuid.LowPart == deviceLuid.LowPart)
        {
            hr = adapter->CheckInterfaceSupport(__uuidof(IDXGIDevice), &version);
            adapter->Release();
            factory->Release();
            return hr;
        }
        adapter->Release();
    }
    factory->Release();
    return FAILED(hr) ? hr : DXGI_ERROR_NOT_FOUND;
}

} // namespace

int main()
{
    std::ostringstream json;
    json << "{\n  \"sdk_version_expected\": 621,\n";

    auto* factory = Diligent::GetEngineFactoryD3D12();
    if (factory == nullptr)
    {
        json << "  \"device_creation\": \"factory_unavailable\",\n"
             << "  \"decision\": \"stop_before_shader_runtime\"\n}\n";
        WriteResult(json.str());
        return 2;
    }

    Diligent::EngineD3D12CreateInfo createInfo;
    createInfo.pDxCompilerPath = "dxcompiler.dll";
    Diligent::IRenderDevice* device = nullptr;
    Diligent::IDeviceContext* context = nullptr;
    factory->CreateDeviceAndContextsD3D12(createInfo, &device, &context);
    if (device == nullptr || context == nullptr)
    {
        json << "  \"device_creation\": \"failed_or_fell_back_without_device\",\n"
             << "  \"decision\": \"stop_before_shader_runtime\"\n}\n";
        WriteResult(json.str());
        if (context != nullptr)
            context->Release();
        if (device != nullptr)
            device->Release();
        return 3;
    }

    Diligent::IRenderDeviceD3D12* d3d12Device = nullptr;
    device->QueryInterface(Diligent::IID_RenderDeviceD3D12,
                           reinterpret_cast<Diligent::IObject**>(&d3d12Device));
    if (d3d12Device == nullptr)
    {
        json << "  \"device_creation\": \"created_but_d3d12_interface_missing\",\n"
             << "  \"decision\": \"stop_before_shader_runtime\"\n}\n";
        WriteResult(json.str());
        context->Release();
        device->Release();
        return 4;
    }

    const auto& adapter = device->GetAdapterInfo();
    const std::string adapterName{adapter.Description};
    LARGE_INTEGER driverVersion{};
    const HRESULT driverVersionHr = QueryDriverVersion(d3d12Device, driverVersion);

    D3D12_FEATURE_DATA_SHADER_MODEL shaderModel{
        static_cast<D3D_SHADER_MODEL>(0x6A)};
    const HRESULT shaderModelHr = d3d12Device->GetD3D12Device()->CheckFeatureSupport(
        D3D12_FEATURE_SHADER_MODEL, &shaderModel, sizeof(shaderModel));

    D3D12_FEATURE_DATA_LINEAR_ALGEBRA_SUPPORT linearAlgebraTier{};
    const HRESULT tierHr = d3d12Device->GetD3D12Device()->CheckFeatureSupport(
        D3D12_FEATURE_LINEAR_ALGEBRA_SUPPORT, &linearAlgebraTier, sizeof(linearAlgebraTier));

    D3D12_FEATURE_DATA_LINEAR_ALGEBRA_MATRIX_OPERATION_SUPPORT fp32VectorMultiply{};
    fp32VectorMultiply.OperationType = D3D12_LINEAR_ALGEBRA_OPERATION_TYPE_THREAD_VECTOR_MATRIX_MULTIPLY;
    fp32VectorMultiply.ThreadVectorMatrixMultiply.VectorInputType = D3D12_LINEAR_ALGEBRA_DATATYPE_FLOAT32;
    fp32VectorMultiply.ThreadVectorMatrixMultiply.MatrixInputType = D3D12_LINEAR_ALGEBRA_DATATYPE_FLOAT32;
    fp32VectorMultiply.ThreadVectorMatrixMultiply.BiasInputType = D3D12_LINEAR_ALGEBRA_DATATYPE_FLOAT32;
    fp32VectorMultiply.ThreadVectorMatrixMultiply.VectorResultType = D3D12_LINEAR_ALGEBRA_DATATYPE_FLOAT32;
    fp32VectorMultiply.ThreadVectorMatrixMultiply.SupportFlags = D3D12_LINEAR_ALGEBRA_MULTIPLICATION_SUPPORT_FLAG_NONE;
    const HRESULT fp32Hr = d3d12Device->GetD3D12Device()->CheckFeatureSupport(
        D3D12_FEATURE_LINEAR_ALGEBRA_MATRIX_OPERATION_SUPPORT,
        &fp32VectorMultiply,
        sizeof(fp32VectorMultiply));

    const HMODULE agilityRuntime = GetModuleHandleW(L"D3D12Core.dll");
    const std::string agilityPath = ModulePath(agilityRuntime);
    const bool isNvidia = adapter.VendorId == 0x10DE;
    const bool hasShaderModel610 = SUCCEEDED(shaderModelHr) &&
        static_cast<UINT>(shaderModel.HighestShaderModel) >= 0x6A;
    const bool hasFp32LinAlg = SUCCEEDED(fp32Hr) &&
        (fp32VectorMultiply.ThreadVectorMatrixMultiply.SupportFlags &
         D3D12_LINEAR_ALGEBRA_MULTIPLICATION_SUPPORT_FLAG_SUPPORTED) != 0;
    const bool supported = isNvidia && hasShaderModel610 &&
        SUCCEEDED(tierHr) && linearAlgebraTier.LinearAlgebraTier != D3D12_LINEAR_ALGEBRA_TIER_NOT_SUPPORTED &&
        hasFp32LinAlg;

    json << "  \"device_creation\": \"diligent_d3d12\",\n"
         << "  \"adapter\": {\"description\": \"" << JsonEscape(adapterName)
         << "\", \"vendor_id\": " << adapter.VendorId
         << ", \"device_id\": " << adapter.DeviceId << "},\n"
         << "  \"driver\": {\"query_hr\": \"" << HResultString(driverVersionHr)
         << "\", \"raw_version_hex\": \"0x" << std::uppercase << std::hex
         << static_cast<std::uint64_t>(driverVersion.QuadPart) << std::dec << "\"},\n"
         << "  \"agility_runtime\": {\"path\": \"" << JsonEscape(agilityPath)
         << "\", \"file_version\": \"" << JsonEscape(FileVersion(agilityPath)) << "\"},\n"
         << "  \"shader_model_6_10\": {\"query_hr\": \"" << HResultString(shaderModelHr)
         << "\", \"highest_shader_model_hex\": \"0x" << std::uppercase << std::hex
         << static_cast<UINT>(shaderModel.HighestShaderModel) << std::dec
         << "\", \"supported\": " << (hasShaderModel610 ? "true" : "false") << "},\n"
         << "  \"linear_algebra\": {\"tier_query_hr\": \"" << HResultString(tierHr)
         << "\", \"tier\": " << static_cast<UINT>(linearAlgebraTier.LinearAlgebraTier)
         << ", \"fp32_thread_vector_multiply_query_hr\": \"" << HResultString(fp32Hr)
         << "\", \"fp32_support_flags\": "
         << static_cast<UINT>(fp32VectorMultiply.ThreadVectorMatrixMultiply.SupportFlags)
         << ", \"fp32_supported\": " << (hasFp32LinAlg ? "true" : "false") << "},\n"
         << "  \"decision\": \"" << (supported ? "feature_supported" : "hardware_candidate_unsupported")
         << "\"\n}\n";

    const bool wrote = WriteResult(json.str());
    std::cout << json.str();
    d3d12Device->Release();
    context->Release();
    device->Release();
    return wrote ? (supported ? 0 : 5) : 6;
}
