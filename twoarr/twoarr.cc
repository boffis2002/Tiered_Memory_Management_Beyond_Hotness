// Two-object microbenchmark: SOAR vs hotness.
// A (1 GB): independent random loads, many in flight (high MLP)  -> many L3 misses, each cheap
// B (1 GB): dependent pointer chase, one miss at a time (MLP 1)  -> fewer misses, each a full stall
// Each round runs phase A (LA million loads) then phase B (LB million steps), long enough to fill
// several 200 ms perf-stat intervals, so SOAR sees a different AOL/stall in the two phases.
// Hotness (misses per byte) prefers A when LA > LB; SOAR (stall time per object) should prefer B
// when phase B takes longer. Usage: ./twoarr [rounds=5] [LA_millions=80] [LB_millions=20]
// Build: g++ -O2 -g -no-pie -fno-omit-frame-pointer -o twoarr twoarr.cc  (non-PIE: fixed call sites)
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>

static const int LOGN = 27;                 // 2^27 x 8 B = 1 GB per array
static const uint64_t N = 1ull << LOGN;

static double now()
{
    return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

int main(int argc, char **argv)
{
    int rounds = argc > 1 ? atoi(argv[1]) : 5;
    uint64_t la = (argc > 2 ? atoll(argv[2]) : 80) * 1000000ull;
    uint64_t lb = (argc > 3 ? atoll(argv[3]) : 20) * 1000000ull;

    uint64_t *A = new uint64_t[N];          // call site A
    uint64_t *B = new uint64_t[N];          // call site B
    for (uint64_t i = 0; i < N; i++) {
        A[i] = i;
        // full-period LCG modulo 2^LOGN (a = 1 mod 4, c odd): B is one cycle over all N slots,
        // in an order the hardware prefetcher cannot follow
        B[i] = (6364136223846793005ull * i + 1442695040888963407ull) & (N - 1);
    }
    printf("A %p B %p, %d rounds, LA %llu M, LB %llu M\n", (void *) A, (void *) B, rounds,
           (unsigned long long) (la / 1000000), (unsigned long long) (lb / 1000000));

    uint64_t sum = 0, p = 0;
    for (int r = 0; r < rounds; r++) {
        double t0 = now();
        for (uint64_t k = 0; k < la; k++)   // independent: index from k, not from loaded data
            sum += A[(k * 0x9E3779B97F4A7C15ull) >> (64 - LOGN)];
        double t1 = now();
        for (uint64_t k = 0; k < lb; k++)   // dependent: next index is the loaded value
            p = B[p];
        double t2 = now();
        printf("phaseA %.3f phaseB %.3f\n", t1 - t0, t2 - t1);
        printf("Trial Time: %.5f\n", t2 - t0);
    }
    printf("checksum %llu\n", (unsigned long long) (sum + p));
    return 0;
}
