"""CPU double reference with directly constructed 2-D kernels."""
from pathlib import Path
import json
import numpy as np
from scipy.ndimage import correlate

h,w=131,257
y,x=np.indices((h,w))
k=np.array([1,4,6,4,1])/16
d=np.array([-1,-2,0,2,1])/8
def field(a,u=k,v=k):
    return correlate(a,np.outer(v,u),mode="wrap")

def fixture(s):
    band=(x%128<8 if s in (1,3) else x%16==0 if s==2 else np.full_like(x,s==4,dtype=bool))
    a=np.where(band,np.float32(.713),np.float32(1))
    r=np.where(band & (s!=3),np.float32(63.73),(x%97).astype("f")/96-.25)
    rgb=np.stack((r,((x+y)%31)/30,np.where(x%113==y%113,.91,.18)),axis=2)
    if s==5:
        rgb=np.stack((x/(w-1),y/(h-1),(x+y)/(w+h-2)),axis=2)
    if s==6:
        z=(x+y*w)[...,None].astype("uint32")+np.array([1201,827133,435577],dtype="uint32")
        z^=z>>16
        z*=np.uint32(0x7feb352d)
        z^=z>>15
        z*=np.uint32(0x846ca68b)
        z^=z>>16
        rgb=(z>>8)/16777216
    return (rgb.astype("f")*a[...,None]).astype(float),a[...,None].astype(float)

def oracle(c,a):
    l=c@np.array([.2126,.7152,.0722])
    l=l/(1+np.abs(l))
    m=np.stack([field(channel) for channel in c.transpose(2,0,1)],axis=2)
    var=np.maximum(0,field(l*l)-field(l)**2)[...,None]
    dx,dy=field(l,u=d)[...,None],field(l,v=d)[...,None]
    edge=np.minimum(1,3*np.hypot(dx,dy))
    filtered=c+(c-m)*a*(1.35*var/(var+.0025)-.75)
    return filtered*(1-.22*edge)+a*(.18*(.6*dx-.8*dy)+edge*np.array([.01,.025,.04]))

report={}
for s in range(7):
    rgb,alpha=fixture(s)
    peaks={name:0 for name in ("reference","direct","ordered","factor")}
    for t in range(60):
        pos=((y-t)%h,(x-3*t-5*((y&8)!=0))%w)
        a=alpha[pos]
        expected=oracle(rgb[pos],a)
        for name in peaks:
            out=np.fromfile(f"{s}/{name}-{t}.raw",dtype="<f4").reshape(h,w,4)
            assert np.array_equal(out[...,3:],a)
            err=float(np.abs(out[...,:3]-expected).max())
            assert err<=2**-10,(s,t,name,err)
            peaks[name]=max(peaks[name],err)
    print(s,peaks)
    report[s]=peaks
Path("oracle.json").write_text(json.dumps(report,indent=2)+"\n",newline="\n")
