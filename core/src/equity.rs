//! Range-weighted Monte Carlo and hand-strength tables.
//!
//! `simulate` deals every opponent a hand drawn from its weighted range (exact joint
//! distribution with card removal via whole-tuple rejection), completes the board, and
//! keeps every simulated showdown: our score, each opponent's score and combo. One sample
//! set then serves every candidate bet size (who continues is decided per sample later).

use crate::cards::{bit, COMBOS, NUM_COMBOS};
use crate::eval::{add_card, category, eval_masks, masks_of, FLUSH, STRAIGHT_HIGH};
use crate::rng::Rng;

pub struct Sampler {
    idx: Vec<u16>,
    cum: Vec<f64>,
    total: f64,
}

impl Sampler {
    pub fn new(weights: &[f32], dead: u64) -> Sampler {
        let mut idx = Vec::with_capacity(NUM_COMBOS);
        let mut cum = Vec::with_capacity(NUM_COMBOS);
        let mut total = 0.0f64;
        for (i, &(a, b)) in COMBOS.iter().enumerate() {
            let w = weights[i];
            if w > 0.0 && dead & (bit(a) | bit(b)) == 0 {
                total += w as f64;
                idx.push(i as u16);
                cum.push(total);
            }
        }
        if idx.is_empty() {
            for (i, &(a, b)) in COMBOS.iter().enumerate() {
                if dead & (bit(a) | bit(b)) == 0 {
                    total += 1.0;
                    idx.push(i as u16);
                    cum.push(total);
                }
            }
        }
        Sampler { idx, cum, total }
    }

    #[inline]
    pub fn sample(&self, rng: &mut Rng) -> u16 {
        let x = rng.unit() * self.total;
        let j = self.cum.partition_point(|&c| c <= x);
        self.idx[j.min(self.idx.len() - 1)]
    }

    /// First combo in the support not touching `taken` (rare fallback).
    fn first_free(&self, taken: u64) -> u16 {
        for &c in &self.idx {
            let (a, b) = COMBOS[c as usize];
            if taken & (bit(a) | bit(b)) == 0 {
                return c;
            }
        }
        for (i, &(a, b)) in COMBOS.iter().enumerate() {
            if taken & (bit(a) | bit(b)) == 0 {
                return i as u16;
            }
        }
        0
    }
}

pub struct Showdowns {
    pub n: usize,
    pub k: usize,
    pub my: Vec<u32>,
    pub opp: Vec<u32>,     // n * k, row-major
    pub combos: Vec<u16>,  // n * k
}

#[inline]
fn draw_opponents(samplers: &[Sampler], dead: u64, rng: &mut Rng, out: &mut [u16]) -> u64 {
    let k = samplers.len();
    for _ in 0..64 {
        let mut taken = dead;
        let mut ok = true;
        for i in 0..k {
            let c = samplers[i].sample(rng);
            let (a, b) = COMBOS[c as usize];
            let m = bit(a) | bit(b);
            if taken & m != 0 {
                ok = false;
                break;
            }
            taken |= m;
            out[i] = c;
        }
        if ok {
            return taken;
        }
    }
    // Sequential fallback (only for extremely overlapping narrow ranges).
    let mut taken = dead;
    for i in 0..k {
        let mut chosen = None;
        for _ in 0..200 {
            let c = samplers[i].sample(rng);
            let (a, b) = COMBOS[c as usize];
            if taken & (bit(a) | bit(b)) == 0 {
                chosen = Some(c);
                break;
            }
        }
        let c = chosen.unwrap_or_else(|| samplers[i].first_free(taken));
        let (a, b) = COMBOS[c as usize];
        taken |= bit(a) | bit(b);
        out[i] = c;
    }
    taken
}

