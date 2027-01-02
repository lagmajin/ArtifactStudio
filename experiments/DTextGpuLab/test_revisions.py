from compare_ring import *
stamp=hashlib.sha256(sp.check_output(['nvidia-smi','--query-gpu=uuid,driver_version','--format=csv,noheader'])).hexdigest()
for key,group in json.loads((folder/'results.json').read_text()).items():
    api,bits=key[:2],int(key[2:])
    d=build(api,bits,True)/'fuse'
    cache=d/('revisions-'+str(time.time_ns()))
    row=invoke(d,api,bits,identity(api)+stamp,'edit',0,cache,'revisions',True)
    assert row['sha']==group['fuse']['edit']['sha']
    assert 'stopped 1' in (d/'revisions.log').read_text()
