//! Native speed benchmark: evaluator throughput and range Monte Carlo latency.
use apex_core::{equity, eval, rng::Rng};
use std::time::Instant;

fn main() {
    // 10M random 7-card hands.
    let n = 10_000_000usize;
    let mut rng = Rng::new(7);
    let mut hands = Vec::with_capacity(n * 7);
    for _ in 0..n {
        let mut taken = 0u64;
        for _ in 0..7 {
            loop {
                let c = rng.below(52) as u8;
                if taken & (1 << c) == 0 { taken |= 1 << c; hands.push(c); break; }
            }
        }
    }
    let t = Instant::now();
    let mut acc = 0u64;
    for h in hands.chunks_exact(7) { acc = acc.wrapping_add(eval::eval_cards(h) as u64); }
    let dt = t.elapsed().as_secs_f64();
    println!("eval7 single-thread: {:.1} M hands/s ({:.2} ns/hand) [checksum {}]", n as f64 / dt / 1e6, dt * 1e9 / n as f64, acc % 1000);

    let uniform = vec![1.0f32; 1326];
    for &k in &[1usize, 2, 5] {
        for &threads in &[1usize, 4, 16] {
            let ranges: Vec<&[f32]> = (0..k).map(|_| uniform.as_slice()).collect();
            let samples = 100_000;
            let t = Instant::now();
            let sd = equity::simulate([48, 49], &[], &ranges, samples, 1, threads);
            let dt = t.elapsed().as_secs_f64();
            let mut eq = 0.0;
            for s in 0..samples {
                let best = (0..k).map(|i| sd.opp[s * k + i]).max().unwrap();
                if sd.my[s] > best { eq += 1.0 } else if sd.my[s] == best { eq += 0.5 }
            }
            println!("simulate AA vs {k} random ranges, {threads:>2} threads: {:.2} M samples/s, 100k in {:.1} ms (equity {:.3})",
                     samples as f64 / dt / 1e6, dt * 1e3, eq / samples as f64);
        }
    }
}
