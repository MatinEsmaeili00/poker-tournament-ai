// CUDA benchmark of the shared evaluator. nvcc -O3 -arch=native
// usage: bench_cuda hands.bin scores_out.bin
#include "eval.hpp"
#include <chrono>
#include <cstdio>
#include <vector>
#include <cuda_runtime.h>

static double now() { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }
#define CK(x) do { cudaError_t e = (x); if (e != cudaSuccess) { fprintf(stderr, "%s: %s\n", #x, cudaGetErrorString(e)); return 1; } } while (0)

__global__ void eval_kernel(const uint8_t* hands, uint32_t* out, size_t n) {
    size_t i = blockIdx.x * (size_t)blockDim.x + threadIdx.x;
    if (i < n) out[i] = eval7(hands + 7 * i);
}

__global__ void equity_kernel(uint8_t h0, uint8_t h1, int k, int per_thread, uint64_t seed, float* partial) {
    size_t tid = blockIdx.x * (size_t)blockDim.x + threadIdx.x;
    SplitMix rng(seed ^ (tid * 0x9E3779B97F4A7C15ull));
    const uint8_t hero[2] = {h0, h1};
    float s = 0;
    for (int i = 0; i < per_thread; ++i) s += trial(hero, nullptr, 0, k, rng);
    // block reduction
    __shared__ float buf[256];
    buf[threadIdx.x] = s; __syncthreads();
    for (int w = blockDim.x / 2; w > 0; w >>= 1) { if (threadIdx.x < w) buf[threadIdx.x] += buf[threadIdx.x + w]; __syncthreads(); }
    if (threadIdx.x == 0) partial[blockIdx.x] = buf[0];
}

static int equity(int k, long trials, int per_thread, double* eq, double* ms) {
    int block = 256; long threads = (trials + per_thread - 1) / per_thread; int grid = (int)((threads + block - 1) / block);
    float* d; CK(cudaMalloc(&d, grid * sizeof(float)));
    std::vector<float> h(grid);
    double t = now();
    equity_kernel<<<grid, block>>>(48, 49, k, per_thread, 99, d);
    CK(cudaMemcpy(h.data(), d, grid * sizeof(float), cudaMemcpyDeviceToHost));
    *ms = (now() - t) * 1e3;
    double s = 0; for (float x : h) s += x;
    *eq = s / ((double)grid * block * per_thread);
    cudaFree(d);
    return 0;
}

int main(int argc, char** argv) {
    if (argc < 3) { fprintf(stderr, "usage: bench_cuda hands.bin scores.bin\n"); return 1; }
    FILE* f = fopen(argv[1], "rb"); std::vector<uint8_t> hands;
    { uint8_t buf[1 << 16]; size_t r; while ((r = fread(buf, 1, sizeof buf, f)) > 0) hands.insert(hands.end(), buf, buf + r); }
    fclose(f);
    size_t n = hands.size() / 7;
    cudaDeviceProp p; CK(cudaGetDeviceProperties(&p, 0));
    printf("cuda device: %s, %d SMs, cc %d.%d\n", p.name, p.multiProcessorCount, p.major, p.minor);
    CK(cudaFree(0));  // init context
    uint8_t* dh; uint32_t* ds;
    CK(cudaMalloc(&dh, hands.size())); CK(cudaMalloc(&ds, n * 4));
    double t = now();
    CK(cudaMemcpy(dh, hands.data(), hands.size(), cudaMemcpyHostToDevice));
    double t1 = now();
    eval_kernel<<<(unsigned)((n + 255) / 256), 256>>>(dh, ds, n);
    CK(cudaDeviceSynchronize());
    double t2 = now();
    std::vector<uint32_t> scores(n);
    CK(cudaMemcpy(scores.data(), ds, n * 4, cudaMemcpyDeviceToHost));
    double t3 = now();
    printf("cuda eval7 kernel only: %.0f M hands/s; incl. transfers: %.0f M hands/s\n", n / (t2 - t1) / 1e6, n / (t3 - t) / 1e6);
    // second run (warm)
    t1 = now(); eval_kernel<<<(unsigned)((n + 255) / 256), 256>>>(dh, ds, n); CK(cudaDeviceSynchronize()); t2 = now();
    printf("cuda eval7 kernel warm: %.0f M hands/s\n", n / (t2 - t1) / 1e6);
    FILE* o = fopen(argv[2], "wb"); fwrite(scores.data(), 4, n, o); fclose(o);

    double eq, ms;
    for (int k : {1, 5}) {
        equity(k, 100000, 4, &eq, &ms);   // warm-up
        equity(k, 100000, 4, &eq, &ms);
        printf("cuda equity AA vs %d random, 100k trials: %.2f ms end-to-end eq=%.4f\n", k, ms, eq);
        equity(k, 1000000000L, 256, &eq, &ms);
        printf("cuda equity AA vs %d random, 1e9 trials: %.0f ms -> %.0f M trials/s eq=%.4f\n", k, ms, 1e9 / ms / 1e3, eq);
    }
    return 0;
}