fn simulate_chunk(hero: [u8; 2], board: &[u8], samplers: &[Sampler], rng: &mut Rng,
                  my: &mut [u32], opp: &mut [u32], combos: &mut [u16]) {
    let k = samplers.len();
    let mut dead = bit(hero[0]) | bit(hero[1]);
    for &c in board {
        dead |= bit(c);
    }
    let board_masks = masks_of(board);
    let need = 5 - board.len();
    for s in 0..my.len() {
        let row = &mut combos[s * k..(s + 1) * k];
        let mut taken = draw_opponents(samplers, dead, rng, row);
        let mut bm = board_masks;
        for _ in 0..need {
            loop {
                let c = rng.below(52) as u8;
                if taken & bit(c) == 0 {
                    taken |= bit(c);
                    bm = add_card(bm, c);
                    break;
                }
            }
        }
        my[s] = eval_masks(add_card(add_card(bm, hero[0]), hero[1]));
        for i in 0..k {
            let (a, b) = COMBOS[row[i] as usize];
            opp[s * k + i] = eval_masks(add_card(add_card(bm, a), b));
        }
    }
}

pub fn simulate(hero: [u8; 2], board: &[u8], ranges: &[&[f32]], n: usize, seed: u64, threads: usize) -> Showdowns {
    let k = ranges.len();
    let mut dead = bit(hero[0]) | bit(hero[1]);
    for &c in board {
        dead |= bit(c);
    }
    let samplers: Vec<Sampler> = ranges.iter().map(|w| Sampler::new(w, dead)).collect();
    let mut my = vec![0u32; n];
    let mut opp = vec![0u32; n * k];
    let mut combos = vec![0u16; n * k];
    let threads = threads.max(1).min(n.max(1));
    if threads == 1 || n < 2048 {
        let mut rng = Rng::new(seed);
        simulate_chunk(hero, board, &samplers, &mut rng, &mut my, &mut opp, &mut combos);
    } else {
        let per = (n + threads - 1) / threads;
        std::thread::scope(|scope| {
            let my_chunks = my.chunks_mut(per);
            let opp_chunks = opp.chunks_mut(per * k.max(1));
            let combo_chunks = combos.chunks_mut(per * k.max(1));
            for (t, ((m, o), c)) in my_chunks.zip(opp_chunks).zip(combo_chunks).enumerate() {
                let samplers = &samplers;
                scope.spawn(move || {
                    let mut rng = Rng::new(seed ^ ((t as u64 + 1).wrapping_mul(0x9E3779B97F4A7C15)));
                    simulate_chunk(hero, board, samplers, &mut rng, m, o, c);
                });
            }
        });
    }
    Showdowns { n, k, my, opp, combos }
}

/// Equity against `n_opp` uniformly random hands (what most simple bots compute).
/// Ties are split: a share of 1 / (number of tied best hands).
pub fn equity_vs_random(hero: [u8; 2], board: &[u8], n_opp: usize, n: usize, seed: u64) -> f64 {
    if n_opp == 0 {
        return 1.0;
    }
    let mut rng = Rng::new(seed);
    let mut dead = bit(hero[0]) | bit(hero[1]);
    for &c in board {
        dead |= bit(c);
    }
    let board_masks = masks_of(board);
    let need = 5 - board.len();
    let mut total = 0.0f64;
    let mut cards = [0u8; 2 * 22 + 5];
    for _ in 0..n {
        let mut taken = dead;
        let count = 2 * n_opp + need;
        for j in 0..count {
            loop {
                let c = rng.below(52) as u8;
                if taken & bit(c) == 0 {
                    taken |= bit(c);
                    cards[j] = c;
                    break;
                }
            }
        }
        let mut bm = board_masks;
        for j in 0..need {
            bm = add_card(bm, cards[2 * n_opp + j]);
        }
        let mine = eval_masks(add_card(add_card(bm, hero[0]), hero[1]));
        let mut best = 0u32;
        let mut ties = 0u32;
        let mut lost = false;
        for i in 0..n_opp {
            let s = eval_masks(add_card(add_card(bm, cards[2 * i]), cards[2 * i + 1]));
            if s > mine {
                lost = true;
                break;
            }
            if s == mine {
                ties += 1;
            }
            best = best.max(s);
        }
        let _ = best;
        if !lost {
            total += 1.0 / (1 + ties) as f64;
        }
    }
    total / n as f64
}

fn straight_outs(mask: u32) -> u32 {
    let mut outs = 0;
    for r in 0..13 {
        if mask >> r & 1 == 0 && STRAIGHT_HIGH[(mask | 1 << r) as usize] != 0 {
            outs |= 1 << r;
        }
    }
    outs
}

