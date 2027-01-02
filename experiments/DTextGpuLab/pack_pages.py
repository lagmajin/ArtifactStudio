import json,time,hashlib
from pathlib import Path
import numpy as np
root=Path(__file__).resolve().parents[2]/'output/d-gpu'
dest=root/'paged'
dest.mkdir(exist_ok=True)
def pack():
    src=root/'adaptive'
    start=time.perf_counter()
    manifest=json.loads((src/'inputs.json').read_text())
    assert len(set(manifest.values()))==100
    for name,digest in manifest.items():
        with (src/name).open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==digest
    checked=time.perf_counter()
    for n in range(20):
        with (dest/f'page{n}.raw').open('wb') as out:
            for i in range(88 if n else 0,100):
                a=np.memmap(src/f'input{i}.raw','<f2','r',shape=(2160,3840,4))
                q=(i+n)%28
                x,y=(q%7)*512,(q//7)*512
                out.write((a[y:y+512,x:x+512] if i else a).tobytes())
                del a
    (dest/'packing.json').write_text(json.dumps(dict(check=checked-start,pack=time.perf_counter()-checked,inputs=manifest),indent=2))
if __name__=='__main__':pack()
