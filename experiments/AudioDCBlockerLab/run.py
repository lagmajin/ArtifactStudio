from pathlib import Path
import os, subprocess as sp, re, time, statistics, sys
lab=Path(__file__).resolve().parent
root=lab.parents[1]
os.chdir(root/'out/build/x64-Debug-Agent-Clang24SLOC')
out=Path('dc-bench')
out.mkdir(exist_ok=True)
cl='V:/clang-sloc/build/bin/clang-cl.exe'
ldc=Path(os.environ['LOCALAPPDATA'])/'Programs/ldc2-1.43.0-windows-x64/bin/ldc2.exe'
audio=Path('ArtifactCore/CMakeFiles/ArtifactCoreAudio.dir')
pcm=audio/'Audio.Effect.DCBlocker.pcm'
ninja=Path('build.ninja').read_text()
def run(*args):
    t=time.perf_counter()
    sp.run(args,check=True)
    return (time.perf_counter()-t)*1000
def module(kind,opt):
    interface=kind=='interface'
    sub='include/Audio/AudioDCBlocker.ixx' if interface else 'src/Audio/AudioDCBlocker.cpp'
    obj=audio/(sub+'.obj')
    start=ninja.index('build '+str(obj)+':')
    block=ninja[start:ninja.index('\n\n',start)]
    flags=' '.join(re.search('  '+k+' = (.*)',block)[1] for k in ['DEFINES','INCLUDES','FLAGS'])
    mmap=Path(str(obj)+'.modmap').read_text().replace(str(pcm),str(out/'current.pcm'))
    rsp=out/(kind+'.rsp')
    rsp.write_text(flags+' '+mmap)
    source=lab/'bench.cpp' if kind=='bench' else root/'ArtifactCore'/sub
    return [cl,'/nologo','--target=x86_64-pc-windows-msvc19.51.36257','-imsvcV:/clang-sloc/build/lib/clang/24/include','/w','@'+str(rsp),'/c',source,'/Fo'+str(out/(kind+'.obj')),*opt]
qt=Path('C:/vcpkg/installed/x64-windows/debug')
os.environ['PATH']=str(qt/'bin')+';'+os.environ['PATH']
vs=Path('C:/Program Files/Microsoft Visual Studio/18')
sdk=Path('C:/Program Files (x86)/Windows Kits/10/Lib/10.0.26100.0')
link=vs/'Community/VC/Tools/Llvm/x64/bin/lld-link.exe'
def build(fast):
    opts=['/O2','/Ob2'] if fast else []
    commands=[module('interface',opts),module('current',opts),
        [cl,'/nologo','/c','/MDd','/Z7','/O2' if fast else '/Od','-mavx2',lab/'kernel.cpp','/Fo'+str(out/'cpp.obj')],
        [ldc,'-betterC','-c','-g','-O2' if fast else '-O0','-mattr=+avx2',lab/'kernel.d','-of='+str(out/'d.obj')]]
    names=['interface','current','cpp','d']
    if 'quick' in sys.argv:
        for cmd in commands: run(*cmd)
    else:
        rows=[[run(*cmd) for cmd in commands] for _ in range(4)]
        print('O2' if fast else 'Debug',rows,flush=True)
        print('median interface+current ms',statistics.median(a+b for a,b,_,_ in rows[1:]))
        print('median ms',list(map(statistics.median,zip(*rows[1:]))))
    for name in names+['current.pcm']:
        print(name,(out/(name if '.' in name else name+'.obj')).stat().st_size)
    run(*module('bench',opts))
    run(link,'/out:'+str(out/'bench.exe'),'/subsystem:console','/opt:ref',
        *['/libpath:'+str(p) for p in [vs/'Insiders/VC/Tools/MSVC/14.51.36231/lib/x64',sdk/'ucrt/x64',sdk/'um/x64',qt/'lib','ArtifactCore']],
        *[out/(name+'.obj') for name in names+['bench']],
        'ArtifactCoreAudio.lib','ArtifactCore.lib','Qt6Cored.lib','kernel32.lib')
    run(out/'bench.exe')
if __name__ == '__main__':
    build(False)
    if 'quick' not in sys.argv: build(True)
