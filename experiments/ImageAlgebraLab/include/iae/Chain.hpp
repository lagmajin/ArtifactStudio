#pragma once
#include <cstdio>

namespace iae::chain {
enum class Op { Bright, Box5, Tone };
// Emit a contiguous segment. Point functions stay on their original side of each box.
// The shader host supplies readAt, bright and tone; edges carry RGBA32F.
inline bool emit(std::FILE* out,const Op* nodes,unsigned count,unsigned begin,unsigned end){
    if(!out || !nodes || begin>=end || end>count || count>8) return false;
    unsigned boxes=0;
    for(unsigned i=begin;i<end;i++){
        if(nodes[i]==Op::Box5) ++boxes;
        else if(nodes[i]!=Op::Bright && nodes[i]!=Op::Tone) return false;
    }
    if(boxes>2) return false;
    const unsigned id=10*begin+end;
    unsigned width=16+4*boxes;
    for(unsigned k=0;k<boxes;k++){
        unsigned w=width-4*k;
        std::fprintf(out,"groupshared float4 buf%u_%u[%u];\n",id,k,w*w);
    }
    std::fprintf(out,"[numthreads(16,16,1)] void Edge%uCS(GR){\n",id);
    unsigned op=begin;
    for(unsigned k=0;k<=boxes;k++){
        std::fprintf(out,"  for(uint j=lane;j<%u;j+=256){\n"
            "    int2 p=int2(g.xy*16)+int2(j%%%u,j/%u)-%u;\n",
            width*width,width,width,(width-16)/2);
        if(!k) std::fprintf(out,"    precise float4 v=readAt(p,%s);\n",begin?"false":"true");
        else{
            unsigned stride=width+4;
            std::fprintf(out,"    uint b=(j/%u)*%u+j%%%u;\n"
                "    precise float3 sum=0;\n"
                "    [unroll] for(uint y=0;y<5;++y) [unroll] for(uint x=0;x<5;++x)\n"
                "        sum+=buf%u_%u[b+y*%u+x].rgb;\n"
                "    precise float4 v=float4(sum/25,buf%u_%u[b+%u].a);\n",
                width,stride,width,id,k-1,stride,id,k-1,2*stride+2);
        }
        while(op<end && nodes[op]!=Op::Box5){
            std::fprintf(out,"    v=%s(v);\n",nodes[op++]==Op::Bright?"bright":"tone");
        }
        if(op<end){
            ++op;
            std::fprintf(out,"    buf%u_%u[j]=v;\n  }\n  GroupMemoryBarrierWithGroupSync();\n",id,k);
        }else std::fputs("    if(all(id.xy<Size)) Output[id.xy]=v;\n  }\n",out);
        width-=4;
    }
    std::fputs("}\n",out);
    return !std::ferror(out);
}
}
