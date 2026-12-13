"""Create a compact measured manifest from probe timing and compare.py outputs."""
from pathlib import Path
import hashlib
import json
import numpy as np


def coverage(w,h,a):
    # Estimate only: CPU sin and GPU sin can disagree near an integer.
    assert w%8==h%8==0
    x,y = np.arange(w,dtype="f"), np.arange(h,dtype="f")
    dx = np.floor(a*np.sin(y*.017+np.float32(.85))).reshape(-1,8)
    dy = np.floor(a*np.sin(x*.011+np.float32(.85))).reshape(-1,8)
    def span(start,offset,n):
        lo = (start+offset.min(axis=1)[:,None]).clip(0,n-1)
        hi = (start+7+offset.max(axis=1)[:,None]).clip(0,n-1)
        return hi-lo+6
    area = span(x[::8],dx,w)*span(y[::8],dy,h).T
    return float(np.mean(area<=256))


def measured(path):
    result = {}
    for line in path.read_text().splitlines()[1:]:
        name, _, *values = line.split()
        t = np.asarray(values[:values.index("median")], dtype=float)
        assert len(t)==200 and np.isfinite(t).all() and (t>0).all()
        result[name] = [round(float(v),6) for v in
                        (np.median(t), np.quantile(t,.95,method="inverted_cdf"), max(t))]
    assert len(result)==7
    return result


if __name__ == "__main__":
    out = {}
    for w in (3840,7680):
        h = w*9//16
        for a in (8,32,64):
            path = Path(f"long-{w}-{a}.txt")
            m = measured(path)
            q = Path(f"{w}x{h}_{a}.json")
            stats = json.loads(q.read_text()) if q.exists() else None
            out[f"{w}x{h}_{a}"] = dict(estimatedCoverage=round(coverage(w,h,a),6),
                    timeMsMedianP95Max=m, quality=stats,
                    rawTimingSHA256=hashlib.sha256(path.read_bytes()).hexdigest())
            print(w,a,round(coverage(w,h,a),3),*(f"{k}={v[0]:.3f}/{v[1]:.3f}" for k,v in m.items()))
            if stats:
                print("ordered identical", stats["direct"]["sha256"]==stats["ordered"]["sha256"],
                      "tile PSNR",stats["tile"]["psnrRGB"])
    def digest(p):
        return hashlib.sha256(p.read_bytes()).hexdigest()
    lab = Path(__file__).resolve().parent
    manifest = dict(date="2026-12-13",gpu="RTX 4070 Ti",driver="32.0.16.1088",
                    backend="Vulkan",frame=17,fixture="Evaluation.md stress v1",
                    warmup=30,repetitions=200,results=out,
                    hashes={p.name:digest(p) for p in [lab/"Warp.hlsl",lab/"probe.cpp",
                            lab/"compare.py",lab/"Planner.hpp",*sorted(Path(".").glob("*.spv"))]})
    Path("measurements.json").write_text(json.dumps(manifest,indent=2)+"\n",newline="\n")
