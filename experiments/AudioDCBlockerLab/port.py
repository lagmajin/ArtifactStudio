"""Extract product sample loops into BetterC. Only the listed source shapes are supported."""
import re
from textwrap import dedent, indent

# C scalar/pointer arguments. & passes the existing scalar by reference.
args = {
    'BassTreble':'*data &lowState &highState lowCoeff highCoeff bassGain trebleGain',
    'HighLowPass':'*data &lpState &hpState lpCoef hpCoef i:lowPassEnabled i:highPassEnabled',
    'ParametricEQ':'*data sampleRate i:ch *delayedState_=delayedState_.data() *params i:numBands',
    'DCBlocker':'*data coeff mix i:ch *prevInput_ *prevOutput_',
    'BitCrusher':'*data levels mix i:ch i:factor *held_ I:holdCounter_',
    'Delay':'*inData i:bufSize i:delaySamples feedback wet r:writePos *buf=buf.data()',
    'DeEsser':'*data i:ch *splitState_ *detectState_ *envelope_ alpha attackCoeff releaseCoeff thresholdLin reduction',
    'Expander':'*data i:ch *envelope_ attackCoeff releaseCoeff thresholdLin thresholdDb ratio',
    'TapeSaturation':'*data i:ch *preState_ *postState_ alpha warmth driveGain outputGain mix',
    'TransientShaper':'*data i:ch *fastEnv_ *slowEnv_ fastCoeff slowCoeff attack sustain',
    'StereoMixer':'*left *right leftGain rightGain',
    'StereoWidener':'*left *right alpha &sideLowState_ width trim',
    'Tremolo':'*data i:ch &lfoPhase_ phaseOffset shape depth mix rate sr',
    'Phaser':'*data i:ch &lfoPhase_ rate sr center depth *feedbackState_ feedback i:stages *stage=stageState_[ch] mix',
    'Chorus':'*inData *delayBuffer_=delayBuffer_.data()+channelOffset r:writePos rate i:sampleRate baseDelayMs depth i:maxDelay i:needed',
    'Reverb':'*data *combBuffers_=combBuffers_.data()+channelOffset r:writePos I:combDelays i:needed decay mix',
    'PingPongDelay':'*ch0 *ch1 i:channels I:writePos_ i:delaySamples i:bufSize *bl=delayBuf_[0].data() *br=delayBuf_[1].data() feedback mix',
    'Vibrato':'*data i:ch *buf=delayBuf_[ch].data() i:n=int(delayBuf_[ch].size()) I:writePos_ baseMs depthMs &lfoPhase_ phaseOffset sr mix rate',
    'Tone':'*data i:ch &phase_ amplitude phaseIncrement i:waveType_=int(waveType_)',
    'PlateReverb':'*ch0 *ch1 mix B:rings *dampState_ *tankAccum_ *lfoPhase_ i:builtSampleRate_ builtSize_ diffusion_ decay_ damping_ preDelayMs_ modRate_ modDepth_ width_',
    'SpringReverb':'*ch0 *ch1 i:channels mix B:rings &hpState_ hpAlpha I:seriesDelay I:loopDelay *loopAccum_ decay *dampState_ dampAlpha brightness',
}
def block(text,marker):
    start=text.index(marker)
    depth=0
    for i in range(text.index('{',start),len(text)):
        depth+=(text[i]=='{')-(text[i]=='}')
        if not depth: return text[start:i+1]
    raise ValueError(marker)

def translate(s):
    s=re.sub(r'//.*','',s)
    s=re.sub(r'(saturate|sanitize)\w+Sample','sat',s)
    s=re.sub(r'finiteOr\w+\(','finiteOr(',s)
    s=s.replace('std::','').replace('nullptr','null')
    s=re.sub(r'static_cast<(\w+)>',r'cast(\1)',s)
    s=re.sub(r'\b(sin|cos|tan|log10|pow|round|floor|tanh)\(',r'\1f(',s)
    s=s.replace('abs(','fabsf(').replace('constexpr ','const ')
    s=s.replace('ch1 != null','ch1 !is null').replace('float out =','float written =').replace('= out;','= written;')
    s=s.replace('const size_t','size_t')
    return s

