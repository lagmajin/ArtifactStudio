static bool valid(float x) { return __builtin_isfinite(x); }
static float sat(float x) {
    return valid(x) ? x : x != x ? 0.f : (x < 0 ? -__FLT_MAX__ : __FLT_MAX__);
}
static float clip(float x, float lo, float hi) {
    return x < lo ? lo : x > hi ? hi : x;
}
extern "C" void cpp_dc(float** data, int channels, int frames, int rate,
                       float hz, float mix, int bypass, float* state) {
    if (bypass || rate <= 0 || frames <= 0) return;
    hz = valid(hz) ? clip(hz, 2, 100) : 10;
    mix = valid(mix) ? clip(mix, 0, 1) : 1;
    if (mix <= 0) return;
    float coeff = clip(1.f - 6.2831853f * hz / rate, .9f, .9999f);
    for (int c = 0; c < channels && c < 2; ++c) {
        float* p = data[c];
        for (int i = 0; i < frames; ++i) {
            float x = valid(p[i]) ? p[i] : 0;
            float wet = sat(x - state[c] + coeff * state[2+c]);
            state[c] = x;
            state[2+c] = wet;
            p[i] = sat(x * (1.f - mix) + wet * mix);
        }
    }
}
