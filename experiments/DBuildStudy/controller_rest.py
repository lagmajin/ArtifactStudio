import controller as c
from controller import Path,root,mod,base,ninja,prefix,out,sp,sys,re,time,json
work=out/'rest'
work.mkdir(exist_ok=True)
parts=['PointwisePreviewCache','LayerDrawingHelpers','RasterEffects','LayerDrawing','Impl']
def path(n):
    if n in parts[:2]:return Path('include/Widgets/Render')/(prefix+n+'.ixx')
    return c.source('PointwisePreviewCache' if n=='CacheClient' else n)
def read(n):return (root/'Artifact'/path(n)).read_text(encoding='utf-8-sig')
def settings(n):
    obj=base/(str(path(n))+'.obj')
    start=ninja.index('build '+str(obj)+':')
    block=ninja[start:ninja.index('\n\n',start)]
    flags=' '.join(re.search('  '+j+' = (.*)',block)[1] for j in ['DEFINES','INCLUDES','FLAGS'])
    return flags,Path(str(obj)+'.modmap').read_text()
def drawing():
    includes=[]
    imports=[]
    bodies=[]
    for n in ['RasterEffects','LayerDrawing',*parts[:2]]:
        a=read(n)
        head,rest=re.split(r'(?:export )?module '+re.escape(mod)+':'+n+';',a)
        for h in head.splitlines():
            if h.startswith('#include') and h not in includes:includes.append(h)
        for i in rest.splitlines():
            if i.startswith('import ') and not i.startswith('import :') and i not in imports:imports.append(i)
        if n!='LayerDrawing':bodies.append(rest[rest.index('export namespace Artifact {' if n in parts[:2] else 'namespace Artifact {'):])
    a=read('LayerDrawing')
    sig=a[a.index('void drawLayerForCompositionView('):].split(') {',1)[0]+')'
    decl='namespace Artifact {\n'+sig+';\n}'
    header='module;\n#include <DeviceContext.h>\n#define NOMINMAX\n#define QT_NO_KEYWORDS\n'+'\n'.join(includes[1:])+'\nexport module '+mod+':Drawing;\n'+'\n'.join(imports)+'\n'
    shared=header+'\n'.join(['',bodies[1],bodies[2],bodies[0],decl])
    impl=a.replace('module '+mod+':LayerDrawing;','module '+mod+';\nimport :Drawing;').replace('import '+mod+';','')
    impl=re.sub(r'^import :(?!Drawing;)\w+;', '',impl,flags=re.M)
    impl=impl.replace(sig,re.sub(r' = (?:std::numeric_limits<int64_t>::min\(\)|DetailLevel::High|nullptr|false|-1.0f|1)', '',sig))
    return shared,impl
def remap(a):
    a=re.sub(r'^import :(?:'+'|'.join(c.names)+r');','import :Operations;',a,flags=re.M)
    a=re.sub(r'^import :(?:'+'|'.join(parts[:-1])+r');','import :Drawing;',a,flags=re.M)
    for p in ['Operations','Drawing']:
        s='import :'+p+';'
        if s in a:
            before,after=a.split(s,1)
            a=before+s+after.replace(s,'')
    return a
def compile_unit(n,k,a,partition=None,old=False):
    dest=work/('old' if old else 'new')
    dest.mkdir(exist_ok=True)
    src=dest/(k+'.cpp')
    src.write_text(a,encoding='utf8',newline='\n')
    flags=settings(n)[0]
    maps={}
    for i in ([n] if old else [n,*parts[:4],*c.names]):
        for l in settings(i)[1].splitlines():
            if l.startswith('-fmodule-file='):
                key=l.split('=')[1].strip('"')
                if not old and key.startswith(mod+':'):continue
                maps[key]=l
    if not old:
        for tag,folder in [('Drawing',dest),('Operations',out/'split'),('Impl',dest)]:
            if 'import :'+tag+';' in a or ('import :Impl;' in a and tag!='Impl'):
                maps[tag]='-fmodule-file="'+mod+':'+tag+'='+str(folder/(mod+'-'+tag+'.pcm'))+'"'
    if partition:
        pcm=dest/(mod+'-'+partition+'.pcm')
        flags+=' -x c++-module -fmodule-output="'+str(pcm)+'"'
    rsp=dest/(k+'.rsp')
    rsp.write_text(flags+' /I"'+str((root/'Artifact'/path(n)).parent)+'"\n'+'\n'.join(maps.values()))
    obj=dest/(k+'.obj')
    t=time.perf_counter()
    rc=sp.call(['clang-cl','/nologo','/w','@'+str(rsp),'/c',src,'/Fo'+str(obj)])
    row=[k,rc,round(time.perf_counter()-t,3),pcm.stat().st_size if partition and not rc else 0,obj.stat().st_size if not rc else 0]
    print(row,flush=True)
    (dest/(k+'.json')).write_text(json.dumps(row))
    if rc:sys.exit(rc)
if sys.argv[1]=='rest':
    shared,impl=drawing()
    compile_unit('LayerDrawing','Drawing',shared,'Drawing')
    compile_unit('LayerDrawing','LayerDrawing',impl)
    compile_unit('Impl','Impl',remap(read('Impl')),'Impl')
if sys.argv[1] in ['cache','consumers','view']:
    if sys.argv[1]!='view':compile_unit('CacheClient','CacheClient',remap(read('CacheClient')))
    if sys.argv[1]!='cache':compile_unit('ViewNavigation','ViewClient',remap(read('ViewNavigation')))
if sys.argv[1]=='baseline':
    for n in parts:compile_unit(n,n,read(n),n,True)
if sys.argv[1]=='continue':
    compile_unit('Impl','Impl',remap(read('Impl')),'Impl')
