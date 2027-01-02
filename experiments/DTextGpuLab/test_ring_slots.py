from compare_ring import *

def main():
    stamp=hashlib.sha256(sp.check_output(['nvidia-smi','--query-gpu=uuid,driver_version','--format=csv,noheader'])).hexdigest()
    for key,group in json.loads((folder/'results.json').read_text()).items():
        api,bits=key[:2],int(key[2:])
        d=build(api,bits,True)/'fuse'
        cache=d/('rotate-'+str(time.time_ns()))
        for i in [1,2,0]:
            mode='rotate'+str(i)
            row=invoke(d,api,bits,identity(api)+stamp,mode,0,cache,mode,True)
            assert row['sha']==group['fuse']['run'+str(i)]['sha']
if __name__=='__main__':main()
