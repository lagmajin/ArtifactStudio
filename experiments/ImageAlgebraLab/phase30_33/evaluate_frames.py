"""Offline comparisons. Small readbacks use submission order, including seeks."""
from pathlib import Path
import numpy as np
import sys, json, hashlib, ast
from scipy.ndimage import uniform_filter
lab=Path(__file__).resolve().parent
sys.path.insert(0,str(lab.parent/"phase6"))
from evaluate import display,valid_ssim

h,w=131,257
y,x=np.indices((h,w))
# Reuse only the fixture constructor. The rest of phase14 is an executable.
src=lab.parent/"phase14/oracle.py"
fixture_def=next(n for n in ast.parse(src.read_text()).body if isinstance(n,ast.FunctionDef) and n.name=="fixture")
exec(compile(ast.Module(body=[fixture_def],type_ignores=[]),str(src),"exec"))

def oracle(rgb,alpha,scenario,step):
    frame=step
    slot=step%12
    if scenario==33:
        frame=[0,1,40,40,41,42,43,44,8,9,10,11][slot]
    left=frame*11%(w-w//2+1)
    top=frame*3%(h-h//2+1)
    mask=(x>=left)&(x<left+w//2)&(y>=top)&(y<top+h//2)
    if scenario==33 and slot in (6,7):
        mask[:]=False
    v=np.concatenate((rgb,alpha),axis=2)
    q=.375 if scenario==30 else (frame%17)/16
    fg=np.stack((.2+((x+3*y)%37)/36,np.full_like(x,2*q,dtype=float),np.full_like(x,.75,dtype=float),np.ones_like(x)),axis=2)
    v[mask]=.625*fg[mask]+.375*v[mask]
    if scenario==32:
        v[...,:3]+=frame%13/64*v[...,3:]
    z=uniform_filter(v,size=(5,5,1),mode="nearest")
    z[...,:3]*=1.23 if scenario==33 and slot>=5 else .73
    return z

def evaluate(stage,scene):
    integrated=stage>=34
    scenario=stage-4 if integrated else stage
    folder=Path(str(stage),str(scene))
    names=("whole two partial envelope copy" if integrated else "bounds regions diff copy").split()
    rgb,alpha=fixture(scene)
    digest=hashlib.sha256()
    peaks=dict(rgb=0.,alpha=0.,temporalRGB=0.,seamRGB=0.,display=0.,ssimLoss=0.)
    seam=(x%16==0)|(x%16==15)|(y%16==0)|(y%16==15)
    history=None
    count=0
    sse=0.
    cpu=[0.,0.]
    for step in range(60):
        raw=(folder/f"reference-{step}.raw").read_bytes()
        digest.update(raw)
        ref=np.frombuffer(raw,dtype="<f4").reshape(h,w,4)
        assert np.isfinite(ref).all()
        for name in names:
            assert (folder/f"{name}-{step}.raw").read_bytes()==raw,(stage,scene,name,step)
        if step in (0,1,2,3,5,6,7,8,10,17,59):
            err=np.abs(ref-oracle(rgb,alpha,scenario,step))
            cpu=[max(cpu[0],float(err[...,:3].max())),max(cpu[1],float(err[...,3].max()))]
            assert cpu[0]<=2**-10 and cpu[1]<=2**-20,(stage,scene,step,cpu)
        if integrated:
            prior=Path("../phase30_33",str(scenario),str(scene),f"reference-{step}.raw")
            assert prior.read_bytes()==raw,(stage,scene,step)
            continue
        bad=(folder/f"nohalo-{step}.raw").read_bytes()
        out=np.frombuffer(bad,dtype="<f4").reshape(h,w,4)
        assert np.isfinite(out).all()
        e=out.astype(float)-ref
        z=np.abs(e[...,:3])
        if history is not None:
            peaks["temporalRGB"]=max(peaks["temporalRGB"],float(np.abs(e[...,:3]-history).max()))
        history=e[...,:3]
        if raw==bad: continue
        count+=1
        sse+=float((z*z).sum())
        peaks["rgb"]=max(peaks["rgb"],float(z.max()))
        peaks["alpha"]=max(peaks["alpha"],float(np.abs(e[...,3]).max()))
        peaks["seamRGB"]=max(peaks["seamRGB"],float(z[seam].max()))
        for bg in (0,1):
            for scale in (1.,1/64):
                a,b=display(ref,bg,scale),display(out,bg,scale)
                peaks["display"]=max(peaks["display"],float(np.max(np.abs(a-b))))
                if bg==0 and scale==1:
                    luma=np.array([.2126,.7152,.0722])
                    peaks["ssimLoss"]=max(peaks["ssimLoss"],float(valid_ssim(a@luma,b@luma).mean()))
    result=dict(identical=names,cpuMax=cpu,referenceSHA=digest.hexdigest())
    if not integrated:
        result["nohalo"]=dict(mismatchFrames=count,peaks=peaks,
            psnr=float(10*np.log10(64**2*60*h*w*3/sse)) if sse else "inf")
    return result

if __name__=="__main__":
    for stage in map(int,sys.argv[1:]):
        records={i:evaluate(stage,i) for i in range(7)}
        print(stage,records[1],flush=True)
        Path(str(stage),"quality.json").write_text(json.dumps(records,indent=2)+"\n",newline="\n")
