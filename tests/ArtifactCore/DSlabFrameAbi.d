module dslab_frame_abi;

// Minimal betterC leaf kernel copied from experiments/DBuildStudy/frame.d.
// All functions use C linkage so the C++ contract test can link the LDC
// object through the ordinary C ABI without a D runtime.
import core.stdc.math : llround, isfinite;

extern(C) @nogc nothrow {
    long frameScale(double fps, long fallback) {
        if (!isfinite(fps) || fps <= 0)
            return fallback > 0 ? fallback : 1;
        auto n = llround(fps);
        return n > 0 ? n : 1;
    }
    long frameAdd(long a, long b) { return a + b; }
    long frameSub(long a, long b) { return a - b; }
    long frameMul(long a, long b) { return a * b; }
    long frameDiv(long a, long b) { return a / b; }
    int frameContains(long a, long b, long n) { return n >= a && n <= b; }
    int frameOverlap(long a, long b, long c, long d) { return !(b < c || a > d); }
    double frameSeconds(long n, double fps) { return n / fps; }
    long frameFromSeconds(double t, double fps) { return llround(t * fps); }
}
