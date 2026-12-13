"""Isolate quantization from GPU arithmetic and estimate source fallback rates."""
import json
from pathlib import Path
import numpy as np
from scipy.ndimage import convolve1d

h,w=131,257
y,x=np.indices((h,w))
kernel=np.array([1,4,6,4,1])/16
band=x%128<8
def temporal(e):
    previous=None
    peak=0.
    for t in range(60):
        v=0.
        for age,weight in enumerate((.5,.25,.25)):
            s=max(0,t-age)
            v=v+weight*e[(y-s)%h,(x-3*s-5*((y&8)!=0))%w]
        for axis in (0,1):
            v=convolve1d(v,kernel,axis=axis,mode="wrap")
        if previous is not None:
            peak=max(peak,float(np.abs(v-previous).max()))
        previous=v
    return peak

out={}
for name,rgb in {
    "ramp":np.stack((x/(w-1),y/(h-1),(x+y)/(w+h-2)),axis=-1),
    "noise":np.random.Generator(np.random.PCG64(1201)).random((h,w,3)),
    "v7band":np.stack(((x%97)/96-.25,((x+y)%31)/30,np.where(x%113==y%113,.91,.18)),axis=-1)
}.items():
    for scale in (682,800):
        factors=np.array([2*scale,2*scale,scale])
        delta=np.rint((rgb+.25)*factors)/factors-.25-rgb
        for strict in (False,True):
            skip=band.copy() if name=="v7band" else np.zeros_like(band)
            if strict:
                skip|=(np.abs(delta)>1/8192).any(axis=2)
            e=np.where(skip[...,None],0,delta)*.73
            key=f"{name}-{scale}-{int(strict)}"
            out[key]=dict(sourceFallback=float(skip.mean()),temporalRGB=temporal(e))
            print(key,out[key])
Path("stress.json").write_text(json.dumps(out,indent=2)+"\n",newline="\n")
