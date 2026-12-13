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
assert stage in (21,22,23)

def oracle(c,a):
    if stage==21:
        z=c-.5*uniform_filter(c,size=(3,3,1),mode="wrap")+.5*uniform_filter(c,size=(5,5,1),mode="wrap")
    else:
        m=c.max(axis=-1,keepdims=True)
        z=c*np.clip((m-.65)/np.maximum(m,1e-6),0,1)
        for _ in range(stage-21):
            z=np.maximum(0,uniform_filter(z,size=(5,5,1),mode="wrap")*[1.08,1,.93])
            z=z*a/np.maximum(z+a,1e-6)
    return np.concatenate((z,a),axis=2)

names="reference direct hand generated".split() if stage==21 else list(json.loads(Path("plans.json").read_text()))
report={}
for s in range(7):
    rgb,alpha=fixture(s)
    peaks={name:[0.,0.] for name in names}
    for t in (0,17,59):
        pos=((y-t)%h,(x-3*t-5*((y&8)!=0))%w)
        expected=oracle(rgb[pos],alpha[pos])
        for name in peaks:
            out=np.fromfile(f"{s}/{name}-{t}.raw",dtype="<f4").reshape(h,w,4)
            err=np.abs(out-expected)
            r,a=float(err[...,:3].max()),float(err[...,3].max())
            assert r<=2**-10 and a==0,(stage,s,t,name,r,a)
            peaks[name]=[max(peaks[name][0],r),max(peaks[name][1],a)]
    report[s]=peaks
Path("oracle.json").write_text(json.dumps(report,indent=2)+"\n",newline="\n")
