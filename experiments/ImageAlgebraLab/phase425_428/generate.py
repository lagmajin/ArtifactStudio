"""Generate the predicate based variants for phase175.

The indirect dispatch path can only address 65535 groups in X, which is below the
tile count of an 8K frame (480x270 = 129600 tiles). The predicate variant dispatches
the whole tile grid normally and lets each thread test a per tile flag instead, so
the limit does not apply. A frame counter in the flag value avoids clearing the
buffer every frame.
"""
from pathlib import Path

lab = Path(__file__).resolve().parents[1]

local = (lab / 'phase93_98/Local.hlsl').read_text(encoding='utf-8')
cached = (lab / 'phase161_165/Cached.hlsl').read_text(encoding='utf-8')
rect = (lab / 'phase174/Rect.hlsl').read_text(encoding='utf-8')

FLAG_DECL = 'StructuredBuffer<uint> Flags;\n'


def add_flag_test(text, entry, group_name='group'):
    pos = text.index('{', text.index('void ' + entry)) + 1
    body = f'''
    uint2 grid=(Size+15)/16;
    uint tileId={group_name}.y*grid.x+{group_name}.x;
    {group_name}.xy=uint2(tileId%grid.x,tileId/grid.x);
    id.xy={group_name}.xy*16+uint2(lane%16,lane/16);
    if(Flags[tileId]!=Frame)return;
'''
    return text[:pos] + body + text[pos:]


def add_frame(text):
    return text.replace('uint2 Size;', 'uint2 Size; uint Frame;', 1)


flag_dark = FLAG_DECL + add_frame(add_flag_test(local, 'TileCS'))
out = Path.cwd()
(out / 'FlagDark.hlsl').write_text(flag_dark, encoding='utf-8', newline='\n')

flag_lit = FLAG_DECL + add_frame(add_flag_test(cached, 'PairCS', 'gid'))
(out / 'FlagLit.hlsl').write_text(flag_lit, encoding='utf-8', newline='\n')

# The rectangle expansion writes the frame counter into the flag instead of a list.
flag_rect = rect.replace(
    'RWStructuredBuffer<uint> Indices;',
    'RWStructuredBuffer<uint> Flags;')
flag_rect = flag_rect.replace(
    '''    if(hit){
        uint slot;
        Args.InterlockedAdd(0,1,slot);
        Indices[slot]=id.x;
    }''',
    '''    if(hit)Flags[id.x]=Frame;''')
flag_rect = flag_rect.replace('uint2 Size;', 'uint2 Size; uint Frame;', 1)
flag_rect = flag_rect.replace('RWByteAddressBuffer Args;\n', '')
(out / 'RectFlag.hlsl').write_text(flag_rect, encoding='utf-8', newline='\n')

print('generated FlagDark.hlsl FlagLit.hlsl RectFlag.hlsl')
