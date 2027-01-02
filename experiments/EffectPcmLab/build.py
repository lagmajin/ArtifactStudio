from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import os, re, subprocess as sp, sys

lab = Path(__file__).resolve().parent
root = lab.parents[1]
os.chdir(root/'out/build/x64-Debug-Agent-Clang24SLOC')
out = Path('effect-pcm')
out.mkdir(exist_ok=True)
cl = 'V:/clang-sloc/build/bin/clang-cl.exe'
ninja = Path('build.ninja').read_text()
groups = {
    'Temporal': ('Rasterizer', 'TemporalDenoise Feedback TemporalSmear SlitScan TemporalMedian TrailFade'.split()),
    'Color': ('ColorCorrection', 'PhotoFilter GradientRamp Tritone SelectiveColor Colorama ColorBalance'.split()),
}
def path(group,e,public):
    sub,ext = ('include','.ixx') if public else ('src','.cpp')
    return Path(sub)/'Effects'/groups[group][0]/(e+'Effect'+ext)

def original(group,e,public):
    return root/'Artifact'/path(group,e,public)

def module(group,e):
    return 'Artifact.Effect.Rasterizer.'+e if group=='Temporal' else e+'Effect'

def merged(group):
    return 'Artifact.Effect.Lab'+group

def generate(group):
    includes,imports,bodies=[],[],[]
    for e in groups[group][1]:
        text=original(group,e,True).read_text(encoding='utf-8-sig')
        header,body=text.split('export namespace Artifact',1)
        assert 'export module '+module(group,e)+';' in header
        includes.extend(re.findall('^#include .*',header,re.M))
        imports.extend(re.findall('^import .*',header,re.M))
        bodies.append('export namespace Artifact'+body)
    src=out/(group+'.ixx')
    src.write_text('\n'.join(['module;',*dict.fromkeys(includes),'export module '+merged(group)+';',
                              *dict.fromkeys(imports),*bodies]),encoding='utf8',newline='\n')
    return src

def compile_unit(group,members,public,src,name,bindings=()):
    folder=Path('Artifact/CMakeFiles/ArtifactEffects'+group+'.dir')
    flags=set()
    lines={}
    for e in members:
        obj=folder/(str(path(group,e,public))+'.obj')
        start=ninja.index('build '+str(obj)+':')
        block=ninja[start:ninja.index('\n\n',start)]
        flags.add(' '.join(re.search('  '+k+' = (.*)',block)[1] for k in ('DEFINES','INCLUDES','FLAGS')))
        for line in Path(str(obj)+'.modmap').read_text().splitlines():
            if line.startswith('-fmodule-output') or any('="'+module(group,x)+'=' in line for x in groups[group][1]):
                continue
            lines[line]=None
    assert len(flags)==1
    # A merged BMI requires the transitive maps of all six public interfaces.
    if not public and (merged(group),group) in bindings:
        for line in (out/(group+'.rsp')).read_text().splitlines():
            if line.startswith('-fmodule-file='):
                lines[line]=None
    maps=list(lines)
    if public: maps.append(f'-fmodule-output="{out/name}.pcm"')
    maps.extend(f'-fmodule-file="{mod}={out/file}.pcm"' for mod,file in bindings)
    rsp=out/(name+'.rsp')
    rsp.write_text(flags.pop()+'\n'+'\n'.join(maps))
    cmd=[cl,'/nologo','--target=x86_64-pc-windows-msvc19.51.36257',
         '-imsvcV:/clang-sloc/build/lib/clang/24/include','/w','@'+str(rsp),
         '/I'+str(original(group,members[0],public).parent),'/c',src,'/Fo'+str(out/(name+'.obj'))]
    with (out/(name+'.log')).open('wb') as log:
        sp.run(cmd,stdout=log,stderr=sp.STDOUT,check=True)
    print(name,flush=True)

def interface(pair):
    g,e=pair
    if e:
        compile_unit(g,[e],True,original(g,e,True),e)
    else:
        compile_unit(g,groups[g][1],True,generate(g),g)

def implementation(job):
    g,e,combined=job
    src=original(g,e,False)
    if combined:
        text=src.read_text(encoding='utf-8-sig')
        old='module '+module(g,e)+';'
        assert text.count(old)==1,src
        src=out/(e+'.cpp')
        src.write_text(text.replace(old,'module '+merged(g)+';'),encoding='utf8',newline='\n')
    compile_unit(g,[e],False,src,e+('New' if combined else 'Old'),
                 [(merged(g),g)] if combined else [(module(g,e),e)])

def parallel(fn,jobs):
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(fn,jobs))

pairs=[(g,e) for g,(_,members) in groups.items() for e in members]
if __name__=='__main__':
    if 'interfaces' in sys.argv: parallel(interface,[(g,None) for g in groups]+pairs)
    if 'impl' in sys.argv: parallel(implementation,[(g,e,b) for g,e in pairs for b in [False,True]])
