#include <d3d12.h>
#include <xess/xess_d3d12.h>
#include <cstdio>
int main(){
    ID3D12Device* device=nullptr;
    if(FAILED(D3D12CreateDevice(nullptr,D3D_FEATURE_LEVEL_12_0,IID_PPV_ARGS(&device))))return 1;
    xess_context_handle_t context{};
    auto result=xessD3D12CreateContext(device,&context);
    std::printf("create %d\n",int(result));
    if(result<0){device->Release();return 2;}
    bool failed=false;
    for(unsigned k=1;k<=2;k++){
        xess_2d_t out{3840*k,2160*k};
        for(int preset=100;preset<=106;preset++){
            xess_2d_t opt{},lo{},hi{};
            auto r=xessGetOptimalInputResolution(context,&out,xess_quality_settings_t(preset),&opt,&lo,&hi);
            std::printf("%u %d result=%d optimal=%ux%u range=%ux%u..%ux%u\n",out.x,preset,int(r),opt.x,opt.y,lo.x,lo.y,hi.x,hi.y);
            failed|=r<0;
        }
    }
    auto end=xessDestroyContext(context);
    device->Release();
    return failed || end<0;
}
