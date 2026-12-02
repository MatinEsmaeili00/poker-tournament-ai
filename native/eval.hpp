// Same bit-parallel evaluator as core/src/eval.rs, usable from C++ and CUDA.
// Score: category << 20 | k1 << 16 | ... | k5 (engine-compatible tie-breaks).
#pragma once
#include <cstdint>

#ifdef __CUDACC__
#define HD __host__ __device__ __forceinline__
#else
#define HD inline
#endif

HD uint32_t hb(uint32_t m) {
#ifdef __CUDA_ARCH__
    return 31u - (uint32_t)__clz(m);
#else
    return 31u - (uint32_t)__builtin_clz(m);
#endif
}
HD int popc(uint32_t m) {
#ifdef __CUDA_ARCH__
    return __popc(m);
#else
    return __builtin_popcount(m);
#endif
}

HD uint32_t straight_high(uint32_t m) {
    for (int h = 12; h >= 4; --h) {
        uint32_t w = 0x1Fu << (h - 4);
        if ((m & w) == w) return (uint32_t)(h + 2);
    }
    return ((m & 0x100Fu) == 0x100Fu) ? 5u : 0u;
}

HD uint32_t pack(uint32_t cat, uint32_t a, uint32_t b, uint32_t c, uint32_t d, uint32_t e) {
    return (cat << 20) | (a << 16) | (b << 12) | (c << 8) | (d << 4) | e;
}

HD void topn(uint32_t m, int n, uint32_t* out) {
    for (int i = 0; i < 5; ++i) out[i] = 0;
    for (int i = 0; i < n && m; ++i) { uint32_t r = hb(m); out[i] = r + 2; m &= ~(1u << r); }
}

HD uint32_t eval_masks(uint32_t s0, uint32_t s1, uint32_t s2, uint32_t s3) {
    uint32_t s[4] = {s0, s1, s2, s3};
    uint32_t k[5];
    for (int i = 0; i < 4; ++i) {
        if (popc(s[i]) >= 5) {
            uint32_t sh = straight_high(s[i]);
            if (sh) return pack(8, sh, 0, 0, 0, 0);
            topn(s[i], 5, k);
            return pack(5, k[0], k[1], k[2], k[3], k[4]);
        }
    }
    uint32_t all = s0 | s1 | s2 | s3;
    uint32_t p4 = s0 & s1 & s2 & s3;
    if (p4) { uint32_t q = hb(p4); return pack(7, q + 2, hb(all & ~(1u << q)) + 2, 0, 0, 0); }
    uint32_t p3 = (s0 & s1 & s2) | (s0 & s1 & s3) | (s0 & s2 & s3) | (s1 & s2 & s3);
    uint32_t p2 = (s0 & s1) | (s0 & s2) | (s0 & s3) | (s1 & s2) | (s1 & s3) | (s2 & s3);
    if (p3) { uint32_t t = hb(p3); uint32_t rest = p2 & ~(1u << t); if (rest) return pack(6, t + 2, hb(rest) + 2, 0, 0, 0); }
    uint32_t sh = straight_high(all);
    if (sh) return pack(4, sh, 0, 0, 0, 0);
    if (p3) { uint32_t t = hb(p3); topn(all & ~(1u << t), 2, k); return pack(3, t + 2, k[0], k[1], 0, 0); }
    if (p2) {
        uint32_t p = hb(p2); uint32_t rest = p2 & ~(1u << p);
        if (rest) { uint32_t q = hb(rest); return pack(2, p + 2, q + 2, hb(all & ~(1u << p) & ~(1u << q)) + 2, 0, 0); }
        topn(all & ~(1u << p), 3, k); return pack(1, p + 2, k[0], k[1], k[2], 0);
    }
    topn(all, 5, k);
    return pack(0, k[0], k[1], k[2], k[3], k[4]);
}

HD uint32_t eval7(const uint8_t* c) {
    uint32_t s[4] = {0, 0, 0, 0};
    for (int i = 0; i < 7; ++i) s[c[i] & 3] |= 1u << (c[i] >> 2);
    return eval_masks(s[0], s[1], s[2], s[3]);
}

// xorshift-style RNG (splitmix64) usable on host and device.
struct SplitMix {
    uint64_t x;
    HD explicit SplitMix(uint64_t seed) : x(seed) {}
    HD uint64_t next() {
        uint64_t z = (x += 0x9E3779B97F4A7C15ull);
        z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
        z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
        return z ^ (z >> 31);
    }
    HD uint32_t below(uint32_t n) { return (uint32_t)(((next() >> 32) * (uint64_t)n) >> 32); }
};

// One Monte Carlo trial: hero vs n_opp random hands, completing a board from `board`/`nb`.
// Returns win share (1, 1/(ties+1) or 0).
HD float trial(const uint8_t hero[2], const uint8_t* board, int nb, int n_opp, SplitMix& rng) {
    uint64_t taken = (1ull << hero[0]) | (1ull << hero[1]);
    uint32_t s[4] = {0, 0, 0, 0};
    for (int i = 0; i < nb; ++i) { taken |= 1ull << board[i]; s[board[i] & 3] |= 1u << (board[i] >> 2); }
    uint8_t opp[18];
    for (int i = 0; i < 2 * n_opp; ++i) {
        uint32_t c; do { c = rng.below(52); } while (taken >> c & 1ull);
        taken |= 1ull << c; opp[i] = (uint8_t)c;
    }
    for (int i = nb; i < 5; ++i) {
        uint32_t c; do { c = rng.below(52); } while (taken >> c & 1ull);
        taken |= 1ull << c; s[c & 3] |= 1u << (c >> 2);
    }
    uint32_t h[4] = {s[0], s[1], s[2], s[3]};
    h[hero[0] & 3] |= 1u << (hero[0] >> 2); h[hero[1] & 3] |= 1u << (hero[1] >> 2);
    uint32_t mine = eval_masks(h[0], h[1], h[2], h[3]);
    int ties = 0;
    for (int i = 0; i < n_opp; ++i) {
        uint32_t o[4] = {s[0], s[1], s[2], s[3]};
        o[opp[2 * i] & 3] |= 1u << (opp[2 * i] >> 2); o[opp[2 * i + 1] & 3] |= 1u << (opp[2 * i + 1] >> 2);
        uint32_t v = eval_masks(o[0], o[1], o[2], o[3]);
        if (v > mine) return 0.0f;
        if (v == mine) ++ties;
    }
    return 1.0f / (float)(ties + 1);
}
