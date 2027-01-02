from compare_live import dxc,identity
from test_draw import *
import hashlib,time,json
folder=out.parent/'tiles'
folder.mkdir(exist_ok=True)
def build(api,bits,check=False):
    d=folder/(api+str(bits))
    d.mkdir(exist_ok=True)
    flags=['-d-version='+v for v in ['Tiles','Animation','Layers','Ring','Live','Fusion','AsyncHDR','HDR',api.upper()]+(['Half'] if bits==16 else [])+(['CheckGPU'] if check else [])]
    run(ldc,'-O2','-singleobj',*flags,'-of='+str(d/('check.exe' if check else 'ring.exe')),
        *[lab/(m+'.d') for m in ['tilehash','ring','persistent','shadercache','compute',api,'tex'+api,'asynchdr','hdrpool','residency']],
        'bcrypt.lib','dxgi.lib','d3d12.lib' if api=='dx' else sdk/'Lib/vulkan-1.lib',cwd=d)
    return d
def field(log,k):
    return float(re.search(r'(?<!new)'+k+r' ([0-9.]+)',log)[1])

import cv2

def fixtures():
    src=lab.parent/'CompositionViewportRayTracing/third_party'
    paths=[src/f'PolyHaven/{k}/textures/{k}_diff_1k.jpg' for k in ['portable_generator','mid_century_lounge_chair']]
    paths+=[src/f'Khronos/importable/{k}/{k}_image_0.png' for k in ['Avocado','MetalRoughSpheres']]
    y,x=np.ogrid[-512:512,-512:512]
    manifest={}
    for i in range(6):
        img=np.ones((1024,1024,4),dtype='f4')
        if i<4:
            raw=cv2.imread(str(paths[i]),cv2.IMREAD_COLOR)
            rgb=cv2.resize(raw,(1024,1024),interpolation=cv2.INTER_AREA)[:,:,::-1].astype('f4')/255
            rgb=np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
            img[:,:,:3]=rgb*[3.,5.,3.,4.][i]-.025
            if i>=2:img[:,:,3]=np.clip((477-np.sqrt(x*x+y*y))/32,0,1)
            img[:,:,:3]*=img[:,:,3:]
            manifest[str(paths[i].relative_to(src))]=hashlib.sha256(paths[i].read_bytes()).hexdigest()
        elif i==4:
            img[:,:,0]=np.clip((458-np.sqrt(x*x+y*y))/40,0,1)
        else:
            img[:,:,3]=np.clip(.5+np.sin(x/42+y/83)*.8,0,1)
        dest=folder/f'input{i}.raw'
        img.astype('f2').tofile(dest)
        manifest[dest.name]=hashlib.sha256(dest.read_bytes()).hexdigest()
    (folder/'inputs.json').write_text(json.dumps(manifest,indent=2)+'\n')

def setup():
    fixtures()
    reference(fusion=True,live=True,ring=True,layers=True,animation=True,tiles=True)
    for bits in (16,):
        for api in ('dx','vk'):
            build(api,bits)
            build(api,bits,True)


if 'build' in sys.argv:setup()
def invoke(d,api,kind,cache):
    ref=kind.startswith('ref')
    capture='capture' in kind
    opts=env.copy()
    opts['LAB_SHADER_CACHE']=str(cache)
    opts.pop('VK_INSTANCE_LAYERS',None)
    if capture and api=='vk' and not ref:
        opts.update(VK_INSTANCE_LAYERS='VK_LAYER_KHRONOS_validation',VK_LAYER_VALIDATE_SYNC='1')
    tile=int(d.name=='tile')
    key=identity(api)+sp.check_output(['nvidia-smi','--query-gpu=uuid,driver_version','--format=csv,noheader']).decode().strip().replace(' ','')
    cmd=[folder/'reference.exe',api,'16',str(2+tile),str(int(capture))] if ref else [
        d.parent/('check.exe' if capture else 'ring.exe'),dxc(api),key,'capture' if capture else 'cold' if kind=='cold' else 'run',str(tile),'2']
    logpath=d/(kind+'.log')
    with logpath.open('wb') as f:
        r=sp.run(cmd,cwd=d,env=opts,stdout=f,stderr=sp.STDOUT,timeout=600)
    log=logpath.read_text(errors='replace')
    if r.returncode or any(x in log for x in ['VUID-','SYNC-HAZARD','Validation Error','Diligent Engine: ERROR']):
        raise RuntimeError(d,kind,r.returncode,log[:450],log[-300:])
    if capture:
        hashes=re.findall(r'sha ([0-9a-f]{64})',log)
        assert len(hashes)==len(set(hashes))==300,len(hashes)
        print(api,d.name,kind,hashes[0][:10],flush=True)
        return hashes
    row=dict(pso=field(log,'pso'),newpso=field(log,'newpso'),local=[int(v)/2**20 for v in re.findall(r'local (\d+)',log)])
    if not ref:
        for name in ('dxc','delta','edit','restored'):
            row[name]=field(log,name)
    row['gpu']=[float(v) for v in re.findall(r'gpu_ms ([0-9.]+)',log)]
    assert len(row['gpu'])==300 and min(row['gpu'])>0
    print(api,d.name,kind,np.mean(row['gpu']),row['local'],flush=True)
    return row

def main():
    results=folder/'results.json'
    report=json.loads(results.read_text()) if 'resume' in sys.argv else {}
    run(ldc,'-O2','-singleobj','-J'+str(lab),'-of='+str(folder/'gen.exe'),lab/'tiles.d',cwd=folder)
    for api in ['dx','vk']:
        for variant in ['full','tile']:
            d=folder/(api+'16')/variant
            d.mkdir(exist_ok=True)
            for i in range(6):
                path=d/f'input{i}.raw'
                if not path.exists():os.link(folder/path.name,path)
            row=report.setdefault(api+variant,{})
            if 'cold' in row:continue
            row['cache']='cache-'+str(time.time_ns())
            run(folder/'gen.exe',variant,cwd=d,log=d/'plan.log')
            for mode in ['cold','ref','run','run2','ref2']:
                row[mode]=invoke(d,api,mode,d/row['cache'])
            if api=='vk':
                for i in range(3):run(sdk/'Bin/spirv-val.exe','--target-env','vulkan1.0',d/f'{i}.bin')
            results.write_text(json.dumps(report,indent=2)+'\n')
    for key,row in report.items():
        api=key[:2]
        d=folder/(api+'16')/key[2:]
        for mode in ['refcapture','capture']:
            if mode not in row:
                row[mode]=invoke(d,api,mode,d/row['cache'])
                results.write_text(json.dumps(report,indent=2)+'\n')
            expected=report['dxfull']['refcapture']
            assert row[mode]==expected,(key,mode,[i for i in range(300) if row[mode][i]!=expected[i]][:10])
if __name__=='__main__' and 'build' not in sys.argv:main()
