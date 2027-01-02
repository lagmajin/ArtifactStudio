from run import lab, root, cl, ldc, audio, ninja, run, link, vs, sdk, qt
from pathlib import Path
import re, sys

effects = ['DCBlocker', 'BitCrusher', 'Delay']
out = Path('dc-bench/trio')
out.mkdir(exist_ok=True)
core = root/'ArtifactCore'
def source(effect, public):
    return Path('include/Audio/Audio'+effect+'.ixx' if public else 'src/Audio/Audio'+effect+'.cpp')

def compile_one(folder, effect, public, src, name, imports):
    obj = audio/(str(source(effect,public))+'.obj')
    start = ninja.index('build '+str(obj)+':')
    block = ninja[start:ninja.index('\n\n',start)]
    flags = ' '.join(re.search('  '+k+' = (.*)',block)[1] for k in ['DEFINES','INCLUDES','FLAGS'])
    lines = Path(str(obj)+'.modmap').read_text().splitlines()
    lines = [line for line in lines if not line.startswith('-fmodule-output') and 'Audio.Effect.'+effect+'=' not in line]
    if public:
        lines.append(f'-fmodule-output="{folder/name}.pcm"')
    for mod in imports:
        lines.append(f'-fmodule-file="Audio.Effect.{mod}={folder/mod}.pcm"')
    rsp = folder/(name+'.rsp')
    rsp.write_text(flags+'\n'+'\n'.join(lines))
    run(cl,'/nologo','--target=x86_64-pc-windows-msvc19.51.36257',
        '-imsvcV:/clang-sloc/build/lib/clang/24/include','/w','@'+str(rsp),
        '/c',src,'/Fo'+str(folder/(name+'.obj')))

def baseline():
    folder = out/'original'
    folder.mkdir(exist_ok=True)
    for e in effects:
        compile_one(folder,e,True,core/source(e,True),e,[])
        compile_one(folder,e,False,core/source(e,False),e+'Impl',[e])
        print(e,(folder/(e+'.pcm')).stat().st_size,flush=True)


def shared():
    folder = out/'shared'
    folder.mkdir(exist_ok=True)
    # Preserve the production declarations, including base class and JSON API.
    def combine(public, use_d=False):
        headers, imports, bodies = [], [], []
        for e in effects:
            text = (core/source(e,public)).read_text(encoding='utf-8')
            head, body = text.split(('export ' if public else '')+'namespace ArtifactCore {',1)
            headers.extend(re.findall('^#include .*', head, re.M))
            imports.extend(re.findall('^import .*', head, re.M))
            body = body.split('} // namespace ArtifactCore')[0]
            if not public:
                if use_d:
                    body = (f'Audio{e}::Audio{e}() {{}}\n' +
                            body[body.index('std::vector<EffectParameter>'):])
                else:
                    body = body.replace('finiteOr', 'finiteOr'+e)
            bodies.append(body)
        if use_d:
            bodies.append((lab/'bridge.inc').read_text())
        prefix = 'export ' if public else ''
        text = '\n'.join(['module;', *dict.fromkeys(headers),
            prefix+'module Audio.Effect.Trio;', *dict.fromkeys(imports),
            prefix+'namespace ArtifactCore {', *bodies, '}', ''])
        return text.replace('../Define/DllExportMacro.hpp',
                            (core/'include/Define/DllExportMacro.hpp').as_posix())

    for public, d, name in [(True,False,'Trio'),(False,False,'control'),(False,True,'bridge')]:
        src = folder/(name+('.ixx' if public else '.cpp'))
        src.write_text(combine(public,d),encoding='utf-8',newline='\n')
        compile_one(folder,'Delay',public,src,name,[] if public else ['Trio'])
    for name in ['kernel','trio']:
        run(ldc,'-betterC','-c','-g','-O0','-mattr=+avx2',lab/(name+'.d'),
            '-of='+str(folder/('d_'+name+'.obj')))


def verify():
    sizes = {}
    for variant in ['original','control','betterc']:
        base = variant=='original'
        folder = out/('original' if base else 'shared')
        mods = effects if base else ['Trio']
        impl = [e+'Impl' for e in effects] if base else (
            ['control'] if variant=='control' else ['bridge','d_kernel','d_trio'])
        objects = [folder/(m+'.obj') for m in mods+impl]
        sizes[variant] = sum((folder/(m+'.pcm')).stat().st_size for m in mods)
        print(variant,'pcm',sizes[variant],'obj',sum(p.stat().st_size for p in objects),flush=True)
        if variant!='betterc':
            src = folder/'check.cpp'
            src.write_text(('' if base else '#define SHARED_TRIO\n')+(lab/'check.cpp').read_text(),newline='\n')
            compile_one(folder,'Delay',False,src,'check',mods)
        exe = out/(variant+'.exe')
        run(link,'/out:'+str(exe),'/subsystem:console','/opt:ref',
            *['/libpath:'+str(p) for p in [vs/'Insiders/VC/Tools/MSVC/14.51.36231/lib/x64',
                sdk/'ucrt/x64',sdk/'um/x64',qt/'lib','ArtifactCore']],
            *objects,folder/'check.obj','ArtifactCoreAudio.lib','ArtifactCore.lib','Qt6Cored.lib','kernel32.lib')
        paths=[out/(variant+e+'.bin') for e in effects]
        run(exe,*paths)
        for e,p in zip(effects,paths):
            data=p.read_bytes()
            if not data or data!=(out/('original'+e+'.bin')).read_bytes():
                raise ValueError(variant+' '+e+' mismatch')
            print(e,len(data)//4,'samples identical')
    print('saved bytes',sizes['original']-sizes['betterc'],
          'percent',100*(1-sizes['betterc']/sizes['original']))

if __name__ == '__main__':
    if len(sys.argv) == 1:
        baseline()
        shared()
    elif sys.argv[1:] != ['verify']:
        raise SystemExit('usage: trio.py [verify]')
    verify()
