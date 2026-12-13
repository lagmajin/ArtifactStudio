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
assert stage in (18,19,20)

def oracle(c,a):
    if stage==18:
        z=uniform_filter(c,size=(33,33,1),mode="wrap")
    elif stage==19:
        yy,xx=np.mgrid[-4:5,-4:5]
        disk=(xx**2+yy**2<=16).astype(float)
        assert disk.sum()==49
        z=correlate(c,disk[...,None]/disk.sum(),mode="wrap")
        z[...,0]=np.roll(z[...,0],2,axis=1)
        z[...,2]=np.roll(z[...,2],-2,axis=1)
    else:
        z=c-.5*uniform_filter(c,size=(3,3,1),mode="wrap")+.5*uniform_filter(c,size=(5,5,1),mode="wrap")
    return np.concatenate((z,a),axis=2)

names=("reference tile slide axes" if stage==18 else "reference direct hand generated").split()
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
