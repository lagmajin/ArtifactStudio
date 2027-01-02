"""Run from the repository root with python -B experiments/EffectPcmLab/wide.py."""
import csv
from build import Path, lab, root, cl, ninja, re, sp, sys, ThreadPoolExecutor

out=Path('effect-pcm/wide')
out.mkdir(parents=True,exist_ok=True)
groups={}
targets={}
sources={}
classes={}
for row in csv.DictReader((root/'docs/analysis/PCM_GROUP_ESTIMATE_2026-12-28.csv').open()):
    if row['family'] not in ('Effects/Rasterizer','Effects/ColorCorrection'):
        continue
    kind='Raster' if row['family'].endswith('Rasterizer') else 'Color'
    key=kind+str(1+sum(g.startswith(kind) for g in groups))
    members=row['modules'].split()
    if 'LevelsEffect' in members: members.append('ShadowHighlightEffect')
    groups[key]=members
    targets[key]=Path('Artifact/CMakeFiles')/row['target']
modules={m for group in groups.values() for m in group}
assert len(modules)==84
for folder,public in [('include',True),('src',False)]:
    for f in (root/'Artifact'/folder/'Effects').rglob('*.ixx' if public else '*.cpp'):
        text=f.read_text(encoding='utf-8-sig')
        match=re.search(r'^(?:export )?module ([\w.]+);',text,re.M)
        if not match or match[1] not in modules: continue
        m=match[1]
        assert (m,public) not in sources
        sources[m,public]=f
        if public:
            classes[m]=re.findall(r'class\s+(\w+)\s*(?:final\s*)?:\s*public\s+ArtifactAbstractEffect',text)[0]
assert len(classes)==84
def name(m): return 'Lab.Pcm.'+m
def maps(g,m,pub):
    rel=sources[m,pub].relative_to(root/'Artifact')
    obj=targets[g]/(str(rel)+'.obj')
    start=ninja.index('build '+str(obj)+':')
    block=ninja[start:ninja.index('\n\n',start)]
    flags=' '.join(re.search('  '+k+' = (.*)',block)[1] for k in ('DEFINES','INCLUDES','FLAGS'))
    return flags,Path(str(obj)+'.modmap').read_text().splitlines()

def generate(g):
    inc,imports,bodies=[],[],[]
    for m in groups[g]:
        text=sources[m,True].read_text(encoding='utf-8-sig')
        header,body=text.split('export namespace Artifact',1)
        inc.extend(re.findall('^#include .*',header,re.M))
        imports.extend(re.findall('^(?:export )?import .*',header,re.M))
        bodies.append('export namespace Artifact'+body)
    src=out/(g+'.ixx')
    src.write_text('\n'.join(['module;',*dict.fromkeys(inc),'export module '+name(g)+';',
                             *dict.fromkeys(imports),*bodies]),encoding='utf8',newline='\n')
    return src

def compile_one(g,members,public,src,stem,bindings):
    flags,lines=set(),{}
    for m in members:
        f,ls=maps(g,m,public)
        flags.add(f)
        for line in ls:
            if line.startswith('-fmodule-output') or any('="'+x+'=' in line for x in groups[g]):continue
            lines[line]=None
    assert len(flags)==1,(g,stem)
    for mod,base in bindings:
        for line in (out/(base+'.rsp')).read_text().splitlines():
            if line.startswith('-fmodule-file='): lines[line]=None
        lines[f'-fmodule-file="{mod}={out/base}.pcm"']=None
    if public:lines[f'-fmodule-output="{out/stem}.pcm"']=None
    rsp=out/(stem+'.rsp')
    rsp.write_text(flags.pop()+'\n'+'\n'.join(lines))
    cmd=[cl,'/nologo','--target=x86_64-pc-windows-msvc19.51.36257',
         '-imsvcV:/clang-sloc/build/lib/clang/24/include','/w','@'+str(rsp),
         '/I'+str(sources[members[0],public].parent),'/c',src,'/Fo'+str(out/(stem+'.obj'))]
    with (out/(stem+'.log')).open('wb') as log:
        sp.run(cmd,stdout=log,stderr=sp.STDOUT,check=True)

def build(job):
    g,m,stage=job
    if stage=='pcm':
        compile_one(g,[m] if m else groups[g],True,sources[m,True] if m else generate(g),m or g,[])
    else:
        src=sources[m,False]
        if stage=='new':
            text=src.read_text(encoding='utf-8-sig')
            assert text.count('module '+m+';')==1
            src=out/(m+'.cpp')
            src.write_text(text.replace('module '+m+';','module '+name(g)+';'),encoding='utf8',newline='\n')
        compile_one(g,[m],False,src,m+stage,[(name(g),g)] if stage=='new' else [(m,m)])

def run_job(job):
    g,m,stage=job
    stem=(m or g) if stage=='pcm' else m+stage
    expected=[out/(stem+'.obj')]
    if stage=='pcm':expected.append(out/(stem+'.pcm'))
    if 'resume' in sys.argv and all(f.exists() for f in expected) and (out/(stem+'.ok')).exists(): return
    marker=out/(stem+'.ok')
    marker.unlink(missing_ok=True)
    try:
        build(job)
        (out/(stem+'.ok')).write_text('OK')
        print('OK',stem,flush=True)
    except Exception as ex:
        print('FAIL',stem,repr(ex)[:160],flush=True)
        return stem

if __name__=='__main__':
    print(len(groups),'groups, header-only:',modules-{m for m,p in sources if not p},flush=True)
    failed=[]
    with ThreadPoolExecutor(4) as pool:
        jobs=[(g,None,'pcm') for g in groups]+[(g,m,'pcm') for g in groups for m in groups[g]]
        failed.extend(filter(None,pool.map(run_job,jobs)))
        if 'pcm-only' not in sys.argv:
            jobs=[(g,m,v) for g in groups for m in groups[g] if (m,False) in sources for v in ('old','new')
                  if (g if v=='new' else m) not in failed]
            failed.extend(filter(None,pool.map(run_job,jobs)))
    if failed:sys.exit(str(failed))
