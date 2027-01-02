"""Compare PSO cache states in fresh processes while leaving the driver cache intact."""
from compare_ring import *

def main():
    device=sp.check_output(['nvidia-smi','--query-gpu=uuid,driver_version','--format=csv,noheader'])
    report=json.loads((folder/'results.json').read_text())
    measurements={}
    for key,group in report.items():
        api,bits=key[:2],int(key[2:])
        identity_key=identity(api)+hashlib.sha256(device).hexdigest()
        d=folder/key/'fuse'
        scratch=d/('pairs-'+str(time.time_ns()))
        scratch.mkdir()
        # Prime the bytecode cache without creating a pipeline.
        invoke(d,api,bits,identity_key,'prepare',0,scratch,'warm-seed')
        cache=scratch/'persisted'
        cache.mkdir()
        for f in scratch.glob('*.blob'):shutil.copyfile(f,cache/f.name)
        invoke(d,api,bits,identity_key,'run',0,cache,'prime')
        pairs=measurements[key]=[]
        for i in range(3):
            pair={}
            empty=scratch/str(i)
            empty.mkdir()
            for f in scratch.glob('*.blob'):shutil.copyfile(f,empty/f.name)
            for label in (['miss','hit'] if i%2==0 else ['hit','miss']):
                row=invoke(d,api,bits,identity_key,'run',0,cache if label=='hit' else empty,label+str(i))
                assert row['hits']==2 and row['restored']==(2 if label=='hit' else 0)
                assert row['sha']==group['fuse']['run0']['sha']
                pair[label]=row
            pairs.append(pair)
        (folder/'pairs.json').write_text(json.dumps(measurements,indent=2)+'\n')
if __name__=='__main__':main()