/// Strength of each of the 1326 combos on this board, as used to order a range (RangeEV):
/// made-hand percentile among all live combos (ties share the midpoint), plus a bonus for
/// flush / open-ended / gutshot draws on the flop and turn. -1 for combos using a board card.
/// Preflop (empty board) is not handled here (the caller uses its preflop table).
pub fn board_strength(board: &[u8]) -> Vec<f32> {
    let mut dead = 0u64;
    for &c in board {
        dead |= bit(c);
    }
    let bm = masks_of(board);
    let mut valid: Vec<(u32, u16)> = Vec::with_capacity(NUM_COMBOS);
    for (i, &(a, b)) in COMBOS.iter().enumerate() {
        if dead & (bit(a) | bit(b)) == 0 {
            valid.push((eval_masks(add_card(add_card(bm, a), b)), i as u16));
        }
    }
    valid.sort_unstable();
    let count = valid.len();
    let mut strength = vec![-1.0f32; NUM_COMBOS];
    let mut made = vec![0u32; NUM_COMBOS];
    let mut start = 0;
    while start < count {
        let mut end = start;
        let v = valid[start].0;
        while end < count && valid[end].0 == v {
            end += 1;
        }
        let p = (start as f64 + (end - start) as f64 / 2.0) / count as f64;
        for j in start..end {
            strength[valid[j].1 as usize] = p as f32;
            made[valid[j].1 as usize] = v;
        }
        start = end;
    }
    let bonus = match board.len() {
        3 => Some((0.22f32, 0.14f32, 0.05f32)),
        4 => Some((0.14, 0.08, 0.03)),
        _ => None,
    };
    if let Some((flush, open, gut)) = bonus {
        let mut suit_counts = [0u32; 4];
        let mut board_mask = 0u32;
        for &c in board {
            suit_counts[(c & 3) as usize] += 1;
            board_mask |= 1 << (c >> 2);
        }
        let board_outs = straight_outs(board_mask);
        for &(_, i) in &valid {
            let i = i as usize;
            let (a, b) = COMBOS[i];
            let mut score = strength[i];
            if category(made[i]) < FLUSH {
                let (sa, sb) = ((a & 3) as usize, (b & 3) as usize);
                let same = (sa == sb) as u32;
                if suit_counts[sa] + 1 + same == 4 || suit_counts[sb] + 1 + same == 4 {
                    score += flush;
                }
            }
            let mask = board_mask | 1 << (a >> 2) | 1 << (b >> 2);
            if STRAIGHT_HIGH[mask as usize] == 0 {
                let own = (straight_outs(mask) & !board_outs).count_ones();
                if own >= 2 {
                    score += open;
                } else if own == 1 {
                    score += gut;
                }
            }
            strength[i] = score;
        }
    }
    strength
}

/// Where each combo sits inside a weighted range, 0 (weakest) .. 1 (strongest); combos with
/// equal strength share the midpoint of their group. Invalid combos (strength < 0) get 0.
pub fn range_percentiles(weights: &[f32], strength: &[f32]) -> Vec<f32> {
    let mut order: Vec<u16> = (0..NUM_COMBOS as u16).filter(|&i| strength[i as usize] >= 0.0).collect();
    order.sort_unstable_by(|&a, &b| strength[a as usize].partial_cmp(&strength[b as usize]).unwrap());
    let total: f64 = order.iter().map(|&i| weights[i as usize] as f64).sum();
    let mut u = vec![0.0f32; NUM_COMBOS];
    if total <= 0.0 {
        return u;
    }
    let mut cumulative = 0.0f64;
    let mut k = 0;
    let n = order.len();
    while k < n {
        let v = strength[order[k] as usize];
        let mut end = k;
        let mut group = 0.0f64;
        while end < n && strength[order[end] as usize] == v {
            group += weights[order[end] as usize] as f64;
            end += 1;
        }
        let mid = ((cumulative + group / 2.0) / total) as f32;
        for j in k..end {
            u[order[j] as usize] = mid;
        }
        cumulative += group;
        k = end;
    }
    u
}
