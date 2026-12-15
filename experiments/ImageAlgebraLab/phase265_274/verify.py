from fractions import Fraction as F
from pathlib import Path
import sys
import subprocess
import tempfile
import numpy as np


def algebra():
    # Scalar projection of premultiplied affine color and a two-sample linear filter.
    k = lambda a,b: (a+b)/2
    grade = lambda c,a: F(5,4)*c+F(1,3)*a
    for x in range(-5,6):
        for y in range(-5,6):
            p,q,a,b,m = F(x,7),F(y,13),F(1,2),F(1,4),F(3,4)
            assert k(grade(p,a),grade(q,b))==grade(k(p,q),k(a,b))
            assert grade(m*p,m*a)==m*grade(p,a)
    assert k(F(1)*1,F(0)*0)!=k(F(1),F(0))*k(F(1),F(0))
    assert k(k(F(0),F(1)),k(F(1),F(0)))!=F(1)
    # Round-off alone invalidates the real-valued interchange for FP32.
    x=np.float32(2**24)
    y=np.float32(-2**24)
    one=np.float32(1)
    assert ((x+one)+(y+one))*np.float32(.5)!=(x+y)*np.float32(.5)+one


def oracle(p,m,d):
    h,w=m.shape
    r,g,b,a=p.transpose(2,0,1)
    data=np.stack([(1.25*r-.125*g)+.25*a,(.25*r+.75*g)-.125*a,
                   (.5*g+.625*b)+.0625*a,a],axis=-1)*m[...,None]
    for axis in (1,0):
        total=np.zeros_like(data)
        for i,k in enumerate([1,8,28,56,70,56,28,8,1]):
            total+=np.take(data,np.arange(data.shape[axis])+i-4,axis=axis,mode='clip')*np.float32(k)
        data=total*np.float32(1/256)
    y,x=np.indices((h,w),dtype=np.float32)
    u=np.clip(x+d[...,0],0,w-1)
    v=np.clip(y+d[...,1],0,h-1)
    left,top=u.astype(int),v.astype(int)
    right,bottom=np.minimum(left+1,w-1),np.minimum(top+1,h-1)
    def mix(a,b,t):
        return a+t[...,None]*(b-a)
    dx=u-np.floor(u)
    return mix(mix(data[top,left],data[top,right],dx),
               mix(data[bottom,left],data[bottom,right],dx),v-np.floor(v))


def check(exe):
    algebra()
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([Path(exe).resolve(),'oracle'],cwd=tmp,check=True)
        data=np.fromfile(Path(tmp)/'vectors.bin',np.float32).reshape(12,11,39*51)
        for frame in data:
            flat=frame.ravel()
            n=39*51
            p=flat[:4*n].reshape(39,51,4)
            m=flat[4*n:5*n].reshape(39,51)
            d=flat[5*n:7*n].reshape(39,51,2)
            got=flat[7*n:].reshape(39,51,4)
            np.testing.assert_array_equal(oracle(p,m,d).view(np.uint32),got.view(np.uint32))
    print('12 oracle frames exact; rational identities and counterexamples passed')


if __name__=='__main__':
    check(sys.argv[1])
