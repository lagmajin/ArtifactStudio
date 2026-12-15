import csv
import math
import statistics as st
import sys


def read(path):
    values={}
    with open(path,newline='') as stream:
        for row in csv.DictReader(stream):
            w,k,m,r,f,i,init,t,b,snap=row.values()
            key=int(w),k,int(m),int(r),int(f),int(i)
            if key in values or not 0<float(t)<math.inf or not 0<=float(init)<math.inf:
                raise ValueError(row)
            values[key]=(float(t),float(init),int(b),int(snap))
    if len(values)!=700:
        raise ValueError('incomplete benchmark')
    for w in (1920,3840):
        for k,m,r in [('CMBW',1,4),('CMBWBGU',2,4),('CMBWBGU',0,4),
                      ('MCWUBWG',3,19),('CMBGU',1,4)]:
            out=[]
            for mode in range(3 if 'W' in k else 2):
                rows=[values[w,k,m,r,f,mode] for f in range(25)]
                if len({v[1:] for v in rows})!=1:
                    raise ValueError('storage changed')
                ms=sorted(v[0] for v in rows[1:])
                out.append((rows[0][1],rows[0][0],st.mean(ms),st.median(ms),
                            ms[math.ceil(.95*len(ms))-1],*rows[0][2:]))
            yield w,k,m,out


if __name__=='__main__':
    for w,k,m,out in read(sys.argv[1]):
        print(w,k,m,'setup first mean median p95 scratch map gain candidate')
        for a in out:
            print(*(round(x,3) for x in a),round(100*(1-a[3]/out[0][3]),2),
                  a[3]<out[0][3] and a[4]<out[0][4])
