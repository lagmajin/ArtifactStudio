// The inherited 16x16 glow + unsharp kernel, with the per channel affine grade
// (fourth stage) and one optional fifth stage folded into its last step.
//
// The body is the inherited kernel (phase161_165/Cached.hlsl) unchanged up to the
// grade, so with STAGE5=0 the result is bit identical to phase187/FusedGrade.hlsl.
//
// Compile time options
//   SKIP   omit the glow in tiles without a bright pixel (as the inherited kernel)
//   STAGE5 0 grade only
//          1 grade + hue rotation
//          2 grade + saturation
//          3 grade + 3D LUT, hardware trilinear
//          4 grade + 3D LUT, manual trilinear (8 loads)
//          5 grade + 3D LUT, tetrahedral (4 loads)
//          6 3D LUT then grade (order swapped)
//          7 grade + hue rotation + 3D LUT (three extra pointwise stages)
#ifndef STAGE5
#define STAGE5 0
#endif
#define LUT_HW (STAGE5==3 || STAGE5==6 || STAGE5==7)
#define LUT_MANUAL (STAGE5==4 || STAGE5==5)
cbuffer Params {uint2 Size;};
Texture2D<float4> Background;
RWTexture2D<float4> Output;
#if LUT_HW || LUT_MANUAL
Texture3D<float4> Lut;
#endif
#if LUT_HW
SamplerState LutSampler;
#endif
#ifndef GRADE_GAIN
#define GRADE_GAIN float3(1.02,1.0,0.98)
#endif
#ifndef GRADE_LIFT
#define GRADE_LIFT float3(0.01,-0.005,0.02)
#endif
static const float W[9]={1,8,28,56,70,56,28,8,1};

float3 grade(float3 c){return c*GRADE_GAIN+GRADE_LIFT;}

// Rodrigues rotation around the grey axis, 30 degrees.
float3 hueRotate(float3 c){
    const float a=0.5235987755982988;
    float ca=cos(a),sa=sin(a);
    float3 k=float3(0.5773502691896258,0.5773502691896258,0.5773502691896258);
    return c*ca+cross(k,c)*sa+k*dot(k,c)*(1-ca);
}

float3 saturateColor(float3 c){
    float l=dot(c,float3(0.2126,0.7152,0.0722));
    return lerp(float3(l,l,l),c,1.4);
}

#if LUT_HW
// Texel centre mapping so that 0 and 1 land on the outer texel centres.
float3 lutHardware(float3 c){
    uint w,h,d;Lut.GetDimensions(w,h,d);
    float3 n=float3(w,h,d);
    float3 uvw=(saturate(c)*(n-1)+0.5)/n;
    return Lut.SampleLevel(LutSampler,uvw,0).rgb;
}
#endif

#if LUT_MANUAL
int3 lutCell(float3 c,out float3 f,out int3 hi){
    uint w,h,d;Lut.GetDimensions(w,h,d);
    int3 size=int3(w,h,d);
    float3 t=saturate(c)*float3(size-1);
    int3 lo=int3(floor(t));
    f=t-lo;
    hi=min(lo+1,size-1);
    return lo;
}

float3 lutManual(float3 c){
    float3 f;int3 lo,hi;
    lo=lutCell(c,f,hi);
    float3 c000=Lut.Load(int4(lo.x,lo.y,lo.z,0)).rgb;
    float3 c100=Lut.Load(int4(hi.x,lo.y,lo.z,0)).rgb;
    float3 c010=Lut.Load(int4(lo.x,hi.y,lo.z,0)).rgb;
    float3 c110=Lut.Load(int4(hi.x,hi.y,lo.z,0)).rgb;
    float3 c001=Lut.Load(int4(lo.x,lo.y,hi.z,0)).rgb;
    float3 c101=Lut.Load(int4(hi.x,lo.y,hi.z,0)).rgb;
    float3 c011=Lut.Load(int4(lo.x,hi.y,hi.z,0)).rgb;
    float3 c111=Lut.Load(int4(hi.x,hi.y,hi.z,0)).rgb;
    return lerp(lerp(lerp(c000,c100,f.x),lerp(c010,c110,f.x),f.y),
                lerp(lerp(c001,c101,f.x),lerp(c011,c111,f.x),f.y),f.z);
}

