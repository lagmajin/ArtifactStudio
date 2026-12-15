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
    ('InterlockedOr(activeTile,1)', 'activeTile |= 1'),
    ('return;', 'co_return;'),
    ('Output[id.xy]=float4(rgb,alpha);', 'store(id,rgb,alpha);'),
    ('float3 tile[1024];','Shared<1024> tile;'),
    ('float3 rows[768];','Shared<768> rows;')]:
    if before not in body:
        raise ValueError(before)
    body = body.replace(before,after)
with tempfile.TemporaryDirectory() as temp:
    tmp = Path(temp)
    (tmp/'body.inc').write_text(body+'\n#undef rows\n')
    for split in (0,1):
        for skip in (0,1):
            exe = tmp/'test'
            flags = ['-fsanitize=undefined','-fno-sanitize-recover=all'] if '--ubsan' in sys.argv else []
            subprocess.run(['g++','-std=c++20','-O2','-ffp-contract=off','-Wall','-Wextra',
                            *flags, f'-DSPLIT={split}',f'-DSKIP={skip}','-I',temp,
                            str(root/'simulate.cpp'),'-o',str(exe)],check=True)
            subprocess.run([str(exe)],check=True)
