from build import *

vs=Path('C:/Program Files/Microsoft Visual Studio/18')
qt=Path('C:/vcpkg/installed/x64-windows/debug')
sdk=Path('C:/Program Files (x86)/Windows Kits/10/Lib/10.0.26100.0')
link=vs/'Community/VC/Tools/Llvm/x64/bin/lld-link.exe'
os.environ['PATH']=os.pathsep.join([str(Path('bin/Debug').resolve()),str(qt/'bin'),str(Path('WinPixEventRuntime/bin/x64').resolve()),os.environ['PATH']])

def probe(job):
    group,version=job
    members=groups[group][1]
    name=group+version+'Test'
    bindings=[(merged(group),group)] if version=='New' else [(module(group,e),e) for e in members]
    text=(lab/'probe.inc').read_text()
    text=text.replace('// IMPORTS','\n'.join(f'import {m};' for m,_ in bindings))
    text=text.replace('// TESTS','\n'.join(f'if(!check<{e}Effect>("{e}",file)) return 2;' for e in members))
    src=out/(name+'.cpp')
    src.write_text(text,newline='\n')
    compile_unit(group,members,False,src,name,bindings)

def test(group,version):
    members=groups[group][1]
    name=group+version+'Test'
    modules=[group] if version=='New' else members
    objects=[out/(stem+'.obj') for stem in [name,*modules,*[e+version for e in members]]]
    dirs=[vs/'Insiders/VC/Tools/MSVC/14.51.36231/lib/x64',sdk/'ucrt/x64',sdk/'um/x64',qt/'lib','ArtifactCore','bin/Debug']
    libs=next(line.split(' = ',1)[1] for line in ninja.splitlines()
              if line.startswith('  LINK_LIBRARIES = ') and 'ArtifactEffectContract.lib' in line)
    libs=libs.replace('$:',':').replace('$ ',' ')
    dependencies=[]
    for token in re.findall(r'"[^"]+"|[^ ]+',libs):
        lib=token.strip('"')
        if not lib.endswith('.lib') or 'ArtifactEffects' in lib: continue
        if Path(lib).is_file() or Path(lib).name==lib:
            dependencies.append('"'+lib+'"')
    rsp=out/'links.rsp'
    rsp.write_text('\n'.join(dict.fromkeys(dependencies)))
    libs=['@'+str(rsp),'Artifact/ArtifactGpuFoundation.lib']
    exe=out/(name+'.exe')
    with (out/(name+'.link.log')).open('wb') as log:
        sp.run([link,'/out:'+str(exe),'/subsystem:console','/opt:ref',
            *['/libpath:'+str(p) for p in dirs],*objects,*libs],stdout=log,stderr=sp.STDOUT,check=True)
    data=out/(name+'.bin')
    result=sp.check_output([exe,data],timeout=60)
    print(result.decode().strip())
    assert data.stat().st_size==6*3*32*16*4*4
    return result,data.read_bytes()

if __name__=='__main__':
    if 'probe' in sys.argv: parallel(probe,[(g,v) for g in groups for v in ['Old','New']])
    if 'test' in sys.argv:
        for g in groups:
            old=test(g,'Old')
            new=test(g,'New')
            if old!=new: raise ValueError(g+' mismatch')
            members=groups[g][1]
            for tag,stems in [('Old',members),('New',[g])]:
                pcm=sum((out/(x+'.pcm')).stat().st_size for x in stems)
                obj=sum((out/(x+'.obj')).stat().st_size for x in stems+[m+tag for m in members])
                print(g,tag,'PCM',pcm,'OBJ',obj,'matched bytes',len(old[1]))
