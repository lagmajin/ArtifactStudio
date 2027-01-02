from pack_pages import *
dst=root/'feedback'
dst.mkdir(exist_ok=True)
if __name__=='__main__':
    import os
    begin=time.perf_counter()
    manifest=json.loads((src:=root/'adaptive'/'inputs.json').read_text())
    assert len(set(manifest.values()))==100
    for i in range(100):
        name=f'input{i}.raw'
        raw=src.parent/name
        with raw.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==manifest[name]
        if i==0:
            if not (dst/name).exists():os.link(raw,dst/name)
            continue
        a=np.memmap(raw,'<f2','r',shape=(2160,3840,4))
        atlas=np.zeros_like(np.asarray(a))
        with (dst/f'mip{i}.raw').open('wb') as out:
            for q in range(28):
                x,y=q%7*512,q//7*512
                tile=a[y:y+512,x:x+512]
                for size,off in [(256,0),(128,256)]:
                    b=tile.astype('f4')
                    tile=((b[::2,::2]+b[::2,1::2]+b[1::2,::2]+b[1::2,1::2])*.25).astype('<f2')
                    atlas[y:y+size,x+off:x+off+size]=tile
                    out.write(tile.tobytes())
        atlas.tofile(dst/name)
    print(time.perf_counter()-begin)
