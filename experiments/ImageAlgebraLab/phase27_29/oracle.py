"""Independent double precision 2-D kernels. Run under a stage output folder."""
import json,sys
from pathlib import Path
import numpy as np
from scipy.ndimage import correlate,uniform_filter
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"phase14"))
# Load only the v7 fixture constructor, avoiding phase14's top-level test.
import ast
src=Path(sys.path[0],"oracle.py")
fixture_def=next(n for n in ast.parse(src.read_text()).body if isinstance(n,ast.FunctionDef) and n.name=="fixture")
h,w=131,257
y,x=np.indices((h,w))
exec(compile(ast.Module(body=[fixture_def],type_ignores=[]),str(src),"exec"))
stage=int(Path.cwd().name)
assert stage in (27,28,29)

def oracle(c,a,t):
    d=4
    m=uniform_filter(np.concatenate((c,a),axis=2),size=(5,5,1),mode="wrap")
    warm=np.roll(m,d,axis=1)*[1,.55,.25,1]*.625
    cool=np.roll(m,-d,axis=1)*[.2,.65,1,1]*.375
    u=(x-t)%w
    band=u%4<3 if stage==28 else u%128<96
    v=np.where(band,1-1/4096 if stage==29 else 1,.25)[...,None]
    return v*[.08,.32,.7,1]+(1-v)*(warm+(1-warm[...,3:])*cool)

names="reference pixel unsafe dense skip".split()
report={}
for s in range(7):
    rgb,alpha=fixture(s)
    peaks={name:[0.,0.] for name in names}
    for t in (0,17,59):
        pos=((y-t)%h,(x-3*t-5*((y&8)!=0))%w)
        expected=oracle(rgb[pos],alpha[pos],t)
        for name in peaks:
            out=np.fromfile(f"{s}/{name}-{t}.raw",dtype="<f4").reshape(h,w,4)
            err=np.abs(out-expected)
            r,a=float(err[...,:3].max()),float(err[...,3].max())
            if name!="unsafe": assert r<=2**-10 and a<=2**-20,(stage,s,t,name,r,a)
            peaks[name]=[max(peaks[name][0],r),max(peaks[name][1],a)]
    report[s]=peaks
Path("oracle.json").write_text(json.dumps(report,indent=2)+"\n",newline="\n")
