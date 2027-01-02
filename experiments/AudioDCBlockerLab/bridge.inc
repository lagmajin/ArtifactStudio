extern "C" {
    void d_dc(float**, int, int, int, float, float, int, float*);
    void d_crush(float**, int, int, float, float, float, float*, int*);
    void d_delay(float**, int, int, int, float, float, float, float**, int, int*);
}

namespace {
struct Block {
    float* data[2]{};
    int channels;
    int frames;
    int rate;

    explicit Block(AudioSegment& s)
        : channels(std::min(2, s.channelCount())), frames(s.frameCount()), rate(s.sampleRate) {
        if (frames > 0)
            for (int c=0; c<channels; ++c) data[c]=s.channelData[c].data();
    }
};
}

void AudioDCBlocker::process(AudioSegment& s, const AudioSegment*) {
    if (bypass_ || s.sampleRate <= 0 || mix_ <= 0) return;
    Block b(s);
    float state[]{prevInput_[0], prevInput_[1], prevOutput_[0], prevOutput_[1]};
    d_dc(b.data, b.channels, b.frames, b.rate, frequency_, mix_, 0, state);
    for (int c=0; c<2; ++c) {
        prevInput_[c]=state[c];
        prevOutput_[c]=state[c+2];
    }
}

void AudioBitCrusher::process(AudioSegment& s, const AudioSegment*) {
    if (bypass_ || mix_ <= 0 || (bits_ >= 16 && downsample_ < 1.5f)) return;
    Block b(s);
    d_crush(b.data, b.channels, b.frames, bits_, downsample_, mix_, held_, holdCounter_);
}

void AudioDelay::process(AudioSegment& s, const AudioSegment*) {
    if (bypass_ || s.sampleRate <= 0) return;
    Block b(s);
    float* ring[]{delayBuffers_[0].data(), delayBuffers_[1].data()};
    d_delay(b.data, b.channels, b.frames, b.rate, delayTimeMs_, feedback_, mix_,
            ring, static_cast<int>(delayBuffers_[0].size()), writePositions_);
}
