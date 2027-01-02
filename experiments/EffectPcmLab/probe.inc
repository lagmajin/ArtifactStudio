#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <QString>
#include <type_traits>
import Artifact.Effect.Abstract;
import Artifact.Effect.Context;
import Image.ImageF32x4RGBAWithCache;
import Image.ImageF32x4_RGBA;
// IMPORTS
using namespace Artifact;
using namespace ArtifactCore;
constexpr int w=32,h=16;

ImageF32x4RGBAWithCache frame(int offset) {
    float pixels[4*w*h];
    for (int y=0;y<h;++y) for(int x=0;x<w;++x) {
        int j=4*(x+w*y);
        pixels[j]=float((x+offset+1024)%32)/16;
        pixels[j+1]=float(y)/15;
        pixels[j+2]=(x<16)^bool(offset&1)?.1f:.85f;
        pixels[j+3]=float(x%5)/4;
    }
    ImageF32x4_RGBA im;
    im.setFromRGBA32F(pixels,w,h);
    return ImageF32x4RGBAWithCache(im);
}
struct History : IEffectFrameSampler {
    bool sampleCurrentLayerFrame(std::int64_t n,ImageF32x4RGBAWithCache& v) override {
        return sampleCurrentLayerFrameRelative(n-32,v);
    }
    bool sampleCurrentLayerFrameRelative(std::int64_t n,ImageF32x4RGBAWithCache& v) override {
        v=frame(int(n%32)); return true;
    }
    bool sampleNamedInput(const QString&,std::int64_t,ImageF32x4RGBAWithCache&) override {return false;}
};
template<class T> bool check(const char* name,FILE* file) {
    static_assert(std::is_base_of_v<ArtifactAbstractEffect,T> && !std::is_abstract_v<T>);
    std::printf("%s %zu %zu",name,sizeof(T),alignof(T));
    History history;
    EffectContext ctx;
    ctx.sampler=&history;
    ctx.layerFrame=ctx.compositionFrame=32;
    ctx.timeSeconds=32./30;
    T fx;
    fx.setContext(ctx);
    bool changed=false;
    for(int pass=0;pass<3;++pass) {
        if(pass==1) {
            if constexpr(requires(T& v){v.setPreset(1);}) fx.setPreset(1);
            else {ctx.sampler=nullptr;fx.setContext(ctx);}
        }
        if(pass==2) {
            ctx.sampler=&history;
            fx.setContext(ctx);
            if constexpr(requires(T& v){v.setVarianceThreshold(1.f);}) {
                fx.setRejectSceneCuts(false);
                fx.setVarianceThreshold(1.f);
                fx.setMotionAdaptive(false);
            }
        }
        auto src=frame(pass==2?1:0);
        auto reference=src.DeepCopy();
        ImageF32x4RGBAWithCache dst;
        fx.applyCPUOnly(src,dst);
        if(dst.width()!=w || dst.height()!=h) return false;
        const float* p=dst.image().rgba32fData();
        if(!p) return false;
        for(int i=0;i<4*w*h;++i) if(!std::isfinite(p[i])) return false;
        bool different=std::memcmp(p,reference.image().rgba32fData(),4*w*h*sizeof(float))!=0;
        std::printf(" %d",int(different));
        changed |= different;
        if(std::fwrite(p,sizeof(float),4*w*h,file)!=4*w*h) return false;
    }
    std::puts("");
    return changed;
}
int main(int argc,char** argv) {
    if(argc!=2) return 1;
    auto file=std::fopen(argv[1],"wb");
    if(!file) return 1;
    // TESTS
    return std::fclose(file)!=0;
}
