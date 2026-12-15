"""Summarize calibration cost separately from held-out paired frames."""
import csv
import math
import statistics as st
import sys

samples = {}
meta = {}
with open(sys.argv[1]) as f:
    for w,code,policy,cal,j,i,t in csv.reader(f):
        group = int(w),code
        key = group,int(j),int(i)
        entry = policy,float(cal)
        if key in samples or meta.setdefault(group,entry)!=entry:
            raise ValueError(key)
        if not all(0<float(x)<math.inf for x in (cal,t)):
            raise ValueError('invalid time')
        samples[key]=float(t)
if len(samples)!=144:
    raise ValueError('incomplete run')
for w in (1920,3840):
    for code in ('CM','CMBGU','CMBWBGU'):
        group=w,code
        policy,cal=meta[group]
        series=[[samples[group,j,i] for j in range(1,13)] for i in range(2)]
        avg,med,tail=([fn(s) for s in series] for fn in (st.mean,st.median,max))
        saving=avg[0]-avg[1]
        switched=policy!='control'
        payback=math.ceil(cal/saving) if switched and saving>0 else None
        print(w,code,policy,round(cal,2),
              'mean/p50/p95',*[tuple(round(x,3) for x in pair) for pair in (avg,med,tail)],
              'median %',round(100*(1-med[1]/med[0]),2) if switched else 'same kernel',
              'payback',payback,'net12ms',round(12*saving-cal,2),
              'candidate',switched and med[1]<med[0] and tail[1]<=1.1*tail[0])
