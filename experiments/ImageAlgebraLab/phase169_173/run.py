"""A/B alternation: exact damage, detection cost, and full redraw."""
import os
from pathlib import Path
import json
import re
import subprocess
import cv2
import numpy as np

root=Path(__file__).resolve().parents[3]
os.chdir(root/'output/ImageAlgebraLab/phase169_173')
os.environ['PATH']=str(root/'out/build/x64-Debug-Agent-Clang24SLOC/WinPixEventRuntime/bin/x64')+';'+os.environ['VULKAN_SDK']+'/Bin;'+os.environ['PATH']
results={}
for w,h,cases in [(257,131,[7,0,1,6]),(3840,2160,[1,5,6,0,2,8,9,10,3,4])]:
    for case in cases:
        key=f'{w}-{case}'
        log=Path(key+'.log')
        with log.open('wb') as f:
            subprocess.run(['./probe.exe',str(w),str(h),'20' if w>257 else '0',str(case)],stdout=f,check=True)
        text=re.sub(r'\x1b\[[0-9;]*m','',log.read_text(errors='replace'))
        y,x=np.ogrid[:h,:w]
        if case>=8:
            pct=20+case*5
            edits=(x<w*pct//100)&(y<h*pct//100)
        elif case<=4:
            edits=(x<w*case//4)&(y<h*case//4)
        elif case<=6:
            step=4 if case==5 else 16
            edits=(x%step==0)&(y%step==0)
        else:
            edits=((x==w-1)&(y==h-1))|((x==15)&(y==16))
        assert int(re.search(r'changed (\d+)',text)[1])==edits.sum()
        tiles=np.pad(edits,((0,-h%16),(0,-w%16))).reshape((h+15)//16,16,(w+15)//16,16).any(axis=(1,3))
        active=cv2.dilate(tiles.astype(np.uint8),np.ones((3,3),np.uint8))
        a,b=[np.memmap(n+'.bin',np.float32,'r',shape=(h,w,4)) for n in 'AB']
        assert all(np.isfinite(t).all() and t[:,:,3].min()>=0 and t[:,:,3].max()<=1 for t in (a,b))
        changed=(a.view(np.uint32)!=b.view(np.uint32)).any(axis=2)
        bound=cv2.dilate(edits.astype(np.uint8),np.ones((25,25),np.uint8))
        assert not np.any(changed & (bound==0))
        assert bool(changed.any())==bool(edits.any())
        result=dict(input=float(edits.mean()),output=float(changed.mean()),tiles=float(active.mean()))
        if case in (1,7):
            def pair(z):
                z=z.astype(np.uint8)*255
                return np.hstack([cv2.resize(z,(480,270),interpolation=cv2.INTER_AREA),
                                  cv2.resize(z[max(0,h//4-32):h//4+32,max(0,w//4-32):w//4+32],(270,270),interpolation=cv2.INTER_NEAREST)])
            assert cv2.imwrite(key+'.png',np.vstack([pair(z) for z in (edits,changed,active.repeat(16,0).repeat(16,1)[:h,:w])]))
        del a,b
        if w>257:
            lines=[s.split()[1:] for s in text.splitlines() if s.startswith('frame ')]
            assert [(int(a),int(b)) for a,b,*_ in lines]==[(i,t) for i in range(2) for t in range(20)]
            values=np.array([s[2:] for s in lines],float)
            assert values.shape==(40,6) and np.all(values>0) and np.isfinite(values).all()
            result['p50_p95']=np.percentile(values,[50,95],axis=0).round(6).tolist()
        results[key]=result
        print(key,result,flush=True)
        Path('summary.json').write_text(json.dumps(results,indent=2)+'\n',newline='\n')
