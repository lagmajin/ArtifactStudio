    // Shader indices: Now, Prev, Old, Mix, Inline, Tile, Ring, Basis, Reuse.
    const char* modes[]={"reference","inline","tile","ringCold","basisCold","basis","ring","stale"};
    auto dispatch=[&](U p,U set){
        vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pipe[p]);
        vkCmdBindDescriptorSets(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pl,0,1,sets+set,0,nullptr);
        vkCmdDispatch(cmd,(w+7)/8,(h+7)/8,1);
    };
    using namespace iae::temporal;
    History history;
    Basis basis;
    double times[7][200]{};
    auto* reference=timingOnly?nullptr:static_cast<float*>(std::malloc(bytes));
    if(!timingOnly && !reference) return 7;
    const U cases[]={17,18,7,7,8,9,10,11,12,13,14,15};
    const U countFrames=timingOnly?230:(w==257?72:5);
    for(U step=0;step<countFrames;step++){
        U t=step,rev=1,cut=0,warp=0;
        if(!timingOnly && w==257 && step>=60){
            t=cases[step-60];
            rev=step>=63?2:1;
            cut=step>=65?9:0;
            warp=step==68 || step==69;
        } else if(!timingOnly && w!=257){
            t=step<3?step:17;
            rev=step==4?2:1;
        }
        Key key{w,h,rev,warp,cut};
        params.frame=t;
        params.start=cut;
        params.gain=rev==1?1.f:.75f;
        params.warp=warp;
        *static_cast<Params*>(mapped)=params;
        const bool hit=history.hit(key,t);
        const bool basisHit=basis.hit(key);
        const U slot=9+3*(t%3);
        const U passes=(!timingOnly && step && !hit)?8:7;
        for(U j=0;j<passes;j++){
            // On a discontinuity evaluate an unguarded ring before the valid rebuild.
            U mode=timingOnly?(step+j)%7:(passes==8 && j>=6?13-j:j);
            begin();
            vkCmdResetQueryPool(cmd,qp,0,2);
            sync();
            vkCmdWriteTimestamp(cmd,VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT,qp,0);
            switch(mode){
                case 0:
                    dispatch(0,0); sync(); dispatch(1,1); sync(); dispatch(2,2);
                    sync(); dispatch(3,3); break;
                case 1: dispatch(4,4); break;
                case 2: dispatch(5,4); break;
                case 3:
                    dispatch(1,1); sync(); dispatch(2,2); sync(); dispatch(6,5); break;
                case 4: dispatch(7,0); sync(); dispatch(8,8); break;
                case 5:
                    if(!basisHit){dispatch(7,6); sync();}
                    dispatch(8,7); break;
                case 6:
                    if(!hit){dispatch(1,slot); sync(); dispatch(2,slot+1); sync();}
                    dispatch(6,slot+2); break;
                case 7: dispatch(6,slot+2); break;
            }
            vkCmdWriteTimestamp(cmd,VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT,qp,1);
            if(!timingOnly){
                sync();
                vkCmdCopyImageToBuffer(cmd,img[7],general,buf,1,&region);
                VkMemoryBarrier mb{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
                mb.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT;
                mb.dstAccessMask=VK_ACCESS_HOST_READ_BIT;
                vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,1,&mb,0,nullptr,0,nullptr);
            }
            submit();
            if(mode==6) history.commit(key,t);
            if(mode==5 && !warp) basis.commit(key);
            if(timingOnly){
                uint64_t ts[2];
                VK(vkGetQueryPoolResults(dev,qp,0,2,sizeof(ts),ts,sizeof(uint64_t),VK_QUERY_RESULT_64_BIT|VK_QUERY_RESULT_WAIT_BIT));
                if(step>=30) times[mode][step-30]=double((ts[1]-ts[0])&(~uint64_t(0)>>(64-fam[family].timestampValidBits)))*props.limits.timestampPeriod/1e6;
            } else {
                if(!mode){
                    std::memcpy(reference,data,bytes);
                    if(w==257) {
                        char path[80];
                        std::snprintf(path,sizeof(path),"ref-%u.raw",step);
                        FILE* f=nullptr;
                        if(fopen_s(&f,path,"wb") || !f || std::fwrite(data,1,bytes,f)!=bytes || std::fclose(f)) return 10;
                    }
                }
                const bool same=std::memcmp(data,reference,bytes)==0;
                double peak=0,alpha=0,sse=0;
                U index=0;
                if(!mode || !same) for(U k=0;k<w*h*4;k++){
                    double d=std::abs(double(data[k])-reference[k]);
                    if(!std::isfinite(d)) return 11;
                    if(k%4==3) alpha=std::max(d,alpha);
                    else {
                        sse+=d*d;
                        if(d>peak){peak=d;index=k/4;}
                    }
                }
                std::printf("check %u %u %u %u %u %d %d %s %d %.12g %.12g %.12g %u %u\n",
                    step,t,rev,cut,warp,int(hit),int(basisHit),modes[mode],int(same),
                    peak,alpha,std::sqrt(sse/(3.*w*h)),index%w,index/w);
            }
        }
    }
    std::free(reference);
    if(timingOnly) for(U i=0;i<7;i++){
        std::printf("%s ms",modes[i]);
        for(double v:times[i]) std::printf(" %.6f",v);
        std::puts("");
    }
