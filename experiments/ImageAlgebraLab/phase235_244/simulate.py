"""Compile the shader body as scalar C++ coroutines. Not a DXC substitute."""
from pathlib import Path
import subprocess
import tempfile
import sys

root = Path(__file__).resolve().parent
body = (root/'Compact.hlsl').read_text()
body = body[body.index('static const float W'):]
for before, after in [
    ('[numthreads(16,16,1)]',''),
    ('void PairCS(uint3 gid:SV_GroupID,uint lane:SV_GroupIndex,uint3 id:SV_DispatchThreadID)',
     'Task PairCS(uint3 gid,uint lane,uint3 id)'),
    ('[unroll]', ''), ('[branch]', ''), ('groupshared ', ''), ('precise ', ''),
    ('GroupMemoryBarrierWithGroupSync();', 'co_yield __LINE__;'),
    ('InterlockedOr(activeTile,rowBits)', 'activeTile |= rowBits'),
    ('InterlockedOr(activeCols,colBits)', 'activeCols |= colBits'),
    ('s+=W[i]*max(tile[', '++horizontalTaps, s+=W[i]*max(tile['),
    ('s+=W[i]*rows[(y+i)', '++verticalTaps, s+=W[i]*rows[(y+i)'),
    ('InterlockedOr(activeTile,1)', 'activeTile |= 1'),
    ('return;', 'co_return;'),
    ('Output[id.xy]=float4(rgb,alpha);', 'store(id,rgb,alpha);'),
    ('float3 tile[1344];','Shared<1344> tile;'),
    ('float3 tile[1024];','Shared<1024> tile;'),
    ('float3 rows[768];','Shared<768> rows;')]:
    if before not in body:
        raise ValueError(before)
    body = body.replace(before,after)
with tempfile.TemporaryDirectory() as temp:
    tmp = Path(temp)
    (tmp/'body.inc').write_text(body+'\n#undef rows\n')
    trials = [(0,0,0),(0,1,0),(1,0,0),(2,0,0)]
    if '--support' in sys.argv:
        trials = [(i,0,j) for i in (1,2) for j in (0,1,2)]
    for layout, split, support in trials:
        for skip in ((1,) if '--support' in sys.argv else (0,1)):
            exe = tmp/'test'
            flags = ['-fsanitize=undefined','-fno-sanitize-recover=all'] if '--ubsan' in sys.argv else []
            subprocess.run(['g++','-std=c++20','-O2','-ffp-contract=off','-Wall','-Wextra',
                            *flags, f'-DSUPPORT={support}', f'-DLAYOUT={layout}',f'-DSPLIT={split}',f'-DSKIP={skip}','-I',temp,
                            str(root/'simulate.cpp'),'-o',str(exe)],check=True)
            subprocess.run([str(exe)],check=True)

    if '--negative' in sys.argv:
        # Each fault must be caught by the intended invariant.
        for old,new,reason in [
            ('return k+768;', 'return k+652;', 'index/32<4'),
            ('#if !SPLIT && LAYOUT != 2', '#if 0', 'written!=epoch')]:
            if body.count(old)!=1:
                raise ValueError(old)
            (tmp/'body.inc').write_text(body.replace(old,new)+'\n#undef rows\n')
            subprocess.run(['g++','-std=c++20','-O1','-ffp-contract=off','-DLAYOUT=1',
                            '-DSPLIT=0','-DSKIP=0','-I',temp,str(root/'simulate.cpp'),
                            '-o',str(exe)],check=True)
            result = subprocess.run([str(exe)],cwd=temp,capture_output=True,text=True)
            if not result.returncode or reason not in result.stderr:
                raise RuntimeError(result.stderr)
            print('caught injected fault:',reason)
