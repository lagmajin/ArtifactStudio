"""Independent numeric check for the 4K procedural blend fixture."""
import json,hashlib
import numpy as np
from pathlib import Path

def oracle(bits,phase,order='nmso'):
    k=np.arange(3840+2160*17)
    a=np.where(k%4==3,1.,k%4/4.).astype('f4')[:,None]
    rgb=np.column_stack([(k%2048-256)/256.,(k%257-128)/128.,(k%509)/128.]).astype('f4')
    v=np.column_stack([rgb*a,a])
    for i,op in enumerate(order):
        u=k+13+31*i
        sa=(u%5).astype('f4')[:,None]*.25*[.5,.75,1.][phase]
        s=np.column_stack([((u%128)-16)/64.,(u%17)/16.,(u%31)/16.]).astype('f4')
        b,ba=v[:,:3],v[:,3:]
        if op=='n':blend=ba*s
        if op=='m':blend=b*s
        if op=='s':blend=b+ba*s-b*s
        if op=='o':blend=np.where(2*b<=ba,2*b*s,ba-2*(ba-b)*(1-s))
        v=np.column_stack([(1-sa)*b+sa*((1-ba)*s+blend),sa+(1-sa)*ba])
        if bits==16:
            h=v.astype('f2')
            v=np.where(abs(h)>abs(v),np.nextafter(h,np.float16(0)),h).astype('f4')
    table=v.astype('<f'+str(bits//8))
    digest=hashlib.sha256()
    for y in range(2160):
        digest.update(table[17*y:17*y+3840])
    return digest.hexdigest()

if __name__=='__main__':
    folder=Path(__file__).resolve().parents[2]/'output/d-gpu/ring'
    data=json.loads((folder/'results.json').read_text())
    for key,group in data.items():
        bits=int(key[2:])
        for phase in range(3):
            expected=oracle(bits,phase)
            for row in group.values():
                for b in ['run','ref']:
                    assert expected==row[b+str(phase)]['sha'],(key,phase,expected)
        assert oracle(bits,0,'snmo')==group['fuse']['edit']['sha']
        print(key,'numeric oracle OK')
