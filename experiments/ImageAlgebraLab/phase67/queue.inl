        ctx->EndQuery(queries[2*slot+1]);
    };
    Ptr<IFence> fence;
    FenceDesc fd;fd.Name="IAE queue completion";
    dev->CreateFence(fd,&fence);CHECK(fence);
    Uint64 submitted=0;
    auto submit=[&](){
        ctx->EnqueueSignal(fence,++submitted);
        ctx->Flush();
    };
    auto duration=[&](int i){
        QueryDataTimestamp a,b;
        CHECK(queries[2*i]->GetData(&a,sizeof(a)) && queries[2*i+1]->GetData(&b,sizeof(b)));
        CHECK(a.Frequency && a.Frequency==b.Frequency && b.Counter>=a.Counter);
        return 1000.*double(b.Counter-a.Counter)/a.Frequency;
    };
    using Clock=std::chrono::steady_clock;
    auto ms=[](Clock::duration d){return std::chrono::duration<double,std::milli>(d).count();};
    speculation::History history;
    damage::State old{};
    int x=0;
    ctx->WaitForIdle();
    for(Uint32 t=0;t<frames;t++){
        const int guess=t?(x+11)%(int(w)/2+1):0,y=t*3%(h/2+1);
        damage::State next{{int(w),int(h),1,1,1,1},t,{guess,y,guess+int(w/2),y+int(h/2)},true};
        bool busy=t%2==0;
        if(busy){draw({},next,normal,0,true);submit();}
        auto start=Clock::now();
        auto deadline=start+std::chrono::milliseconds(1);
        bool freeQueue=fence->GetCompletedValue()>=submitted;
        bool early=t && (mode==1 || (mode==2 && freeQueue && history.recentHitStreak()
                                       && history.allow(1.,true,true,false)));
        if(early){draw(old,next,spec,1);submit();}
        // Synthetic arrival clock, no OS timers or presentation loop.
        while(Clock::now()<deadline){}
        auto request=Clock::now();
        bool ready=early && fence->GetCompletedValue()>=submitted;
        bool miss=t%20==9 || t%20==18;
        x=miss?(guess+int(w)/5)%(int(w)/2+1):guess;
        auto actual=next;
        actual.panel={x,y,x+int(w/2),y+int(h/2)};
        if(!early || miss){
            draw(early?next:old,actual,spec,2);
            submit();
        }
        fence->Wait(submitted);
        auto done=Clock::now();
        double prior=busy?duration(0):0.;
        double pre=early?duration(1):0.;
        double late=(!early || miss)?duration(2):0.;
        history.observe(!miss,pre+late);
        if(!timing){
            draw({},actual,normal,0,true);
            submit();fence->Wait(submitted);
            (void)duration(0);
            read(ref,true);read(pred,false);
        }
        std::printf("sample %u %d %d %d %d %d %.9f %.9f %.9f %.9f %.9f\n",
            t,int(busy),int(freeQueue),int(early),int(ready),int(miss),
            prior,pre,late,ms(done-request),ms(request-deadline));
        old=actual;
        ctx->FinishFrame();
    }
    ctx->WaitForIdle();
    std::free(pixels);
    return 0;
}
