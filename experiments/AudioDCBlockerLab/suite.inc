#include <QVector>
#include <QJsonObject>
#include <cstdio>
#include <cmath>
#include <type_traits>
#include <vector>
import Audio.Effect;
import Audio.Segment;
import Core.ArtifactString;
// IMPORTS
using namespace ArtifactCore;

template<class T> bool check(const char* name) {
    T fx;
    auto file=std::fopen(name,"wb");
    if(!file) return false;
    auto emitData=[&](const auto& a) {
        return !a.size() || std::fwrite(a.data(),sizeof(float),a.size(),file)==size_t(a.size());
    };
    unsigned seed=123;
    if constexpr(std::is_same_v<T,AudioSpectrum>) fx.setBins(32);
    for(int k=0;k<180;++k) {
        const bool steady=k<104;
        AudioSegment s;
        s.sampleRate=steady?48000:k%11?44100:96000;
        int n=steady?512:k%17==0?0:1+(k*103)%512;
        s.channelData.resize(steady?2:1+k%3);
        for(int c=0;c<s.channelCount();++c) {
            auto& v=s.channelData[c];
            v.resize(n+(!steady && c==1?3:0));
            for(int i=0;i<v.size();++i) {
                seed=1664525u*seed+1013904223u;
                v[i]=k<8 ? (i==0 && k==0 ? (c?-.5f:1.f):0.f) : seed/2147483648.f-.9f;
                if(!steady && k%13==0 && i<3) v[i]=i==0?NAN:i==1?INFINITY:-INFINITY;
            }
        }
        fx.setBypass(!steady && k%7==0);
        if(k==8 || k==110) {
            for(auto& p:fx.getParameters())
                fx.setParameterValue(p.id,p.minValue+(p.maxValue-p.minValue)*(k==8?.29f:.71f));
            if constexpr(std::is_same_v<T,AudioTone>)
                fx.setWaveType(k==8?T::WaveType::Square:T::WaveType::Sawtooth);
            if constexpr(std::is_same_v<T,AudioParametricEQ>) fx.setBand(0,{600.f,5.f,1.2f,true});
        }
        if constexpr(std::is_same_v<T,AudioStereoMixer>) fx.setLeftRight(.4f);
        if constexpr(std::is_same_v<T,AudioHighLowPass>) {
            fx.setLowPassFreq(steady?3000.f:0.f);
            fx.setHighPassFreq(70.f);
        }
        if constexpr(std::is_same_v<T,AudioBassTreble>) {
            fx.setBass(4.f); fx.setTreble(-5.f);
        }
        if constexpr(std::is_same_v<T,AudioCompressor>) {
            AudioSegment key;
            key.channelData.resize(1);
            key.channelData[0].fill(.7f,n/2);
            fx.setSideChain(!steady);
            fx.process(s,&key);
            float reduction=fx.getGainReduction();
            if(std::fwrite(&reduction,sizeof(float),1,file)!=1) return false;
        } else fx.process(s);
        if constexpr(std::is_same_v<T,AudioSpectrum>) {
            float meters[]{fx.getMomentaryLufs(),fx.getShortTermLufs(),fx.getIntegratedLufs(),
                fx.getLoudnessRangeLufs(),fx.getPeakDb(),fx.getTruePeakDb()};
            if(std::fwrite(meters,sizeof(float),6,file)!=6) return false;
            if(!emitData(fx.getSpectrum()) || !emitData(fx.getWaveform())) return false;
        } else if constexpr(std::is_same_v<T,AudioWaveform>) {
            if(!emitData(fx.getWaveformData())) return false;
        } else for(const auto& v:s.channelData) if(!emitData(v)) return false;
    }
    return std::fclose(file)==0;
}
int main() {
    // TESTS
}
