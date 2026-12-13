"""Additional display-space diagnostic on nonidentical variants."""
from pathlib import Path
import sys
import json
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from detail import valid_ssim,luma

def compare(key,folder,ref,alt):
    w,h = map(int,key.split("_")[0].split("x"))
    def read(mode):
        return np.memmap(folder/f"{key}_{mode}.raw",mode="r",dtype="<f4",shape=(h,w,4))
    x,y=read(ref),read(alt)
    total,worst,count=0.,0.,0
    for j in range(5,h-5,128):
        region=slice(j-5,min(j+128,h-5)+5)
        loss=valid_ssim(luma(x[region]),luma(y[region]))
        total+=float(loss.sum())
        worst=max(worst,float(loss.max()))
        count+=loss.size
    assert count==(w-10)*(h-10)
    return dict(meanSSIM=1-total/count,minimumSSIM=1-worst,loss=total/count)

out={}
for a in (8,64):
    key=f"3840x2160_{a}"
    out[key+"_fFrozen"]=compare(key,Path("."),"fRef","fFrozen")
out["3840x2160_64_ramp_gSep"]=compare("3840x2160_64",Path("wide/ramp"),"gRef","gSep")
print(out)
Path("display.json").write_text(json.dumps(out,indent=2)+"\n",newline="\n")
