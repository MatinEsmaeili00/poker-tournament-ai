// C++ benchmark of the shared evaluator: g++ -O3 -march=native -fopenmp
// usage: bench_cpp hands.bin scores_out.bin
#include "eval.hpp"
#include <chrono>
#include <cstdio>
#include <vector>
#include <omp.h>

static double now() { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }

int main(int argc, char** argv) {
    if (argc < 3) { fprintf(stderr, "usage: bench_cpp hands.bin scores.bin\n"); return 1; }
    FILE* f = fopen(argv[1], "rb"); std::vector<uint8_t> hands;
    { uint8_t buf[1 << 16]; size_t r; while ((r = fread(buf, 1, sizeof buf, f)) > 0) hands.insert(hands.end(), buf, buf + r); }
    fclose(f);
    size_t n = hands.size() / 7;
    std::vector<uint32_t> scores(n);
    double t = now();
    for (size_t i = 0; i < n; ++i) scores[i] = eval7(&hands[7 * i]);
    double dt = now() - t;
    printf("cpp eval7 1 thread: %.1f M hands/s (%.2f ns/hand)\n", n / dt / 1e6, dt * 1e9 / n);
    int threads = omp_get_max_threads();
    t = now();
    #pragma omp parallel for schedule(static)
    for (long i = 0; i < (long)n; ++i) scores[i] = eval7(&hands[7 * i]);
    dt = now() - t;
    printf("cpp eval7 %d threads: %.1f M hands/s\n", threads, n / dt / 1e6);
    FILE* o = fopen(argv[2], "wb"); fwrite(scores.data(), 4, n, o); fclose(o);

    const uint8_t hero[2] = {48, 49};   // Ah Ad
    for (int k : {1, 5}) {
        SplitMix rng(1); double sum = 0; int trials = 100000;
        t = now();
        for (int i = 0; i < trials; ++i) sum += trial(hero, nullptr, 0, k, rng);
        dt = now() - t;
        printf("cpp equity AA vs %d random, 100k trials 1 thread: %.2f ms (%.2f M trials/s) eq=%.4f\n", k, dt * 1e3, trials / dt / 1e6, sum / trials);
        long big = 20000000; double total = 0; t = now();
        #pragma omp parallel reduction(+:total)
        {
            SplitMix r(1234 + omp_get_thread_num());
            #pragma omp for
            for (long i = 0; i < big; ++i) total += trial(hero, nullptr, 0, k, r);
        }
        dt = now() - t;
        printf("cpp equity AA vs %d random, 20M trials %d threads: %.1f M trials/s eq=%.4f\n", k, threads, big / dt / 1e6, total / big);
    }
    return 0;
}
