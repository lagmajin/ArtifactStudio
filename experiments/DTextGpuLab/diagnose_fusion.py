"""Run the original graph up to each intermediate and repeat noisy launches."""
from compare_fusion import *

def main():
    report=json.loads((folder/'results.json').read_text())
    extra={}
    for key,rows in report.items():
        api,bits=key[:2],int(key[2:])
        base=folder/key
        for name,r in rows.items():
            per_run=np.median(np.reshape(r['ms'],(3,24)),axis=1)
            if max(per_run)<1.5*min(per_run):continue
            fused=name.endswith('fuse')
            d=base/('fuse' if fused else 'split')
            backend='ref' if name.startswith('ref') else 'single'
            extra[key+name]=[]
            for i in range(3):
                times,mem,digest=execute(d,api,bits,backend,backend+'repeat'+str(i),2 if fused else 6)
                if digest!=r['sha256']:raise ValueError(name)
                extra[key+name].append(times)
                print(key,name,np.median(times),flush=True)
        if bits==32:
            d=base/'split'
            for length in range(1,6):
                execute(d,api,bits,'single','prefix'+str(length),length+1,True)
                extra[key+str(length)]=verify(d,bits,'cegka'[:length])
    (folder/'diagnostics.json').write_text(json.dumps(extra,indent=2)+'\n')

if __name__=='__main__':main()
