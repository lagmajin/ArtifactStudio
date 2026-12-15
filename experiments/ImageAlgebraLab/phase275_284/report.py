import csv
import math
import statistics
import sys

data = {}
plans = {}
with open(sys.argv[1]) as f:
    for w, code, j, mode, steps, peak, ms in csv.reader(f):
        key = int(w), code, int(mode)
        t = float(ms)
        plan = steps.strip(), int(peak)
        if not (0 < t < math.inf) or plans.setdefault(key,plan) != plan:
            raise ValueError(key)
        if (*key,int(j)) in data:
            raise ValueError('duplicate')
        data[*key,int(j)] = t
if len(data)!=144:
    raise ValueError('missing rows')
for w in (1920,3840):
    for code in ('CMBGU','CMBWBGU','CMBW'):
        for mode in (0,1):
            key = w,code,mode
            samples = [data[*key,j] for j in range(1,13)]
            med = statistics.median(samples)
            tail = max(samples)
            print(w,code,*plans[key],*(round(v,3) for v in (statistics.mean(samples),med,tail)))
            if not mode:
                baseline,limit = med,1.1*tail
            else:
                print('reduction %.2f%%' % (100*(1-med/baseline)), 'candidate',med<baseline and tail<=limit)
