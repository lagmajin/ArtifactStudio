#include <algorithm>
#include <cmath>
#include <cstdio>
#include <limits>
#include <cstdint>
#include <cassert>
static double peak;
void same(double x,double y) {
    const double d=std::abs(x-y);
    peak=std::max(peak,d);
    assert(d<=1e-6*(1+std::abs(y)));
}
int main(){
    using namespace std;
    for(int i=0;i<4096;i++){
        float x=(i%79-40)*1.75f,y=(i%151-70)*2.5f;
        double px=x+(i%21-10),py=y+(i%23-11);
        assert(crcHandle(x,y,px,py)==(abs(px-x)<=8&&abs(py-y)<=8));
        float best=i%200;
        float d=float((px-x)*(px-x)+(py-y)*(py-y));
        float prev=best;
        assert(crcNearest(x,y,px,py,&best)==(d<=prev));
        assert(best==min(prev,d));
        double xy[2];
        crcSnap(px,py,x,y,xy);
        double step=3.14159265358979323846/4;
        double a=round(atan2(py-y,px-x)/step)*step;
        double len=hypot(py-y,px-x);
        same(xy[0],x+cos(a)*len);same(xy[1],y+sin(a)*len);
        float rot[]={.75f,.8f,.6f};
        crcTransform(px,py,x,y,2,3,i%3,rot,xy);
        double u=px-x,v=py-y;
        same(xy[0],i%3==0?px+2:x+(i%3==1?u*.75:u*.8f-v*.6f));
        same(xy[1],i%3==0?py+3:y+(i%3==1?v*.75:u*.6f+v*.8f));
        float out[66];
        crcGuides(x,y,17,21,out);
        float guide[]={x,x+8.5f,x+17,y,y+10.5f,y+21};
        for(int j=0;j<6;++j)same(out[j],guide[j]);
        crcRadial(x,y,37,out);
        for(int j=0;j<24;j++){
            float angle=j*6.2831853071795864769f/24.f;
            same(out[2*j],x+cos(angle)*37);same(out[2*j+1],y+sin(angle)*37);
        }
        crcEdge(x,y,.8f,.6f,3,5,-8,17,out);
        same(out[0],x+3*.8f-5*.6f);same(out[1],y+3*.6f+5*.8f);
        same(out[2],x-8*.8f-17*.6f);same(out[3],y-8*.6f+17*.8f);
        assert(crcStride(i%81)==max(1,(i%81*2+23)/24));
        float raw=i/33.f;
        float scale=pow(10.f,floor(log10(max(.00001f,raw))));
        float f=raw/scale;
        same(crcNice(raw),max(1.f,(f<=1?1:f<=2?2:f<=5?5:10)*scale));
        float spacing=(i%31+1)*.25f;
        int start=i%65*64;
        out[64]=-7;
        int count=crcGrid(x,1800,spacing,2,2,start,out);
        int expected=0;
        for(int j=start;j<4096&&j<start+64&&spacing*2>=2;j++){
            float p=floor(x/spacing)*spacing+j*spacing;
            if(p>x+1800)break;
            same(out[expected++],p);
        }
        assert(count==expected&&out[64]==-7);
        crcProjection(raw,out);
        same(out[0],45);same(out[1],raw*.5f/tan(22.5f*(3.14159265358979323846f/180)));
        int size[2];
        crcSize(x,y,.375f,size);
        assert(size[0]==max(1,int(ceil(x*.375f)))&&size[1]==max(1,int(ceil(y*.375f))));
        assert(crcEligible(i&1,i&2,i&4,i&8,i&16,i&32,i&64)==((i&127)==1));
        assert(crcCacheMode(i&1,i&2)==((i&1)?((i&2)?1:2):0));
        assert(crcKey(i&1,i&2,i&4)==(i&7));
        int ids[9], direct[]={0,1,6,7,8,9},pipe[]={0,1,2,3,4,5,7,8,9};
        int n=crcPasses(i&2,ids);
        assert(n==((i&2)?9:6)&&equal(ids,ids+n,(i&2)?pipe:direct));
        float points[]={x,y,x+raw,y,x,y+raw,x+raw,y+raw};
        assert(crcBounds(points,out));
        same(out[0],x);same(out[1],y);same(out[2],x+raw);same(out[3],y+raw);
        unsigned box[4];
        int l=clamp(int(floor(x-1.)),0,120),t=clamp(int(floor(y-1.)),0,90);
        int r=clamp(int(ceil((x+raw)+1.)),0,120),b=clamp(int(ceil((y+raw)+1.)),0,90);
        bool valid=r>l&&b>t&&(r-l)*(b-t)<8100;
        assert(crcDamage(points,120,90,box)==valid);
        if(valid)assert(box[0]==l&&box[1]==t&&box[2]==r-l&&box[3]==b-t);
    }
    float bad[8]={numeric_limits<float>::quiet_NaN()},box[4];unsigned damage[4];
    assert(!crcBounds(bad,box)&&!crcDamage(bad,16,16,damage));
    float exact[]={1,1,74,1,1,99,74,99};
    assert(!crcDamage(exact,100,100,damage));
    for(int test=0;test<512;++test){
        struct Pt{int frame;float x,y;};
        Pt ref[129],got[129];
        int nr=0,ng=0,cap=1+test%129;
        int start=test-300,end=start+1+test*13%501;
        const float tolerance=test%7==0?0.f:float(test%20)/16;
        auto eval=[&](int f){return Pt{f,1.5f*f, test%3?std::sin(f*.17f)*20.f:float(f)*.75f};};
        auto append=[&](auto&& self,Pt a,Pt b,int depth)->void{
            if(nr>=cap){ref[nr-1]=b;return;}
            if(b.frame-a.frame<=1||depth>=7){ref[nr++]=b;return;}
            auto mid=eval(a.frame+(b.frame-a.frame)/2);
            if(std::hypot(mid.x-(a.x+b.x)*.5f,mid.y-(a.y+b.y)*.5f)<=tolerance){ref[nr++]=b;return;}
            self(self,a,mid,depth+1);self(self,mid,b,depth+1);
        };
        auto first=eval(start),last=eval(end);
        ref[nr++]=first;got[ng++]=first;
        append(append,first,last,0);
        int frames[16]={start,end},depths[8]={},top=1,ready=0,f=0;
        float coords[32]={first.x,first.y,last.x,last.y},xy[2]={};
        for(int iter=0;top;++iter){
            assert(top<=8&&iter<1024);
            int op=crcPathStep(frames,coords,depths,&top,tolerance,ng>=cap,ready,&f,xy);
            ready=0;
            if(op==1){auto mid=eval(f);xy[0]=mid.x;xy[1]=mid.y;ready=1;}
            else if(op==2){assert(ng<cap);got[ng++]={f,xy[0],xy[1]};}
            else if(op==3){assert(ng==cap);got[ng-1]={f,xy[0],xy[1]};}
            else assert(op==4);
        }
        assert(nr==ng&&got[ng-1].frame==end);
        for(int j=0;j<nr;j++){
            assert(ref[j].frame==got[j].frame);
            same(ref[j].x,got[j].x);same(ref[j].y,got[j].y);
        }
        assert(crcDotStep(start,end)==max(1,(end-start+71)/72));
    }
    printf("512 adaptive paths, 4096 sets plus boundary tests, peak %g\n",peak);
}
