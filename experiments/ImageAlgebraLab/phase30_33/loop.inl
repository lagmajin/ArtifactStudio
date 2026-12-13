    using namespace iae::damage;
    const char* modes[]={"reference","bounds","regions","diff","nohalo","copy","compose"};
    constexpr U samples=200, warmup=30;
    double times[7][samples]{};
    auto* reference=timingOnly?nullptr:static_cast<float*>(std::malloc(bytes));
    if(!timingOnly && !reference) return 7;
    const U frames=timingOnly?samples+warmup:(w==257?60:8);
    Rect entire{0,0,int((w+15)/16),int((h+15)/16)};
    auto dispatch=[&](U p,U set,Rect r){
        U offset[]={U(r.x),U(r.y)};
        vkCmdPushConstants(cmd,pl,VK_SHADER_STAGE_COMPUTE_BIT,0,sizeof(offset),offset);
        vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pipe[p]);
        vkCmdBindDescriptorSets(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pl,0,1,sets+set,0,nullptr);
        vkCmdDispatch(cmd,r.r-r.x,r.b-r.y,1);
    };
    State old{};
    for(U step=0;step<frames;step++){
        const U slot=step%12;
        constexpr U sequence[]={0,1,40,40,41,42,43,44,8,9,10,11};
        const U frame=stage==33?sequence[slot]:step;
        const U revision=stage==33 && slot>=5?2:1;
        int left=int((frame*11)%(w-w/2+1)),top=int((frame*3)%(h-h/2+1));
        Rect panel{left,top,left+int(w/2),top+int(h/2)};
        if(stage==33 && (slot==6 || slot==7)) panel={};
        State now{{int(w),int(h),U(scene+1),1,revision,1},frame,panel,true};
        if(stage==33 && slot==10) old.valid=false;
        auto change=stage==30?Change::StaticInterior:stage==32?Change::Global:Change::AnimatedInterior;
        Plan coarse,fine,bad;
        if(!build(old,now,change,2,true,coarse) || !build(old,now,change,2,false,fine) ||
           !build(old,now,change,0,false,bad)) return 12;
        params.frame=frame;
        params.reset=!available(old,now);
        params.gain=revision==1?.73f:1.23f;
        params.stage=stage;
        params.panel=panel;
        *static_cast<Params*>(mapped)=params;
        U parity=step%2;
        std::printf("plan %u %u %u %d %d %u %u %u %u %d %d %d %d\n",step,frame,params.reset,
                    coarse.count,fine.count,coarse.tiles,fine.tiles,bad.tiles,revision,
                    panel.x,panel.y,panel.r,panel.b);
        // Input composition is measured separately. Output images persist per mode.
        for(U j=0;j<7;j++){
            U mode=!j?6:timingOnly?(step+j-1)%6:j-1;
            U target=mode==6?1+parity:mode==5?8+parity:3+mode;
            U set=mode==6?parity:2+6*parity+mode;
            begin();
            vkCmdResetQueryPool(cmd,qp,0,2);
            sync();
            vkCmdWriteTimestamp(cmd,VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT,qp,0);
            if(mode==6) dispatch(0,set,entire);
            else if(mode==0) dispatch(1,set,entire);
            else if(mode==3) dispatch(2,set,entire);
            else {
                const auto& plan=mode==1?coarse:mode==4?bad:fine;
                if(mode==5 && !plan.reset && plan.tiles<unsigned(entire.r*entire.b)){
                    VkImageCopy cp{};
                    cp.srcSubresource=cp.dstSubresource=region.imageSubresource;
                    cp.extent=region.imageExtent;
                    vkCmdCopyImage(cmd,img[9-parity],general,img[target],general,1,&cp);
                    sync();
                }
                for(int k=0;k<plan.count;++k) dispatch(1,set,plan.groups[k]);
            }
