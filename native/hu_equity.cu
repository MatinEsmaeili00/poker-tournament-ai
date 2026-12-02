// Heads-up preflop all-in equity of every combo vs every combo (1326 x 1326), Monte Carlo on GPU.
// equity[i][j] = P(combo i beats combo j) + 0.5 P(tie); conflicting combos -> -1.
// usage: hu_equity OUT.f32 [samples_per_pair]
#include "eval.hpp"
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <cuda_runtime.h>

#define CK(x) do { cudaError_t e = (x); if (e != cudaSuccess) { fprintf(stderr, "%s: %s\n", #x, cudaGetErrorString(e)); return 1; } } while (0)

__constant__ uint8_t COMBO_A[1326];
__constant__ uint8_t COMBO_B[1326];

__global__ void pair_kernel(int samples, uint64_t seed, float* out) {
    int i = blockIdx.x;                          // row combo
    for (int j = threadIdx.x; j < 1326; j += blockDim.x) {
        if (j <= i) continue;                    // upper triangle; mirrored on the host
        uint8_t a0 = COMBO_A[i], a1 = COMBO_B[i], b0 = COMBO_A[j], b1 = COMBO_B[j];
        uint64_t hole = (1ull << a0) | (1ull << a1);
        uint64_t opp = (1ull << b0) | (1ull << b1);
        if (hole & opp) { out[i * 1326 + j] = -1.0f; continue; }
        SplitMix rng(seed ^ ((uint64_t)(i * 1326 + j) * 0x9E3779B97F4A7C15ull));
        float total = 0.0f;
        for (int s = 0; s < samples; ++s) {
            uint64_t taken = hole | opp;
            uint32_t m[4] = {0, 0, 0, 0};
            for (int k = 0; k < 5; ++k) {
                uint32_t c; do { c = rng.below(52); } while (taken >> c & 1ull);
                taken |= 1ull << c; m[c & 3] |= 1u << (c >> 2);
            }
            uint32_t x[4] = {m[0], m[1], m[2], m[3]}, y[4] = {m[0], m[1], m[2], m[3]};
            x[a0 & 3] |= 1u << (a0 >> 2); x[a1 & 3] |= 1u << (a1 >> 2);
            y[b0 & 3] |= 1u << (b0 >> 2); y[b1 & 3] |= 1u << (b1 >> 2);
            uint32_t va = eval_masks(x[0], x[1], x[2], x[3]), vb = eval_masks(y[0], y[1], y[2], y[3]);
            total += va > vb ? 1.0f : (va == vb ? 0.5f : 0.0f);
        }
        out[i * 1326 + j] = total / samples;
    }
}

int main(int argc, char** argv) {
    if (argc < 2) { fprintf(stderr, "usage: hu_equity OUT.f32 [samples]\n"); return 1; }
    int samples = argc > 2 ? atoi(argv[2]) : 20000;
    uint8_t A[1326], B[1326]; int n = 0;
    for (int a = 0; a < 52; ++a) for (int b = a + 1; b < 52; ++b) { A[n] = a; B[n] = b; ++n; }
    CK(cudaMemcpyToSymbol(COMBO_A, A, 1326)); CK(cudaMemcpyToSymbol(COMBO_B, B, 1326));
    float* d; CK(cudaMalloc(&d, 1326 * 1326 * sizeof(float)));
    auto t = std::chrono::steady_clock::now();
    pair_kernel<<<1326, 256>>>(samples, 12345, d);
    CK(cudaDeviceSynchronize());
    double secs = std::chrono::duration<double>(std::chrono::steady_clock::now() - t).count();
    std::vector<float> h(1326 * 1326);
    CK(cudaMemcpy(h.data(), d, h.size() * sizeof(float), cudaMemcpyDeviceToHost));
    for (int i = 0; i < 1326; ++i) {
        h[i * 1326 + i] = -1.0f;
        for (int j = i + 1; j < 1326; ++j) h[j * 1326 + i] = h[i * 1326 + j] < 0 ? -1.0f : 1.0f - h[i * 1326 + j];
    }
    FILE* f = fopen(argv[1], "wb"); fwrite(h.data(), sizeof(float), h.size(), f); fclose(f);
    double trials = 1326.0 * 1325.0 / 2.0 * samples;
    printf("hu_equity: %d samples/pair, %.3g trials in %.2f s on GPU (%.0f M trials/s)\n", samples, trials, secs, trials / secs / 1e6);
    return 0;
}