// Four corners of the tetrahedron that contains the sample.
float3 lutTetrahedral(float3 c){
    float3 f;int3 lo,hi;
    lo=lutCell(c,f,hi);
    float3 c000=Lut.Load(int4(lo.x,lo.y,lo.z,0)).rgb;
    float3 c111=Lut.Load(int4(hi.x,hi.y,hi.z,0)).rgb;
    float f1,f2,f3;int3 a1,a2;
    if(f.x>=f.y){
        if(f.y>=f.z){f1=f.x;f2=f.y;f3=f.z;a1=int3(1,0,0);a2=int3(1,1,0);}
        else if(f.x>=f.z){f1=f.x;f2=f.z;f3=f.y;a1=int3(1,0,0);a2=int3(1,0,1);}
        else{f1=f.z;f2=f.x;f3=f.y;a1=int3(0,0,1);a2=int3(1,0,1);}
    }else{
        if(f.x>=f.z){f1=f.y;f2=f.x;f3=f.z;a1=int3(0,1,0);a2=int3(1,1,0);}
        else if(f.y>=f.z){f1=f.y;f2=f.z;f3=f.x;a1=int3(0,1,0);a2=int3(0,1,1);}
        else{f1=f.z;f2=f.y;f3=f.x;a1=int3(0,0,1);a2=int3(0,1,1);}
    }
    int3 p1=min(lo+a1,hi),p2=min(lo+a2,hi);
    float3 c1=Lut.Load(int4(p1,0)).rgb;
    float3 c2=Lut.Load(int4(p2,0)).rgb;
    return (1-f1)*c000+(f1-f2)*c1+(f2-f3)*c2+f3*c111;
}
#endif

groupshared float4 tile[1024];
groupshared float3 row[768];
#if SKIP
groupshared uint activeTile;
#endif
[numthreads(16,16,1)]
void PairCS(uint3 gid:SV_GroupID,uint lane:SV_GroupIndex,uint3 id:SV_DispatchThreadID){
    int2 o=int2(gid.xy)*16;
    int2 last=int2(Size)-1;
#if SKIP
    if(lane==0)activeTile=0;
    bool bright=false;
#endif
    for(int k=lane;k<1024;k+=256){
        int2 p=clamp(o+int2(k%32-8,k/32-8),0,last);
        float4 c=Background.Load(int3(p,0));
        tile[k]=c;
#if SKIP
        bright=bright||any(c.rgb>1);
#endif
    }
    GroupMemoryBarrierWithGroupSync();
#if SKIP
    if(bright)InterlockedOr(activeTile,1);
    GroupMemoryBarrierWithGroupSync();
    [branch] if(activeTile!=0){
#endif
        for(int k=lane;k<768;k+=256){
            int x=clamp(o.x+k%24-4,0,last.x)-o.x+4;
            precise float3 s=0;
            [unroll] for(int i=0;i<9;i++)s+=W[i]*max(tile[(k/24)*32+x+i].rgb-1,0);
            row[k]=s/256;
        }
        GroupMemoryBarrierWithGroupSync();
        for(int k=lane;k<576;k+=256){
            int y=clamp(o.y+k/24-4,0,last.y)-o.y+4;
            precise float3 s=0;
            [unroll] for(int i=0;i<9;i++)s+=W[i]*row[(y+i)*24+k%24];
            int center=(k/24+4)*32+k%24+4;
            float4 c=tile[center];
            precise float3 glow=c.rgb+.5*(s/256);
            tile[center]=float4(glow,c.a);
        }
        GroupMemoryBarrierWithGroupSync();
#if SKIP
    }
#endif
    for(int k=lane;k<384;k+=256){
        precise float3 s=0;
        [unroll] for(int i=0;i<9;i++)s+=W[i]*tile[(k/16+4)*32+k%16+4+i].rgb;
        row[k]=s/256;
    }
    GroupMemoryBarrierWithGroupSync();
    if(any(id.xy>=Size))return;
    precise float3 s=0;
    [unroll] for(int i=0;i<9;i++)s+=W[i]*row[lane+16*i];
    float4 c=tile[(lane/16+8)*32+lane%16+8];
    precise float3 rgb=c.rgb+.75*(c.rgb-s/256);
#if STAGE5==6
    // The fifth stage before the fourth: the LUT runs on the raw unsharp result.
    precise float3 outRgb=grade(lutHardware(rgb));
#else
    precise float3 graded=grade(rgb);
#if STAGE5==7
    graded=hueRotate(graded);
#endif
#if STAGE5==1
    graded=hueRotate(graded);
#elif STAGE5==2
    graded=saturateColor(graded);
#elif STAGE5==3 || STAGE5==7
    graded=lutHardware(graded);
#elif STAGE5==4
    graded=lutManual(graded);
#elif STAGE5==5
    graded=lutTetrahedral(graded);
#endif
    precise float3 outRgb=graded;
#endif
    Output[id.xy]=float4(outRgb,c.a);
}
