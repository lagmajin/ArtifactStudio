from compare_live import dxc,identity
from test_draw import *
import hashlib,time,json
folder=out.parent/'animation'
folder.mkdir(exist_ok=True)
def build(api,bits,check=False):
    d=folder/(api+str(bits))
    d.mkdir(exist_ok=True)
    flags=['-d-version='+v for v in ['Animation','Layers','Ring','Live','Fusion','AsyncHDR','HDR',api.upper()]+(['Half'] if bits==16 else [])+(['CheckGPU'] if check else [])]
    run(ldc,'-O2','-singleobj',*flags,'-of='+str(d/('check.exe' if check else 'ring.exe')),
        *[lab/(m+'.d') for m in ['ring','persistent','shadercache','compute',api,'tex'+api,'asynchdr','hdrpool','residency']],
        'dxgi.lib','d3d12.lib' if api=='dx' else sdk/'Lib/vulkan-1.lib',cwd=d)
    return d
def field(log,k):
    return float(re.search(k+r' ([0-9.]+)',log)[1])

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
    reference(fusion=True,live=True,ring=True,layers=True,animation=True)
    for bits in (16,32):
        for api in ('dx','vk'):
            build(api,bits)
            build(api,bits,True)

def invoke(d,api,bits,n,cache,mode):
    ref=mode.startswith('ref')
    capture=mode.endswith('capture')
    opts=env.copy()
    opts['LAB_SHADER_CACHE']=str(cache)
    opts.pop('VK_INSTANCE_LAYERS',None)
    if capture and api=='vk' and not ref:
        opts.update(VK_INSTANCE_LAYERS='VK_LAYER_KHRONOS_validation',VK_LAYER_VALIDATE_SYNC='1')
    key=identity(api)+sp.check_output(['nvidia-smi','--query-gpu=uuid,driver_version','--format=csv,noheader']).decode().strip().replace(' ','')
    cmd=[folder/'reference.exe',api,str(bits),str(n),str(int(capture))] if ref else [
        d.parent/('check.exe' if capture else 'ring.exe'),dxc(api),key,mode,'0',str(n)]
    r=sp.run(cmd,cwd=d,env=opts,capture_output=True,timeout=150)
    log=(r.stdout+r.stderr).decode(errors='replace')
    (d/(mode+'.log')).write_text(log,encoding='utf8')
    if r.returncode or any(x in log for x in ['VUID-','SYNC-HAZARD','Validation Error','Diligent Engine: ERROR']):
        raise RuntimeError(d,mode,r.returncode,log[:600],log[-350:])
    if mode=='prepare':return field(log,'dxc')
    row=dict(pso=field(log,'pso'),local=field(log,'local')/2**20)
    if capture:
        hashes=[]
        for j in range(12):
            path=d/f'{j}.raw'
            assert path.stat().st_size==3840*2160*4*(bits//8)
            with path.open('rb') as f:hashes.append(hashlib.file_digest(f,'sha256').hexdigest())
            if mode=='capture' and d.name.endswith('dirty'):
                a=np.memmap(path,'<f'+str(bits//8),'r',shape=(2160,3840,4))
                assert np.isfinite(a).all()
                b=a[::5,::5,:3].astype('f4').clip(0)
                cv2.imwrite(str(d/f'frame{j}.png'),np.rint((b/(1+b))**(1/2.2)*255).astype('u1')[:,:,::-1])
                del a
            path.unlink()
        assert hashes[4]==hashes[5] and len(set(hashes))==11
        return hashes
    row['gpu']=[float(v) for v in re.findall(r'gpu_ms ([0-9.]+)',log)]
    assert len(row['gpu'])==24 and min(row['gpu'])>0
    print(d.parent.name,d.name,mode,round(np.median(row['gpu']),4),row['local'],flush=True)
    return row

def main():
    run(ldc,'-O2','-singleobj','-J'+str(lab),'-of='+str(folder/'gen.exe'),lab/'animation.d',cwd=folder)
    report={}
    for count,radius,bits in [(8,24,16),(8,24,32),(2,0,16),(17,2,16)]:
        expected=None
        for api in ['dx','vk']:
            base=folder/(api+str(bits))
            n=2 if radius>=3 else 1
            cache=base/('cache-'+str(time.time_ns()))
            for variant in ('full','dirty'):
                d=base/f'{count}_{radius}_{variant}'
                d.mkdir(exist_ok=True)
                for i in range(6):
                    path=d/f'input{i}.raw'
                    if not path.exists():os.link(folder/path.name,path)
                run(folder/'gen.exe',','.join(str(i%4) for i in range(count-1)) or '-',str(radius),str(bits),variant,cwd=d)
                row=report[base.name+'_'+d.name]={}
                row['dxc']=invoke(d,api,bits,n,cache,'prepare')
                if api=='vk':
                    for i in range(n):run(sdk/'Bin/spirv-val.exe','--target-env','vulkan1.0',d/f'{i}.bin')
                for mode in ['run','ref','ref2','run2','run3','ref3']:
                    row[mode]=invoke(d,api,bits,n,cache,'run' if mode.startswith('run') else 'ref')
                for mode in ['refcapture','capture']:
                    hashes=invoke(d,api,bits,n,cache,mode)
                    if expected is None:expected=hashes
                    if hashes!=expected:
                        raise ValueError('DIFF',base.name,d.name,mode,[i for i in range(12) if hashes[i]!=expected[i]],flush=True)
                    row[mode]=hashes
                (folder/'results.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':
    if 'build' in sys.argv:setup()
    else:main()
