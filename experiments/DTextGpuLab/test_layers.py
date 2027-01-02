"""Independent premultiplied source-over oracle, raw little-endian RGBA8."""
from pathlib import Path
import subprocess
import struct
import numpy as np

rng = np.random.default_rng(473)
source = Path('cases.bin')

def check(expected, status=0):
    for backend in ['layers-dx','layers-vk']:
        dest = Path(backend+'.raw')
        proc = subprocess.run([Path(backend+'.exe').resolve(), source, backend+'.bin', dest])
        if proc.returncode != status:
            raise RuntimeError((backend,proc.returncode,status))
        if not status:
            actual = np.fromfile(dest, np.uint8).reshape(expected.shape)
            np.testing.assert_array_equal(actual, expected)
            assert np.all(actual[...,:3] <= actual[...,3:])

def image(w,h,alpha=None):
    a = rng.integers(0,256,(h,w,4),dtype=np.uint32)
    if alpha is not None:
        a[...,3] = alpha
    a[...,:3] = (a[...,:3]*a[...,3:]+127)//255
    return a

for w,h in [(1,1),(17,9),(960,540),(1920,1080)]:
    shifts = [(0,0,0),(0,0,255),(0,0,128),(-1,2,None),(w-1,h-1,64),
              (-w,0,None),(w,h,255),(0,0,None)]
    back = image(w,h,128)
    expected = []
    with source.open('wb') as f:
        f.write(struct.pack('<III',w,h,len(shifts)))
        for step,(x,y,alpha) in enumerate(shifts):
            front = image(w,h,alpha)
            f.write(struct.pack('<ii',x,y))
            if step==0:
                f.write(back.astype('u1').tobytes())
            f.write(front.astype('u1').tobytes())
            layer = np.zeros_like(front)
            if abs(x)<w and abs(y)<h:
                layer[max(y,0):min(h,h+y),max(x,0):min(w,w+x)] = front[
                    max(-y,0):min(h,h-y),max(-x,0):min(w,w-x)]
            back = layer+np.rint(back*(1-layer[...,3:]/255.)).astype(np.uint32)
            expected.append(back.astype('u1'))
    check(np.stack(expected))
    print(w,h,'8 passes per backend')
for payload,code in [(b'',3),(struct.pack('<III',1921,1,1),4),
                     (struct.pack('<III',1,1,1),11),
                     (struct.pack('<IIIiiII',1,1,1,0,0,0,255),13)]:
    source.write_bytes(payload)
    check(None,code)
print('64 GPU images matched, 8 invalid input cases rejected')
