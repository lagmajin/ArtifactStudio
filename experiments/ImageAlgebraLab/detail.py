"""Display luminance SSIM and linear premultiplied RGBA regional errors."""
from pathlib import Path
import json
import sys
import numpy as np
from scipy.ndimage import gaussian_filter


def luma(rgb):
    x = rgb[..., :3].astype(np.float64).clip(0,1)
    x = np.where(x<=.0031308,12.92*x,1.055*x**(1/2.4)-.055)
    return x[...,0]*.2126+x[...,1]*.7152+x[...,2]*.0722


def valid_ssim(x,y):
    # Stable form using residual variance and covariance.
    def g(z):
        return gaussian_filter(z,1.5,radius=5)[5:-5,5:-5]
    d = y-x
    mx,my,md = g(x),g(y),g(d)
    a = md**2/(mx**2+my**2+.01**2)
    b = np.maximum(0,g(d*d)-md**2)/(g(x*x)-mx**2+g(y*y)-my**2+.03**2)
    return a+b-a*b


def measure(key):
    w,h = map(int,key.split('_')[0].split('x'))
    def read(mode):
        return np.memmap(f"{key}_{mode}.raw",mode="r",dtype="<f4",shape=(h,w,4))
    ref,tile = read("direct"),read("tile")
    loss,worst = 0.,0.
    areas = {}
    x = np.arange(w)[None,:]
    for start in range(0,h,128):
        end = min(start+128,h)
        y = np.arange(start,end)[:,None]
        r = ref[start:end]
        err = np.abs(tile[start:end]-r).max(axis=2)
        masks = dict(edge=(x<4)|(x>=w-4)|(y<4)|(y>=h-4),
                     seam=(x%8<=1)|(x%8==7)|(y%8<=1)|(y%8==7),
                     hdr=r[...,:3].max(axis=2)>1,
                     translucent=(r[...,3]>0)&(r[...,3]<1))
        for name,mask in masks.items():
            n,s,m = areas.get(name,(0,0.,0.))
            vals = err[mask]
            areas[name] = [n+vals.size,s+float(vals.sum(dtype=np.float64)),max(m,float(vals.max(initial=0)))]
        region = slice(max(0,start-5),min(h,end+5))
        if region.stop-region.start>10:
            diff = valid_ssim(luma(ref[region]),luma(tile[region]))
            loss += float(diff.sum())
            worst = max(worst,float(diff.max()))
    return dict(meanLoss=loss/((w-10)*(h-10)),worstLoss=worst,
                regions={k:dict(count=n,meanPeak=s/n if n else None,maxPeak=m) for k,(n,s,m) in areas.items()})


if __name__=="__main__":
    for key in sys.argv[1:]:
        result = measure(key)
        print(key,result["meanLoss"],result["worstLoss"],flush=True)
        Path(key+"_detail.json").write_text(json.dumps(result,indent=2)+"\n",newline="\n")
