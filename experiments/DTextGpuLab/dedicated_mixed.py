"""Compare a separate Vulkan compute family, with exclusive resources per family."""
from compare_mixed import *

def main():
    base=json.loads((folder/'results.json').read_text())
    results={}
    for bits in [16,32]:
        key='vk'+str(bits)
        d=folder/key
        results[key]={}
        for check,trace in [(True,False),(False,False),(False,True)]:
            build(d,'vk',bits,check,trace,True)
            for name in ['dualF','dual2']:
                row=results[key].setdefault(name,dict(gpu=[],wall=[],local=[],lower=[]))
                for i in range(1 if check or trace else 2):
                    label=f'family-{name}-{check}-{trace}-{i}'
                    gpu,wall,mem,digest=execute(d,'vk',bits,*cases[name],label,check,trace,True)
                    if digest!=base[key][name]['sha256']:raise ValueError(label)
                    if trace:
                        log=(d/(label+'.log')).read_text()
                        spans=np.array([list(map(float,v.split())) for v in re.findall('spans ([0-9. ]+)',log)])
                        if spans.shape!=(24,2) or not (spans>0).all():raise ValueError(label)
                        row['lower']=np.maximum(0,spans.sum(axis=1)-np.asarray(gpu)*2).tolist()
                    elif not check:
                        row['gpu'].extend(gpu)
                        row['wall'].extend(wall)
                        row['local'].append(mem)
                    print(key,label,np.median(gpu),flush=True)
        (folder/'dedicated.json').write_text(json.dumps(results,indent=2)+'\n')
if __name__=='__main__':main()
