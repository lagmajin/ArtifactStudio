#include <cuda_runtime.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#define CHECK(call) do { cudaError_t status = (call); if (status != cudaSuccess) { \
    fprintf(stderr,"%d: %s\n",__LINE__,cudaGetErrorString(status)); exit(1); } } while (0)

constexpr int threads = 256;
__device__ void add(float4& a, float4 b) {
    a.x += b.x;
    a.y += b.y;
    a.z += b.z;
    a.w += b.w;
}

__device__ float4 sumBlock(float4 value) {
    __shared__ float4 buf[threads];
    int i = threadIdx.x;
    buf[i] = value;
    for (int step = threads/2; step; step /= 2) {
        __syncthreads();
        if (i < step) add(buf[i],buf[i+step]);
    }
    __syncthreads();
    return buf[0]; // only lane 0 consumes the result
}

__device__ float luma(float4 p) {
    return .2126f*p.x+.7152f*p.y+.0722f*p.z;
}

__global__ void meter(const float4* src, int n, int mode, float4* partial) {
    float4 acc{};
    for (int i = blockIdx.x*threads+threadIdx.x; i<n; i+=gridDim.x*threads) {
        float4 p = src[i];
        if (mode==304) {
            if (p.w>0) add(acc,make_float4(luma(p),0,0,p.w));
        } else if (p.w>.99f) {
            if (mode==305) add(acc,make_float4(p.x/p.w,p.y/p.w,p.z/p.w,1));
            else {
                float y = luma(p)/p.w;
                float v = mode==302 ? logf(fmaxf(.001f,y)) : mode==303 ? y*y : y;
                add(acc,make_float4(v,0,0,1));
            }
        }
    }
    float4 total = sumBlock(acc);
    if (!threadIdx.x) partial[blockIdx.x] = total;
}

__device__ float balance(float y, float c) {
    return fminf(2,fmaxf(.5f,y/fmaxf(.001f,c)));
}

__global__ void finish(const float4* partial, int count, int mode, float4* gain) {
    float4 v{};
    for (int i=threadIdx.x;i<count;i+=threads) add(v,partial[i]);
    float4 a = sumBlock(v);
    if (threadIdx.x) return;
    if (a.w==0) *gain = make_float4(1,1,1,1);
    else if (mode==305) {
        float y = luma(a)/a.w;
        *gain = make_float4(balance(y,a.x/a.w),balance(y,a.y/a.w),balance(y,a.z/a.w),1);
    } else {
        float y = a.x/a.w;
        if (mode==302) y = expf(y);
        if (mode==303) y = sqrtf(y);
        float k = fminf(4,fmaxf(.25f,.18f/fmaxf(.001f,y)));
        *gain = make_float4(k,k,k,1);
    }
}

__global__ void applyGain(const float4* src, float4* dst, const float4* gain, int n) {
    int i = blockIdx.x*threads+threadIdx.x;
    if (i<n) {
        float4 p = src[i];
        dst[i] = make_float4(p.x*gain->x,p.y*gain->y,p.z*gain->z,p.w);
    }
}

extern "C" __declspec(dllexport) void run(const float4* src, float4* dst, int n, int mode,
                                         float4* result, float* times) {
    int device = 0;
    cudaDeviceProp prop{};
    int count;
    CHECK(cudaGetDeviceCount(&count));
    for (int i=0;i<count;++i) {
        CHECK(cudaGetDeviceProperties(&prop,i));
        if (strstr(prop.name,"4070 Ti")) { device=i; break; }
    }
    CHECK(cudaSetDevice(device));
    CHECK(cudaGetDeviceProperties(&prop,device));
    printf("%s %d %d\n",prop.name,n,mode);
    int blocks = (n+threads-1)/threads;
    int groups = blocks<4096 ? blocks : 4096;
    size_t bytes = size_t(n)*sizeof(float4);
    float4 *a,*b,*partial,*gain;
    CHECK(cudaMalloc(&a,bytes));
    CHECK(cudaMalloc(&b,bytes));
    CHECK(cudaMalloc(&partial,groups*sizeof(float4)));
    CHECK(cudaMalloc(&gain,sizeof(float4)));
    CHECK(cudaMemcpy(a,src,bytes,cudaMemcpyHostToDevice));
    cudaEvent_t start,mid,end;
    CHECK(cudaEventCreate(&start));
    CHECK(cudaEventCreate(&mid));
    CHECK(cudaEventCreate(&end));
    for (int i=-5;i<20;++i) {
        CHECK(cudaEventRecord(start));
        meter<<<groups,threads>>>(a,n,mode,partial);
        finish<<<1,threads>>>(partial,groups,mode,gain);
        CHECK(cudaEventRecord(mid));
        applyGain<<<blocks,threads>>>(a,b,gain,n);
        CHECK(cudaEventRecord(end));
        CHECK(cudaEventSynchronize(end));
        if (i>=0) {
            CHECK(cudaEventElapsedTime(times+2*i,start,mid));
            CHECK(cudaEventElapsedTime(times+2*i+1,mid,end));
        }
    }
    CHECK(cudaMemcpy(result,gain,sizeof(float4),cudaMemcpyDeviceToHost));
    CHECK(cudaMemcpy(dst,b,bytes,cudaMemcpyDeviceToHost));
    CHECK(cudaEventDestroy(start));
    CHECK(cudaEventDestroy(mid));
    CHECK(cudaEventDestroy(end));
    CHECK(cudaFree(gain));
    CHECK(cudaFree(partial));
    CHECK(cudaFree(b));
    CHECK(cudaFree(a));
}
