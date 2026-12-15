import csv
import math
import statistics as st
import sys


def read(path):
    samples={}
    with open(path,newline='') as stream:
        for row in csv.DictReader(stream):
            w,side,f,setup,a,b,rows,write,work=row.values()
            key=int(side),int(f)
            if int(w)!=3840 or key in samples or not all(0<float(t)<math.inf for t in (setup,a,b)):
                raise ValueError(row)
            samples[key]=float(setup),float(a),float(b),int(rows),int(write),int(work)
    if len(samples)!=200:
        raise ValueError('trial count')
    for side in (1,16,64,128,256,512,1024,3840):
        values=[samples[side,f] for f in range(1,25)]
        if len({v[3:] for v in values})!=1:
            raise ValueError('unexpected area')
        def stats(col):
            times=sorted(v[col] for v in values)
            return st.mean(times),st.median(times),times[22]
        yield side,values[0][0],stats(1),stats(2),*values[0][3:]


if __name__=='__main__':
    for side,setup,a,b,rows,write,work in read(sys.argv[1]):
        print(side,round(setup,2),*(round(x,4) for x in (*a,*b)),
              rows,write,work,round(a[1]/b[1],2))
