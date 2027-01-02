#include <QJsonObject>
#include <QVector>
#include <cstdio>
#include <cmath>
#include <type_traits>
import Audio.Segment;
#ifdef SHARED_TRIO
import Audio.Effect.Trio;
#else
import Audio.Effect.DCBlocker;
import Audio.Effect.BitCrusher;
import Audio.Effect.Delay;
#endif
using namespace ArtifactCore;

template<class T> bool test(const char* path) {
    T fx;
    AudioSegment s;
    unsigned seed=71;
    FILE* file=std::fopen(path,"wb");
    if (!file) return false;
    for (int k=0;k<480;++k) {
        const bool impulse=k<110;
        const int frames=impulse?512:(k%13==0?0:1+k*31%513);
        const int channels=impulse?2:k%4;
        s.sampleRate=impulse?48000:k%19==0?0:k%7?44100:96000;
        s.channelData.resize(channels);
        for(int c=0;c<channels;++c) {
            auto& samples=s.channelData[c];
            samples.resize(frames+(!impulse && c==1 ? 3 : 0));
            for(int i=0;i<samples.size();++i) {
                seed=1664525u*seed+1013904223u;
                float x=seed/1073741824.f-1.7f;
                if(impulse) x=(k==0 && i==0)?(c?-.5f:1.f):0;
                else if(k%17==0 && i<5)
                    x=i==0?NAN:i==1?INFINITY:i==2?-INFINITY:i==3?__FLT_MAX__:-__FLT_MAX__;
                samples[i]=x;
            }
        }
        fx.setBypass(!impulse && k%23==0);
        fx.setMix(impulse?1.f:k%37==0?NAN:(k%10-1)/7.f);
        if constexpr(std::is_same_v<T,AudioDCBlocker>) fx.setFrequency(k%21?float(k%150):NAN);
        if constexpr(std::is_same_v<T,AudioBitCrusher>) {
            fx.setBits(impulse?8.f:k%11==0?16.f:k%22+.25f);
            fx.setDownsample(impulse?3.f:k%11==0?1.f:k%48+.5f);
        }
        if constexpr(std::is_same_v<T,AudioDelay>) {
            fx.setDelayTimeMs(impulse?2000.f:k%23==0?NAN:k%5?1.f:300.f);
            fx.setFeedback(k%31==0?INFINITY:(k%10)/8.f);
        }
        if(k%41==0) {
            T copy;
            copy.fromJson(fx.toJson());
            if(copy.toJson()!=fx.toJson()) return false;
        }
        fx.process(s);
        if constexpr(std::is_same_v<T,AudioDelay>) {
            if(k==93 && s.channelData[0][383]!=1.f) return false;
        }
        for(const auto& v:s.channelData)
            if(v.size() && std::fwrite(v.constData(),sizeof(float),v.size(),file)!=size_t(v.size())) return false;
    }
    return std::fclose(file)==0;
}
int main(int argc,char** argv) {
    return argc==4 && test<AudioDCBlocker>(argv[1]) && test<AudioBitCrusher>(argv[2])
        && test<AudioDelay>(argv[3]) ? 0 : 1;
}
