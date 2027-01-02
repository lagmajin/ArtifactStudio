from pathlib import Path
import json,hashlib
import cv2
import numpy as np
folder=Path(__file__).resolve().parents[2]/'output/d-gpu/adaptive'
folder.mkdir(exist_ok=True)
src=folder.parent/'tiles'
def fixtures():
    if not all((src/f"input{i}.raw").exists() for i in range(5)):
        from compare_tiles import fixtures as make_sources
        make_sources()
    tex=[np.fromfile(src/f'input{i}.raw','<f2').reshape(1024,1024,4).astype('f4') for i in range(5)]
    manifest={}
    for i in range(100):
        y,x=(i*83)%320,(i*139)%128
        a=tex[i%4][y:y+704,x:x+896].copy() if i else tex[0].copy()
        a[:,:,:3]*=.7+i*.006
        if i:a*=cv2.resize(tex[4][:,:,0],(896,704))[:,:,None]
        a=cv2.resize(a,(3840,2160),interpolation=cv2.INTER_LINEAR).astype('<f2')
        path=folder/f'input{i}.raw'
        a.tofile(path)
        manifest[path.name]=hashlib.sha256(a).hexdigest()
        if i%10==9:print(i+1,flush=True)
    assert len(set(manifest.values()))==100
    (folder/'inputs.json').write_text(json.dumps(manifest,indent=2))
if __name__=='__main__':fixtures()
