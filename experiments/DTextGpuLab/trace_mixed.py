"""Separate timing run. Only durations within each queue are subtracted."""
from compare_mixed import *

def main():
    reference_data=json.loads((folder/'results.json').read_text())
    traces={}
    for key,data in reference_data.items():
        api,bits=key[:2],int(key[2:])
        d=folder/key
        build(d,api,bits,False,trace=True)
        traces[key]={}
        for name in ['dual2','dualF']:
            label='intervals-'+name
            gpu,_,_,digest=execute(d,api,bits,*cases[name],label,trace=True)
            if digest!=data[name]['sha256']:raise ValueError((key,name))
            log=(d/(label+'.log')).read_text()
            spans=np.array([list(map(float,v.split())) for v in re.findall('spans ([0-9. ]+)',log)])
            total=np.asarray(gpu)*2
            if spans.shape!=(24,2) or not (spans>0).all():raise ValueError(label)
            lower=np.maximum(0,spans.sum(axis=1)-total)
            traces[key][name]=dict(spans_ms=spans.tolist(),batch_ms=total.tolist(),lower_ms=lower.tolist())
            print(key,name,np.median(spans,axis=0),np.median(total),np.median(lower),flush=True)
    (folder/'intervals.json').write_text(json.dumps(traces,indent=2)+'\n')

if __name__=='__main__':main()
