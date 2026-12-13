"""Specialize the single-queue harness with two immediate contexts."""
from pathlib import Path
import runpy
lab=Path(__file__).resolve().parent
runpy.run_path(str(lab.parent/"phase67/generate.py"))
p=Path("adaptive.cpp")
s=p.read_text()
def patch(a,b):
    global s
    assert s.count(a)==1,a
    s=s.replace(a,b)
patch("factory->CreateDeviceAndContextsD3D12(ci,&dev,&ctx);","""ImmediateContextCreateInfo creation[]={
        {"foreground",0,QUEUE_PRIORITY_MEDIUM},{"speculation",1,QUEUE_PRIORITY_LOW}};
    ci.NumImmediateContexts=2;
    ci.pImmediateContextInfo=creation;
    IDeviceContext* contexts[2]{};
    factory->CreateDeviceAndContextsD3D12(ci,&dev,contexts);
    Ptr<IDeviceContext> compute;
    ctx.Attach(contexts[0]);compute.Attach(contexts[1]);
    CHECK(compute);
    auto* worker=mode==2?compute.RawPtr():ctx.RawPtr();""")
patch("desc.Size=bytes;","desc.ImmediateContextMask=3;desc.Size=bytes;")
patch("d.Width=w;","d.ImmediateContextMask=3;d.Width=w;")
patch("ps.PSODesc.Name=","ps.PSODesc.ImmediateContextMask=3;ps.PSODesc.Name=")
patch("auto params=buffer(48),offset=buffer(16);","""auto params=buffer(48),offset=buffer(16);
    auto workerParams=buffer(48),workerOffset=buffer(16);""")
patch('base=texture("normal")','base=texture("workerBG",false,&initial)')
patch('set("Params",params);set("Area",offset);','set("Params",i==3?workerParams:params);set("Area",i==3?workerOffset:offset);')
patch("spec=bind(3,bg,pred)","spec=bind(3,base,pred)")
a=s.index("        resources.fused=pass;")
b=s.index("    auto duration=",a)
s=s[:a]+"""        auto* encoder=full?ctx.RawPtr():worker;
        resources.fused=pass;
        resources.offset=full?offset.RawPtr():workerOffset.RawPtr();
        encoder->EndQuery(queries[2*slot]);
        encoder->UpdateBuffer(full?params.RawPtr():workerParams.RawPtr(),0,sizeof(cb),&cb,transition);
        CHECK(diligent::record(*encoder,plan,w,h,resources));
        encoder->EndQuery(queries[2*slot+1]);
    };
    Ptr<IFence> fence,foreground;
    FenceDesc fd;fd.Name="worker";
    dev->CreateFence(fd,&fence);CHECK(fence);
    fd.Name="foreground";
    dev->CreateFence(fd,&foreground);CHECK(foreground);
    Uint64 submitted=0,priorSerial=0;
    auto submit=[&](){
        worker->EnqueueSignal(fence,++submitted);
        worker->Flush();
    };
    auto submitPrior=[&](){
        ctx->EnqueueSignal(foreground,++priorSerial);
        ctx->Flush();
    };
"""+s[b:]
patch("if(busy){draw({},next,normal,0,true);submit();}","if(busy){draw({},next,normal,0,true);submitPrior();}")
a=s.index("        bool freeQueue=")
b=s.index("        if(early)",a)
s=s[:a]+"""        bool freeQueue=foreground->GetCompletedValue()>=priorSerial;
        bool early=t && mode!=0;
"""+s[b:]
patch("        auto done=Clock::now();","""        auto done=Clock::now();
        if(busy)foreground->Wait(priorSerial);
        auto both=Clock::now();""")
patch("            submit();fence->Wait(submitted);","            submitPrior();foreground->Wait(priorSerial);")
patch("ms(request-deadline));","ms(request-deadline),ms(both-deadline));")
patch('%.9f\\n",','%.9f %.9f\\n",')
patch("        ctx->FinishFrame();","        ctx->FinishFrame();compute->FinishFrame();")
patch("    std::free(pixels);","    compute->WaitForIdle();\n    std::free(pixels);")
patch("mode<=2","mode<=3")
patch("worker=mode==2?", "worker=mode>=2?")
patch("bool early=t && mode!=0;","bool early=t && (mode==1 || mode==2);")
p.write_text(s,newline="\n")
