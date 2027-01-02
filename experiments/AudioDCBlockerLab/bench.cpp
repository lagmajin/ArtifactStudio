#include <QVector>
#include <cstdio>
#include <cmath>
#include <chrono>
#include <algorithm>
import Audio.Segment;
import Audio.Effect.DCBlocker;
using namespace ArtifactCore;
extern "C" {
    using Kernel = void(float**,int,int,int,float,float,int,float*);
    Kernel cpp_dc, d_dc;
}
int main() {
    AudioDCBlocker dc;
    AudioSegment seg;
    constexpr int n=512;
    float a[3][n], b[3][n], s[2][4]{};
    float *pa[]={a[0],a[1],a[2]}, *pb[]={b[0],b[1],b[2]};
    unsigned seed=1;
    int count=0, bad[2]{};
    double peak[2]{};
    for(int k=0;k<240;++k){
        int nc=1+k%3, frames=k%11==0?0:1+k*67%n;
        int rate=k%17==0?0:k%5?48000:8000;
        float hz=k%13==0?NAN:k%7==0?200.f:float(k%43);
        float mix=k%19==0?INFINITY:k%9==0?-1.f:float(k%8)/6;
        int bypass=k%23==0;
        seg.sampleRate=rate;
        seg.channelData.resize(nc);
        for(int c=0;c<nc;++c){
            seg.channelData[c].resize(frames);
            for(int i=0;i<frames;++i){
                seed=1664525u*seed+1013904223u;
                float x=seed/2147483648.f-.7f;
                if(k%31==0 && i<5) x=i==0?NAN:i==1?INFINITY:i==2?-INFINITY:i==3?__FLT_MAX__:-__FLT_MAX__;
                seg.channelData[c][i]=a[c][i]=b[c][i]=x;
            }
        }
        dc.setFrequency(hz); dc.setMix(mix); dc.setBypass(bypass);
        dc.process(seg);
        cpp_dc(pa,nc,frames,rate,hz,mix,bypass,s[0]);
        d_dc(pb,nc,frames,rate,hz,mix,bypass,s[1]);
        for(int c=0;c<nc;++c) for(int i=0;i<frames;++i){
            ++count;
            float ref=seg.channelData[c][i];
            for(int j=0;j<2;++j){
                float y=j?b[c][i]:a[c][i];
                if(y==ref || (std::isnan(y)&&std::isnan(ref))) continue;
                ++bad[j];
                peak[j]=std::max(peak[j],std::isfinite(y)&&std::isfinite(ref)?std::abs(double(y)-ref):INFINITY);
            }
        }
    }
    printf("samples %d mismatches %d %d max %.9g %.9g\n",count,bad[0],bad[1],peak[0],peak[1]);
    seg.channelData.resize(2); seg.sampleRate=48000;
    for(auto& v:seg.channelData) v.resize(n);
    dc.setFrequency(10); dc.setMix(.7f); dc.setBypass(false);
    double times[3][11]{};
    for(int r=-1;r<11;++r) for(int t=0;t<3;++t){
        int j=(r+t+3)%3;
        AudioDCBlocker fx;
        fx.setMix(.7f);
        float st[4]{};
        float* p[]={seg.channelData[0].data(),seg.channelData[1].data()};
        for(int c=0;c<2;++c) for(int i=0;i<n;++i) p[c][i]=.25f+float(i%41)/41;
        auto start=std::chrono::steady_clock::now();
        for(int m=0;m<1000;++m){
            if(!j) fx.process(seg);
            else (j==1?cpp_dc:d_dc)(p,2,n,48000,10,.7f,0,st);
        }
        double ns=std::chrono::duration<double,std::nano>(std::chrono::steady_clock::now()-start).count();
        if(r>=0) times[j][r]=ns/(1000*2*n);
    }
    for(auto& row:times){std::sort(row,row+11); printf("ns/sample %.3f\n",row[5]);}
    return bad[0]||bad[1];
}
