"""Independent double precision 2-D kernels. Run under a stage output folder."""
import json,sys
from pathlib import Path
import numpy as np
from scipy.ndimage import correlate,maximum_filter,minimum_filter
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"phase14"))
# Load only the v7 fixture constructor, avoiding phase14's top-level test.
import ast
src=Path(sys.path[0],"oracle.py")
fixture_def=next(n for n in ast.parse(src.read_text()).body if isinstance(n,ast.FunctionDef) and n.name=="fixture")
h,w=131,257
y,x=np.indices((h,w))
exec(compile(ast.Module(body=[fixture_def],type_ignores=[]),str(src),"exec"))
stage=int(Path.cwd().name)
assert stage in (15,16,17)

def blur(c,k):
    kernel=np.outer(k,k)
    return correlate(c,kernel[...,None]/kernel.sum(),mode="wrap")

def oracle(c,a):
    if stage==16:
        m=np.clip(c[...,1],0,1)
        hi=maximum_filter(m,size=7,mode="wrap")
        lo=minimum_filter(m,size=7,mode="wrap")
        return np.stack([hi-m,m-lo,lo,hi],axis=2)
    src=c
    if stage==17:
        peak=c.max(axis=2,keepdims=True)
        src=c*np.clip((peak-.65)/np.maximum(peak,1e-6),0,1)
    near=blur(src,[1,2,1])
    far=blur(src,[1,6,15,20,15,6,1])
    if stage==15:
        z=(1-a)*c+a*(.375*near+.625*far)
    else:
        z=np.maximum(0,(c+a*(.35*near+.18*far))*[1.08,1,.93])
        z=z*a/np.maximum(a+z,1e-6)
    return np.concatenate((z,a),axis=2)

report={}
for s in range(7):
    rgb,alpha=fixture(s)
    peaks={name:[0.,0.] for name in ("reference","direct","ordered","factor")}
    for t in (0,17,59):
        pos=((y-t)%h,(x-3*t-5*((y&8)!=0))%w)
        expected=oracle(rgb[pos],alpha[pos])
        for name in peaks:
            out=np.fromfile(f"{s}/{name}-{t}.raw",dtype="<f4").reshape(h,w,4)
            err=np.abs(out-expected)
            r,a=float(err[...,:3].max()),float(err[...,3].max())
            assert r<=2**-10 and a<=2**-20,(stage,s,t,name,r,a)
            peaks[name]=[max(peaks[name][0],r),max(peaks[name][1],a)]
    report[s]=peaks
Path("oracle.json").write_text(json.dumps(report,indent=2)+"\n",newline="\n")
