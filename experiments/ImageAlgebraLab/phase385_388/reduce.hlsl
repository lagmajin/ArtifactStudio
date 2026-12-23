// Phase369 stage 2: reduce the tile partial sums and compute the gain.
//
// The reduction matches the CUDA reference (phase301_305/meter.cu): a single
// group sums the partials, then the gain is derived from the totals.
cbuffer Constants {uint2 Size; uint2 AreaOrigin; uint2 AreaSize; uint Mode;};
StructuredBuffer<float4> Partials;
RWStructuredBuffer<float4> Gain;
groupshared float4 acc[256];
float balance(float y,float c){return min(2.0,max(0.5,y/max(0.001,c)));}
[numthreads(256,1,1)]
void Reduce(uint3 gid:SV_GroupID,uint lane:SV_GroupIndex){
    uint count=((AreaSize.x+15)/16)*((AreaSize.y+15)/16);
    float4 s=0;
    for(uint i=lane;i<count;i+=256)s+=Partials[i];
    acc[lane]=s;
    GroupMemoryBarrierWithGroupSync();
    for(uint half=128u;half>0u;half>>=1u){
        if(lane<half)acc[lane]+=acc[lane+half];
        GroupMemoryBarrierWithGroupSync();
    }
    if(lane!=0)return;
    float4 a=acc[0];
    if(a.w==0.0){Gain[0]=float4(1,1,1,1);return;}
    if(Mode==305u){
        float y=(0.2126*a.x+0.7152*a.y+0.0722*a.z)/a.w;
        Gain[0]=float4(balance(y,a.x/a.w),balance(y,a.y/a.w),balance(y,a.z/a.w),1);
    }else{
        float y=a.x/a.w;
        if(Mode==302u)y=exp(y);
        if(Mode==303u)y=sqrt(y);
        float k=min(4.0,max(0.25,0.18/max(0.001,y)));
        Gain[0]=float4(k,k,k,1);
    }
}
