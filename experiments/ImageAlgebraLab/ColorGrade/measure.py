"""Build only the two grade shaders, reusing phase188's compiled probe."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import argparse

import numpy as np

here = Path(__file__).resolve().parent
root = here.parents[2]
lab = here.parent / 'phase188'
base = root / 'output/ImageAlgebraLab/phase188'
sdk = Path(os.environ['VULKAN_SDK']) / 'Bin'
os.environ['PATH'] = os.pathsep.join([str(sdk),str(root/'out/build/x64-Debug-Agent-Clang24SLOC/WinPixEventRuntime/bin/x64'),os.environ['PATH']])
out = Path(tempfile.mkdtemp(prefix='color-',dir=base.parent))
print(out,flush=True)
looks = ['neutral','exposure','saturation','hue','shoulder','combined']
parser = argparse.ArgumentParser()
parser.add_argument('--extended',action='store_true')
extended = parser.parse_args().extended
looks.extend('暖色ホワイトバランス|マゼンタ寄りのティント|黒レベル補正|シャドウ持ち上げ|中間調の明度|ハイライト減光|S字カーブ|符号付きガンマ|対数圧縮|フィルム風トーンカーブ|自然な彩度|高輝度の彩度低減|赤系の選択補正|緑のかぶり軽減|青系の選択補正|チャンネルミキサー|モノクロ|セピア|二色調|シャドウとハイライトの色分け|ブリーチバイパス風|ネガ反転|色域内への彩度圧縮|マット仕上げ'.split('|'))
source = (here/('Extended.hlsl' if extended else 'Color.hlsl')).read_text()
cases = range(6,len(looks)) if extended else range(6)
large = [15,16,28] if extended else [5]
for look,w,h,n in [(i,3840,2160,20) for i in cases]+[(i,7680,4320,10) for i in large]:
    folder = out / f'{look}-{w}'
    folder.mkdir()
    for file in base.glob('*.dxil'):
        if file.name not in ('alu.dxil','alugrade.dxil'):
            shutil.copyfile(file,folder/file.name)
    for file,entry,stem,expr in [('FusedGrade','PairCS','alu','rgb'),('Grade','GradeCS','alugrade','c.rgb')]:
        template = (lab/(file+'.hlsl')).read_text()
        token = expr+'*GRADE_GAIN+GRADE_LIFT'
        if template.count(token)!=1:
            raise ValueError(file)
        code = source+'\n'+template.replace(token,'correctColor('+expr+',c.a)')
        shader = folder/(stem+'.hlsl')
        shader.write_text(code,encoding='utf-8')
        subprocess.run([sdk/'dxc.exe','-E',entry,'-T','cs_6_0','-O3','-Gis','-DSKIP=1',
                        '-DGRADE=1',f'-DLOOK={look}','-Fo',folder/(stem+'.dxil'),shader],check=True)
    exe = base/'probe.exe'
    log = folder/'gpu.log'
    with log.open('wb') as f:
        subprocess.run([exe,str(w),str(h),str(n),'0','0,8,9'],cwd=folder,stdout=f,stderr=subprocess.STDOUT,check=True)
    lines = re.sub(r'\x1b\[[0-9;]*m','',log.read_text(errors='replace')).splitlines()
    rows = [line.split()[1:] for line in lines if line.startswith('frame ')]
    if [(int(r[0]),int(r[1])) for r in rows]!=[(j,i) for j in range(2) for i in range(n)]:
        raise ValueError(log)
    ms = np.array([r[2:13] for r in rows],float)[:,[0,8,9]]
    if not np.isfinite(ms).all() or ms.min()<=0:
        raise ValueError(log)
    delta = ms[:,2]-ms[:,1]
    result = dict(look=looks[look],size=[w,h],gpu=next(l for l in lines if l.startswith('gpu ')),
                  median=np.median(ms,0).tolist(),p95=np.percentile(ms,95,axis=0).tolist(),
                  saved=float(np.median(delta)),rounds=np.median(delta.reshape(2,n),axis=1).tolist(),
                  hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [exe,*folder.glob('*.dxil')]})
    (folder/'gpu.json').write_text(json.dumps(result,indent=2))
    print(folder.name,result['median'],result['saved'],flush=True)
