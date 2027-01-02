from property_try import base,root,ninja,qt,lab
from pathlib import Path
import re,time,subprocess as sp,json,sys
out=Path('shape-study')
target=base.parent/'ArtifactCoreShape.dir'
names=['Path','Group','Layer']
def build(mode,n,test=None):
    dest=out/mode
    dest.mkdir(parents=True,exist_ok=True)
    rel='src/Shape/Shape'+n+'.cpp'
    obj=target/(rel+'.obj')
    start=ninja.index('build '+str(obj)+':')
    block=ninja[start:ninja.index('\n\n',start)]
    flags=' '.join(re.search('  '+j+' = (.*)',block)[1] for j in ['DEFINES','INCLUDES','FLAGS'])
    mm=Path(str(obj)+'.modmap').read_text()
    orig=root/'ArtifactCore'/rel
    src=dest/orig.name
    pcm=dest/('Shape.'+n+'-Impl.pcm')
    if test:
        src=test
        mm='\n'.join('-fmodule-file="'+f.stem+'='+str(f)+'"' for folder in [base,target] for f in folder.glob('*.pcm') if '-' not in f.stem)
    else:
        a=orig.read_bytes()
        if mode=='clean':
            mod=('Shape.'+n).encode()
            a=a.replace(b'module '+mod+b':Impl;',b'module '+mod+b';').replace(b'import '+mod+b';',b'')
            mm='\n'.join(l for l in mm.splitlines() if l.startswith('-fmodule-file='))
        else:
            mm=mm.replace(str(target/pcm.name),str(pcm))
            assert '-fmodule-output="'+str(pcm)+'"' in mm
        src.write_bytes(a)
    rsp=dest/(src.name+'.rsp')
    rsp.write_text(flags+' /I"'+str(orig.parent)+'" '+mm)
    t=time.perf_counter()
    result=dest/(src.name+'.obj')
    sp.run(['clang-cl','/nologo','/w','@'+str(rsp),'/c',src,'/Fo'+str(result)],check=True)
    row=[mode,src.name,round(time.perf_counter()-t,4),pcm.stat().st_size if pcm.exists() and not test else 0,result.stat().st_size]
    print(row,flush=True)
    return row
if 'measure' in sys.argv or 'resume' in sys.argv:
    results=out/'results.json'
    rows=json.loads(results.read_text()) if 'resume' in sys.argv else []
    for j in range(3):
        for n in names:
            modes=['clean','current'] if (n!='Group') != (j==1) else ['current','clean']
            for mode in modes:
                if sum(r[0]==mode and r[1]=='Shape'+n+'.cpp' for r in rows)>j:continue
                rows.append(build(mode,n))
                results.write_text(json.dumps(rows))
if 'check' in sys.argv:
    main=out/'main.cpp'
    main.write_text('#include <gtest/gtest.h>\nint main(int argc,char** argv){testing::InitGoogleTest(&argc,argv);return RUN_ALL_TESTS();}\n')
    tests=[main]+[root/'tests/ArtifactCore'/t for t in ['ShapeGroupContractTest.cpp','ShapeLayerContractTest.cpp']]
    for t in tests:build('tests','Path',t)
    codes=[]
    for m in ['current','clean']:
        folder=out/m
        exe=folder/'check.exe'
        objs=[folder/('Shape'+n+'.cpp.obj') for n in names]+[out/'tests'/(t.name+'.obj') for t in tests]
        sp.run(['C:/Program Files/Microsoft Visual Studio/18/Community/VC/Tools/Llvm/x64/bin/lld-link.exe','/out:'+str(exe),'/libpath:'+str(qt/'lib'),*objs,'ArtifactCore/ArtifactCoreShape.lib','ArtifactCore/ArtifactCore.lib','Qt6Cored.lib','Qt6Guid.lib','Qt6Svgd.lib','gtest.lib','user32.lib','advapi32.lib','shell32.lib','ole32.lib','bcrypt.lib','/subsystem:console'],check=True)
        codes.append(sp.call([exe,'--gtest_brief=1','--gtest_output=json:'+str(folder/'test.json')]))
    sys.exit(int(any(codes)))
