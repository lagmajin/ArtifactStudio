// Standalone D3D11 numerical probe. No window, swap chain or product dependency.
#define NOMINMAX
#include <d3d11.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <chrono>
#include <cstdio>
#include <fstream>
#include <stdexcept>
#include <thread>

using Microsoft::WRL::ComPtr;
constexpr UINT width=257, height=131, bytes=width*height*16;
static unsigned char input[bytes];

static void check(HRESULT hr) {
    if (FAILED(hr)) {
        std::fprintf(stderr,"HRESULT 0x%08lx\n",static_cast<unsigned long>(hr));
        throw std::runtime_error("D3D11 operation failed");
    }
}

template<class T>
static T result(ID3D11DeviceContext* ctx, ID3D11Query* q) {
    T value{};
    auto deadline=std::chrono::steady_clock::now()+std::chrono::seconds(10);
    for (;;) {
        HRESULT hr=ctx->GetData(q,&value,sizeof(value),0);
        check(hr);
        if (hr==S_OK) return value;
        if (std::chrono::steady_clock::now()>deadline) throw std::runtime_error("query timeout");
        std::this_thread::yield();
    }
}

static void save(const char* name,const void* data,size_t count) {
    std::ofstream out(name,std::ios::binary);
    out.write(static_cast<const char*>(data),count);
    out.close();
    if (!out) throw std::runtime_error("output write failed");
}

int main() try {
    std::ifstream in("input.bin",std::ios::binary);
    if (!in.read(reinterpret_cast<char*>(input),bytes) || in.peek()!=EOF)
        throw std::runtime_error("input extent");
    ComPtr<ID3D11Device> device;
    ComPtr<ID3D11DeviceContext> ctx;
    D3D_FEATURE_LEVEL level=D3D_FEATURE_LEVEL_11_0;
    check(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_HARDWARE,nullptr,0,&level,1,
                            D3D11_SDK_VERSION,&device,nullptr,&ctx));
    ComPtr<IDXGIDevice> dx;
    check(device.As(&dx));
    ComPtr<IDXGIAdapter> adapter;
    check(dx->GetAdapter(&adapter));
    DXGI_ADAPTER_DESC ad{};
    check(adapter->GetDesc(&ad));
    LARGE_INTEGER driver{};
    check(adapter->CheckInterfaceSupport(__uuidof(IDXGIDevice),&driver));
    char name[512]{};
    if (!WideCharToMultiByte(CP_UTF8,0,ad.Description,-1,name,sizeof(name),nullptr,nullptr))
        throw std::runtime_error("adapter name");
    std::ofstream meta("adapter.txt");
    meta<<name<<"\n"<<ad.VendorId<<" "<<ad.DeviceId<<" "<<driver.QuadPart<<"\n";
    meta.close();
    if (!meta) throw std::runtime_error("adapter metadata");

    ComPtr<ID3D11ComputeShader> cs[2];
    for (int i=0;i<2;++i) {
        ComPtr<ID3DBlob> blob,log;
        auto hr=D3DCompileFromFile(i?L"trial.hlsl":L"source.hlsl",nullptr,nullptr,
            "main","cs_5_0",D3DCOMPILE_IEEE_STRICTNESS|D3DCOMPILE_OPTIMIZATION_LEVEL3,
            0,&blob,&log);
        if (log) std::fwrite(log->GetBufferPointer(),1,log->GetBufferSize(),stderr);
        check(hr);
        save(i?"trial.dxbc":"source.dxbc",blob->GetBufferPointer(),blob->GetBufferSize());
        check(device->CreateComputeShader(blob->GetBufferPointer(),blob->GetBufferSize(),
                                          nullptr,&cs[i]));
    }
    D3D11_BUFFER_DESC desc{bytes,D3D11_USAGE_DEFAULT,D3D11_BIND_SHADER_RESOURCE,
                           0,D3D11_RESOURCE_MISC_BUFFER_STRUCTURED,16};
    D3D11_SUBRESOURCE_DATA init{input,0,0};
    ComPtr<ID3D11Buffer> src,dst,staging;
    check(device->CreateBuffer(&desc,&init,&src));
    desc.BindFlags=D3D11_BIND_UNORDERED_ACCESS;
    check(device->CreateBuffer(&desc,nullptr,&dst));
    desc={bytes,D3D11_USAGE_STAGING,0,D3D11_CPU_ACCESS_READ,0,0};
    check(device->CreateBuffer(&desc,nullptr,&staging));
    ComPtr<ID3D11ShaderResourceView> srv;
    ComPtr<ID3D11UnorderedAccessView> uav;
    D3D11_SHADER_RESOURCE_VIEW_DESC rd{};
    rd.ViewDimension=D3D11_SRV_DIMENSION_BUFFER;
    rd.Buffer.NumElements=width*height;
    D3D11_UNORDERED_ACCESS_VIEW_DESC wr{};
    wr.ViewDimension=D3D11_UAV_DIMENSION_BUFFER;
    wr.Buffer.NumElements=width*height;
    check(device->CreateShaderResourceView(src.Get(),&rd,&srv));
    check(device->CreateUnorderedAccessView(dst.Get(),&wr,&uav));
    ctx->CSSetShaderResources(0,1,srv.GetAddressOf());
    auto dispatch=[&](int i) {
        ctx->CSSetShader(cs[i].Get(),nullptr,0);
        ctx->CSSetUnorderedAccessViews(0,1,uav.GetAddressOf(),nullptr);
        ctx->Dispatch((width+7)/8,(height+7)/8,1);
        ID3D11UnorderedAccessView* empty=nullptr;
        ctx->CSSetUnorderedAccessViews(0,1,&empty,nullptr);
    };
    for (int i=0;i<2;++i) {
        dispatch(i);
        ctx->CopyResource(staging.Get(),dst.Get());
        D3D11_MAPPED_SUBRESOURCE mapped{};
        check(ctx->Map(staging.Get(),0,D3D11_MAP_READ,0,&mapped));
        save(i?"trial.bin":"source.bin",mapped.pData,bytes);
        ctx->Unmap(staging.Get(),0);
    }
    ComPtr<ID3D11Query> window,start,stop;
    D3D11_QUERY_DESC q{D3D11_QUERY_TIMESTAMP_DISJOINT,0};
    check(device->CreateQuery(&q,&window));
    q.Query=D3D11_QUERY_TIMESTAMP;
    check(device->CreateQuery(&q,&start));
    check(device->CreateQuery(&q,&stop));
    for (int i=0;i<60;++i) dispatch(i%2);
    std::ofstream times("timestamps.txt");
    for (int j=0;j<200;++j) for (int k=0;k<2;++k) {
        int i=(j+k)%2;
        ctx->Begin(window.Get());
        ctx->End(start.Get());
        dispatch(i);
        ctx->End(stop.Get());
        ctx->End(window.Get());
        ctx->Flush();
        auto range=result<D3D11_QUERY_DATA_TIMESTAMP_DISJOINT>(ctx.Get(),window.Get());
        auto a=result<UINT64>(ctx.Get(),start.Get());
        auto b=result<UINT64>(ctx.Get(),stop.Get());
        if (range.Disjoint || !range.Frequency || b<=a)
            throw std::runtime_error("invalid timestamps");
        times<<i<<" "<<(b-a)<<" "<<range.Frequency<<"\n";
    }
    times.close();
    if (!times) throw std::runtime_error("timing output");
    return 0;
} catch (const std::exception& e) {
    std::fprintf(stderr,"%s\n",e.what());
    return 1;
}
