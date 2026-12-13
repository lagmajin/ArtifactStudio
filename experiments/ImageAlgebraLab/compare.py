"""Run in output/ImageAlgebraLab after probe. Compare raw float32 premultiplied RGBA."""
from pathlib import Path
import hashlib
import json
import numpy as np


def metrics(a, b):
    peak = 0.
    sse = 0.
    changed = 0
    for y in range(0, a.shape[0], 128):
        d = np.abs(np.subtract(a[y:y+128], b[y:y+128], dtype=np.float64))
        assert np.isfinite(d).all()
        peak = max(peak, float(d.max()))
        sse += float(np.square(d[..., :3]).sum())
        changed += int(np.count_nonzero(d))
    mse = sse / (a.shape[0]*a.shape[1]*3)
    return dict(maxRGBA=peak, changed=changed, rmseRGB=mse**.5,
                psnrRGB=float(10*np.log10(64**2/mse)) if mse else "inf")


def cpu(w, h, amp):
    y, x = np.indices((h, w), dtype=np.float32)
    src = np.stack([np.where(x == 49, 64., -.25), (x+y)%2, 4*(x == y),
                    np.ones_like(x)], axis=-1).astype(np.float32) * ((y%5)/4)[..., None]
    qx = np.clip(x+amp*np.sin(y*np.float32(.017)+np.float32(.85)), 0, w-1)
    qy = np.clip(y+amp*np.sin(x*np.float32(.011)+np.float32(.85)), 0, h-1)
    ix, iy = qx.astype(int), qy.astype(int)
    fx, fy = (qx-ix)[..., None], (qy-iy)[..., None]
    g = np.array([1,4,6,4,1], dtype=np.float64)/16
    padded = np.pad(src.astype(np.float64), ((2,3),(2,3),(0,0)), mode="edge")

    def blur(x, y):
        return sum(padded[y+j,x+i]*a*b for i,a in enumerate(g) for j,b in enumerate(g))

    def sample(fn):
        return sum(fn(np.minimum(ix+i,w-1), np.minimum(iy+j,h-1))*a*b
                   for i,a in enumerate((1-fx,fx)) for j,b in enumerate((1-fy,fy)))

    field = blur(x.astype(int),y.astype(int))
    ref = sample(lambda x,y: field[y,x])
    half = field.astype(np.float16).astype(np.float64)
    k = np.pad(g,(1,1))
    def fold(f):
        return [k[i+1]*(1-f)+k[i]*f for i in range(6)]
    folded = sum(padded[iy+j,ix+i]*a*b for i,a in enumerate(fold(fx))
                 for j,b in enumerate(fold(fy)))
    yield "cpu_inline", metrics(ref, sample(blur))
    yield "cpu_fold", metrics(ref, folded)
    yield "cpu_half", metrics(ref, sample(lambda x,y: half[y,x]))
    # Non-dyadic ramp to isolate an intermediate rounding counterexample.
    ramp = (x/w).astype(np.float64)[...,None]
    field = np.repeat(ramp,4,axis=2)
    padded = np.pad(field, ((2,3),(2,3),(0,0)), mode="edge")
    field = blur(x.astype(int),y.astype(int))
    half = field.astype(np.float16).astype(np.float64)
    yield "ramp_half", metrics(sample(lambda x,y: field[y,x]), sample(lambda x,y: half[y,x]))


if __name__ == "__main__":
    for p in sorted(Path(".").glob("*_direct.raw")):
        size, amp, _ = p.stem.split("_")
        w,h = map(int, size.split("x"))
        def read(path):
            assert path.stat().st_size == w*h*16
            return np.memmap(path, mode="r", dtype="<f4", shape=(h,w,4))
        ref = read(p)
        result = {}
        if w <= 257:
            result.update(cpu(w,h,np.float32(amp)))
        for mode in ("direct","inline","separable","shared","fold","tile","ordered"):
            file = Path(f"{size}_{amp}_{mode}.raw")
            out = read(file)
            result[mode] = metrics(ref,out)
            with file.open("rb") as stream:
                result[mode]["sha256"] = hashlib.file_digest(stream,"sha256").hexdigest()
        Path(f"{size}_{amp}.json").write_text(json.dumps(result,indent=2)+"\n")
        print(size,amp,{k:v["maxRGBA"] for k,v in result.items()},flush=True)
