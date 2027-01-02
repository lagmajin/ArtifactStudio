from run import lab, root, cl, ldc, audio, ninja, run, link, vs, sdk, qt
from trio import core, source
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import re, sys

groups = {
    'Filters': 'BassTreble HighLowPass ParametricEQ DCBlocker Tone Spectrum',
    'Dynamics': 'Compressor DeEsser Expander TransientShaper BitCrusher TapeSaturation',
    'Spatial': 'StereoMixer StereoWidener Chorus Phaser Vibrato Tremolo',
    'TimeFX': 'Delay PingPongDelay Reverb PlateReverb SpringReverb Waveform',
}
groups = {k:v.split() for k,v in groups.items()}
effects = sum(groups.values(), [])
out = Path('dc-bench/audio24')
out.mkdir(exist_ok=True)
orig = out/'original'
shared = out/'shared'
for folder in (orig, shared):
    folder.mkdir(exist_ok=True)

def compile_one(folder, members, public, src, name, imports):
    objects = [audio/(str(source(e,public))+'.obj') for e in members]
    start = ninja.index('build '+str(objects[0])+':')
    block = ninja[start:ninja.index('\n\n',start)]
    flags = ' '.join(re.search('  '+k+' = (.*)',block)[1] for k in ['DEFINES','INCLUDES','FLAGS'])
    lines = {}
    for obj in objects:
        for line in Path(str(obj)+'.modmap').read_text().splitlines():
            if not line.startswith('-fmodule-output') and not re.match(r'-fmodule-file=.Audio\.Effect\.',line):
                lines[line]=None
    lines=list(lines)
    if public:
        lines.append(f'-fmodule-output="{folder/name}.pcm"')
    for mod in imports:
        lines.append(f'-fmodule-file="Audio.Effect.{mod}={folder/mod}.pcm"')
    rsp = folder/(name+'.rsp')
    rsp.write_text(flags+'\n'+'\n'.join(lines))
    run(cl,'/nologo','--target=x86_64-pc-windows-msvc19.51.36257',
        '-imsvcV:/clang-sloc/build/lib/clang/24/include','/w','@'+str(rsp),
        '/c',src,'/Fo'+str(folder/(name+'.obj')))
    print(name,flush=True)

def baseline(e):
    compile_one(orig,[e],True,core/source(e,True),e,[])
    compile_one(orig,[e],False,core/source(e,False),e+'Impl',[e])

def combine(group,public,d=False):
    headers, imports, bodies = [], [], []
    kernels=[]
    if d and group=='TimeFX':
        bodies.append('struct DspRing { float* data; int n; int* pos; };')
    for e in groups[group]:
        text = (core/source(e,public)).read_text(encoding='utf-8')
        head,body = re.split(r'(?:export )?namespace ArtifactCore\s*\{',text,maxsplit=1)
        headers.extend(re.findall('^#include .*',head,re.M))
        imports.extend(re.findall('^import .*',head,re.M))
        body=body.rsplit('}',1)[0].replace('finiteOr','finiteOr'+e)
        if d:
            from port import convert
            body,kernel=convert(e,body)
            kernels.append(kernel)
        if e=='SpringReverb':
            for helper in ['ringRead','ringWrite','allpassStep']:
                body=body.replace(helper,'spring_'+helper)
        bodies.append(body)
    if d:
        (shared/(group+'.d')).write_text('module dsp'+group+';\n'+(lab/'support.d').read_text()+'\n'.join(kernels),encoding='utf8',newline='\n')
    prefix='export ' if public else ''
    text='\n'.join(['module;',*dict.fromkeys(headers),prefix+'module Audio.Effect.'+group+';',
        *dict.fromkeys(imports),prefix+'namespace ArtifactCore {',*bodies,'}',''])
    return text.replace('../Define/DllExportMacro.hpp',(core/'include/Define/DllExportMacro.hpp').as_posix())

def grouped(group):
    for public in (True,False):
        name=group if public else group+'Impl'
        src=shared/(name+('.ixx' if public else '.cpp'))
        src.write_text(combine(group,public),encoding='utf8',newline='\n')
        compile_one(shared,groups[group],public,src,name,[] if public else [group])

def parallel(fn,items):
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(fn,items))




def verify(variant):
    folder=orig if variant=='original' else shared
    mods=effects if folder==orig else list(groups)
    d=variant=='betterc'
    objects=[folder/(name+'.obj') for m in mods for name in [m,m+('Dsp' if d else 'Impl')]]
    if d:
        objects += [folder/('kernel'+m+'.obj') for m in mods]
    print(variant,'PCM',sum((folder/(m+'.pcm')).stat().st_size for m in mods),
          'OBJ',sum(p.stat().st_size for p in objects),flush=True)
    src=folder/'suite.cpp'
    src.write_text((lab/'suite.inc').read_text().replace('// IMPORTS','\n'.join(
        f'import Audio.Effect.{m};' for m in mods)).replace('// TESTS','\n'.join(
        f'if(!check<Audio{e}>("{e}.bin")) return 1;' for e in effects)),newline='\n')
    compile_one(folder,effects,False,src,'suite',mods)
    exe=out/(variant+'.exe')
    run(link,'/out:'+str(exe),'/subsystem:console','/opt:ref',
        *['/libpath:'+str(p) for p in [vs/'Insiders/VC/Tools/MSVC/14.51.36231/lib/x64',
            sdk/'ucrt/x64',sdk/'um/x64',qt/'lib','ArtifactCore']],
        *objects,folder/'suite.obj','ArtifactCoreAudio.lib','ArtifactCore.lib','Qt6Cored.lib','kernel32.lib')
    import subprocess
    dest=out/(variant+'Data')
    dest.mkdir(exist_ok=True)
    subprocess.run([exe.resolve()],cwd=dest,check=True)
    failures=[]
    count=0
    for e in effects:
        p=dest/(e+'.bin')
        data=p.read_bytes()
        count+=len(data)//4
        if not data or data!=(out/'originalData'/p.name).read_bytes():
            failures.append(e)
    print(variant,count,failures)
    if failures: raise ValueError(failures)



def better(group):
    src=shared/(group+'Dsp.cpp')
    src.write_text(combine(group,False,True),encoding='utf8',newline='\n')
    run(ldc,'-betterC','-c','-g','-O0','-mattr=+avx2',shared/(group+'.d'),
        '-of='+str(shared/('kernel'+group+'.obj')))
    compile_one(shared,groups[group],False,src,group+'Dsp',[group])

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('steps',nargs='*',metavar='STEP',help='original, shared, verify, betterc (default: all)')
    steps=parser.parse_args().steps or ['original','shared','verify','betterc']
    if set(steps)-{'original','shared','verify','betterc'}: parser.error('unknown step')
    if 'original' in steps: parallel(baseline,effects)
    if 'shared' in steps: parallel(grouped,groups)
    if 'verify' in steps:
        verify('original')
        verify('control')
    if 'betterc' in steps:
        parallel(better,groups)
        verify('betterc')