def signature(e,spec):
    c,d,values=[],[],[]
    for item in spec.split():
        decl,_,expr=item.partition('=')
        code,_,name=decl.partition(':')
        if not _:
            code,name=(decl[0],decl[1:]) if decl.startswith(('*','&')) else ('f',decl)
        ty={'f':'float','i':'int','*':'float*','I':'int*','r':'int&','&':'float&','B':'DspRing*'}[code]
        c.append(ty)
        d.append((('ref '+ty[:-1]) if ty.endswith('&') else ty)+' '+name)
        values.append(expr or name)
    return ('extern "C" void dsp'+e+'('+', '.join(c)+');\n',
            'extern(C) void dsp'+e+'('+', '.join(d)+')',
            'dsp'+e+'('+', '.join(values)+');')

def convert(e,body):
    if e in ('Spectrum','Waveform','Compressor'):
        return special(e,body)
    source=block(body,'for (int i = 0; i < samples; ++i)')
    loop=source
    setup=''
    header=''
    if e=='ParametricEQ':
        setup="""int numBands = getBandCount();
        float params[64*4];
        for(int j=0;j<numBands;++j) {
            const auto& b=bands_[j];
            params[j*4]=b.frequency; params[j*4+1]=b.qFactor;
            params[j*4+2]=b.gainDb; params[j*4+3]=float(b.enabled);
        }
        """
        loop=loop.replace('bands_.size()','numBands').replace('const auto& band = bands_[bandIndex];','auto band = params + bandIndex*4;')
        for j,key in enumerate(['frequency','qFactor','gainDb','enabled']):
            loop=loop.replace('band.'+key,'band['+str(j)+']')
    if e=='Tone':
        # Keep the existing seeded C++ random distribution for noise only.
        setup='if(waveType_==WaveType::Noise) {\n'+source+'\n} else '
        loop=loop.replace('sample = rng_.dist(rng_.rng);','sample = 0;')
        for j,key in enumerate(['Sine','Square','Sawtooth','Noise']):
            loop=loop.replace('WaveType::'+key,str(j))
    if e=='Vibrato':
        loop=loop.replace('static_cast<int>(delayBuf_[ch].size())','n').replace('delayBuf_[ch]','buf').replace('buf, writePos_', 'buf, n, writePos_')
    if e=='Phaser': loop=loop.replace('stageState_[ch]','stage')
    if e=='Chorus': loop=loop.replace('channelOffset + ','')
    if e=='Reverb': loop=loop.replace('channelOffset + ','')
    if e=='PingPongDelay': loop=loop.replace('delayBuf_[0]','bl').replace('delayBuf_[1]','br')
    if e in ('PlateReverb','SpringReverb'):
        plate=e=='PlateReverb'
        banks=[('pre',1),('diff',4),('tank',2),('tankAp',2)] if plate else [('series',6),('loop',2)]
        setup='DspRing rings[]{\n'
        offset=0
        if plate:
            fn=block(body,'void AudioPlateReverb::processPlateSample')
            body=body.replace(fn,'')
            inner=fn[fn.index('{')+1:-1].replace('float tankOut[2];','float[2] tankOut;').replace('const int mods[2] = {modTankL, modTankR};','int[2] mods = [modTankL, modTankR];')
            inner=re.sub(r'static constexpr float kDiffScale.*?;', '',inner)
            inner=re.sub(r'\bi\b','j',inner)
            loop=loop.replace('processPlateSample(monoIn, wetL, wetR);',inner).replace(' && i < static_cast<int>(segment.channelData[1].size())','')
        else:
            loop=re.sub(r'static constexpr float kSeriesFb[^;]*;', '',loop).replace('float wet[2];','float[2] wet;')
        for bank,n in banks:
            for j in range(n):
                suffix='' if n==1 else f'[{j}]'
                buf=bank+'Buf_'+suffix
                setup+=f'    {{{buf}.data(), int({buf}.size()), &{bank}Pos_{suffix}}},\n'
            loop=re.sub(bank+r'Buf_(?:\[(\w)\])?,\s*'+bank+r'Pos_(?:\[\w\])?',lambda m:f'rings[{offset}+'+(m[1] or '0')+']',loop)
            offset+=n
        setup+='};\n'
    proto,decl,call=signature(e,'i:samples '+args[e])
    return proto+body.replace(source,setup+call),decl+' {\n'+indent(dedent(translate(loop)),'    ')+'\n}\n'

