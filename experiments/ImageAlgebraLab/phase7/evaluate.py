from pathlib import Path
import json,hashlib,sys
import numpy as np
lab=Path(__file__).resolve().parent
sys.path.insert(0,str(lab.parent/"phase6"))
from evaluate import read,display,valid_ssim
import os


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def mask(scene,w):
    x=np.arange(w)
    return (x%128<8 if scene in (1,3) else x%16==0 if scene==2 else np.full(w,scene==4))


def coverage(scene,w,t):
    # Tile flags only vary by column, as verified by this fixture's generator.
    starts=np.arange(0,w,8)
    col=np.logical_or.reduceat(mask(scene,w),starts)
    q=(starts[:,None]-3*t+np.arange(-7,16))%w
    return col[q//8].any(axis=1)


def sequence(scene):
    names="reference tile first half guard adaptive color center classify convert".split()
    stats={}
    x=np.arange(257)[None,:]
    y=np.arange(131)[:,None]
    seams=(x%8==0)|(x%8==7)|(y%8==0)|(y%8==7)
    for name in names:
        if name in ("classify","convert"):
            assert all(sha(Path(f"{name}-{t}.raw"))==sha(Path(f"adaptive-{t}.raw")) for t in range(60))
            stats[name]=stats["adaptive"]
            continue
        peaks=dict(rgb=0.,alpha=0.,display=0.,temporalRGB=0.,temporalAlpha=0.,seamRGB=0.,
                   seamMotion=0.,hdr=0.,translucent=0.,ssimLoss=0.,windowLoss=0.)
        counts=dict(hdr=0,translucent=0)
        history=None
        same=True
        total=0.
        for t in range(60):
            ref=read("reference",t)
            out=read(name,t)
            assert np.isfinite(out).all()
            same &= out.tobytes()==ref.tobytes()
            # Independent oracle for full tile decisions, including odd periodic edges.
            if name in ("adaptive","color"):
                full=coverage(scene,257,t)[np.arange(257)//8]
                if scene==3 and name=="color": full[:]=False
                flags=read(f"../diag/{scene}/{name}",t)[...,0]
                assert (flags==full[None,:]).all(),(scene,name,t)
                expected=np.where(full[None,:,None],read("first",t),read(f"../diag/{scene}/center",t))
                assert np.array_equal(expected,out),(scene,name,t,np.abs(expected-out).max())
            err=out-ref
            d=np.abs(err)
            rgb=d[...,:3].max(axis=2)
            peaks["rgb"]=max(peaks["rgb"],float(rgb.max()))
            peaks["alpha"]=max(peaks["alpha"],float(d[...,3].max()))
            peaks["seamRGB"]=max(peaks["seamRGB"],float(rgb[seams].max()))
            for key,roi in (("hdr",ref[...,:3].max(axis=2)>1),("translucent",ref[...,3]<.999)):
                counts[key]+=int(roi.sum())
                peaks[key]=max(peaks[key],float(rgb[roi].max(initial=0)))
            total+=np.square(err[...,:3]).sum()
            if history is not None:
                delta=np.abs(err-history)
                peaks["temporalRGB"]=max(peaks["temporalRGB"],float(delta[...,:3].max()))
                peaks["temporalAlpha"]=max(peaks["temporalAlpha"],float(delta[...,3].max()))
                peaks["seamMotion"]=max(peaks["seamMotion"],float(delta[...,:3][seams].max()))
            history=err
            if not rgb.any() and not d[...,3].any(): continue
            for bg in (0,1):
                for scale in (1.,1/64):
                    a,b=display(ref,bg,scale),display(out,bg,scale)
                    peaks["display"]=max(peaks["display"],float(np.abs(a-b).max()))
                    if bg==0 and scale==1:
                        weights=np.array([.2126,.7152,.0722])
                        loss=valid_ssim(a@weights,b@weights)
                        peaks["ssimLoss"]=max(peaks["ssimLoss"],float(loss.mean()))
                        peaks["windowLoss"]=max(peaks["windowLoss"],float(loss.max()))
        rmse=float(np.sqrt(total/(257*131*60*3)))
        stats[name]=dict(identical=same,peaks=peaks,roiCounts=counts,rmse=rmse,
                         psnr=float(20*np.log10(64/rmse)) if rmse else "inf")
        print(scene,name,peaks["rgb"],peaks["temporalRGB"],flush=True)
    assert stats["tile"]["identical"]
    return stats


if __name__=="__main__":
    for scene in range(5):
        os.chdir(str(scene))
        stats=sequence(scene)
        Path("quality.json").write_text(json.dumps(stats,indent=2)+"\n",newline="\n")
        os.chdir("..")