def special(e,body):
    if e=='Spectrum':
        samples=block(body,'for (const float sample : channel)')
        body=body.replace(samples,'channelSum=dspMeter(channel.constData(),channel.size(),peak,truePeak);')
        body='extern "C" double dspMeter(const float*,qsizetype,float&,float&);\n'+body
        loop=block(body,'for (int k = 0; k < static_cast<int>(output.size()); ++k)')
        return ('extern "C" void dspSpectrum(const float*,float*,int,int);\n'+
            body.replace(loop,'dspSpectrum(input.data(),output.data(),n,int(output.size()));'),"""
extern(C) double dspMeter(const(float)* x,long n,ref float peak,ref float truePeak) {
    double total=0;
    float previous=0;
    bool seen=false;
    foreach(i; 0L..n) {
        float sample=x[i];
        if(!isfinite(sample)) continue;
        total+=cast(double)sample*sample;
        peak=max(peak,fabsf(sample));
        truePeak=max(truePeak,fabsf(sample));
        if(seen) foreach(j; 1..4) {
            float interpolated=sat(previous+(sample-previous)*(cast(float)j/4.0f));
            truePeak=max(truePeak,fabsf(interpolated));
        }
        seen=true;
        previous=sample;
    }
    return total;
}
extern(C) void dspSpectrum(const(float)* x,float* y,int n,int bins) {
    foreach(k; 0..bins) {
        double magnitude=0;
        foreach(i; 0..n) {
            float angle=2.0f*3.14159265f*k*i/n;
            magnitude+=fabs(cast(double)sat(x[i])*cosf(angle));
        }
        y[k]=sat(cast(float)(magnitude/n));
    }
}
""")
    if e=='Waveform':
        loop=block(body,'for (int i = 0; i < resolution; ++i)')
        return ('extern "C" void dspWaveform(const float**,int,int,int,float*);\n'+
            body.replace(loop,"""const float* channelsData[32];
    if (channels<=32) {
        for(int c=0;c<channels;++c) channelsData[c]=segment.channelData[c].constData();
        dspWaveform(channelsData,channels,step,resolution,waveformData_.data());
    } else {"""+loop+'}'),"""
extern(C) void dspWaveform(const(float)** data,int channels,int step,int resolution,float* y) {
    foreach(i; 0..resolution) {
        double sum=0;
        int count=0;
        foreach(j; 0..step) foreach(c; 0..channels) {
            float x=data[c][i*step+j];
            if(isfinite(x)) { sum+=cast(double)x*x; ++count; }
        }
        y[i]=count?sat(cast(float)sqrt(sum/count)):0;
    }
}
""")
    detector=block(body,'for (int c = 0; c < detectorChannels; ++c)')
    apply=block(body,'for (int c = 0; c < channels; ++c)')
    body=body.replace(detector,"""for(int c=0;c<detectorChannels;++c) {
            if(i<source->channelData[c].size())
                detectorVal=dspPeak(detectorVal,source->channelData[c][i]);
        }""").replace(apply,"""for(int c=0;c<channels;++c)
            segment.channelData[c][i]=dspApply(segment.channelData[c][i],safeGain);""")
    body='extern "C" float dspPeak(float,float), dspApply(float,float);\n'+body
    start=body.index('float envelope = envelope_;')
    end=body.index('for(int c=0;c<channels;',start)
    return ('extern "C" float dspCompressor(float,float&,float,float,float,float,float);\n'+
        body[:start]+'''const float safeGain=dspCompressor(detectorVal,envelope_,attackCoef,releaseCoef,
            thresholdLinear,thresholdDb,ratio);
        '''+body[end:],"""
extern(C) float dspPeak(float peak,float x) { return max(peak,fabsf(finiteOr(x,0))); }
extern(C) float dspApply(float x,float gain) { return sat(finiteOr(x,0)*gain); }
extern(C) float dspCompressor(float detectorVal, ref float envelope_,float attackCoef,
    float releaseCoef,float thresholdLinear,float thresholdDb,float ratio) {
"""+translate(body[start:end])+'return safeGain;\n}\n')
