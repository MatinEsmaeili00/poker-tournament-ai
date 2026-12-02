//! Bit-parallel hand evaluator for 5, 6 or 7 cards, no large lookup tables.
//!
//! Score layout (higher is better), identical tie-breaks to the official engine's
//! `PokerEngine._evaluate_five` taken over the best 5-card subset:
//!
//! ```text
//! category << 20 | k1 << 16 | k2 << 12 | k3 << 8 | k4 << 4 | k5     (k = rank 2..14)
//! ```
//!
//! category: 8 straight flush, 7 quads, 6 full house, 5 flush, 4 straight, 3 trips,
//!           2 two pair, 1 pair, 0 high card.
//!
//! Key fact used: with at most 7 cards a flush can never coexist with quads or a full
//! house (quads/trips occupy distinct suits), so if any suit holds 5+ cards the answer is a
//! straight flush or a flush, and otherwise the four suit masks decide everything.

pub const HIGH_CARD: u32 = 0;
pub const PAIR: u32 = 1;
pub const TWO_PAIR: u32 = 2;
pub const TRIPS: u32 = 3;
pub const STRAIGHT: u32 = 4;
pub const FLUSH: u32 = 5;
pub const FULL_HOUSE: u32 = 6;
pub const QUADS: u32 = 7;
pub const STRAIGHT_FLUSH: u32 = 8;

/// STRAIGHT_HIGH[mask] = engine rank (5..14) of the best straight in a 13-bit rank mask, 0 if none.
pub static STRAIGHT_HIGH: [u8; 8192] = build_straights();

const fn build_straights() -> [u8; 8192] {
    let mut t = [0u8; 8192];
    let mut m = 0;
    while m < 8192 {
        let mut high: i32 = 12;
        let mut found = 0u8;
        while high >= 4 {
            let w = 0b11111u32 << (high - 4);
            if (m as u32) & w == w {
                found = (high + 2) as u8;
                break;
            }
            high -= 1;
        }
        if found == 0 && (m as u32) & 0b1_0000_0000_1111 == 0b1_0000_0000_1111 {
            found = 5;
        }
        t[m] = found;
        m += 1;
    }
    t
}

#[inline(always)]
fn hi(m: u32) -> u32 {
    31 - m.leading_zeros()
}

#[inline(always)]
fn pack(cat: u32, k: [u32; 5]) -> u32 {
    (cat << 20) | (k[0] << 16) | (k[1] << 12) | (k[2] << 8) | (k[3] << 4) | k[4]
}

/// Top `n` ranks (as engine ranks 2..14) of a rank mask, padded with 0.
#[inline(always)]
fn top(mut m: u32, n: usize) -> [u32; 5] {
    let mut out = [0u32; 5];
    let mut i = 0;
    while i < n && m != 0 {
        let r = hi(m);
        out[i] = r + 2;
        m &= !(1 << r);
        i += 1;
    }
    out
}

/// Evaluate from the four 13-bit suit masks (suit index -> ranks present).
#[inline]
pub fn eval_masks(s: [u32; 4]) -> u32 {
    for &f in s.iter() {
        if f.count_ones() >= 5 {
            let sh = STRAIGHT_HIGH[f as usize] as u32;
            if sh != 0 {
                return pack(STRAIGHT_FLUSH, [sh, 0, 0, 0, 0]);
            }
            return pack(FLUSH, top(f, 5));
        }
    }
    let [a, b, c, d] = s;
    let all = a | b | c | d;
    let p4 = a & b & c & d;
    if p4 != 0 {
        let q = hi(p4);
        let k = hi(all & !(1 << q));
        return pack(QUADS, [q + 2, k + 2, 0, 0, 0]);
    }
    let p3 = (a & b & c) | (a & b & d) | (a & c & d) | (b & c & d);
    let p2 = (a & b) | (a & c) | (a & d) | (b & c) | (b & d) | (c & d);
    if p3 != 0 {
        let t = hi(p3);
        let rest = p2 & !(1 << t);
        if rest != 0 {
            return pack(FULL_HOUSE, [t + 2, hi(rest) + 2, 0, 0, 0]);
        }
    }
    let sh = STRAIGHT_HIGH[all as usize] as u32;
    if sh != 0 {
        return pack(STRAIGHT, [sh, 0, 0, 0, 0]);
    }
    if p3 != 0 {
        let t = hi(p3);
        let k = top(all & !(1 << t), 2);
        return pack(TRIPS, [t + 2, k[0], k[1], 0, 0]);
    }
    if p2 != 0 {
        let p = hi(p2);
        let rest = p2 & !(1 << p);
        if rest != 0 {
            let q = hi(rest);
            let k = hi(all & !(1 << p) & !(1 << q));
            return pack(TWO_PAIR, [p + 2, q + 2, k + 2, 0, 0]);
        }
        let k = top(all & !(1 << p), 3);
        return pack(PAIR, [p + 2, k[0], k[1], k[2], 0]);
    }
    pack(HIGH_CARD, top(all, 5))
}

#[inline]
pub fn masks_of(cards: &[u8]) -> [u32; 4] {
    let mut s = [0u32; 4];
    for &c in cards {
        s[(c & 3) as usize] |= 1 << (c >> 2);
    }
    s
}

#[inline]
pub fn add_card(mut s: [u32; 4], c: u8) -> [u32; 4] {
    s[(c & 3) as usize] |= 1 << (c >> 2);
    s
}

/// Evaluate 5..7 cards.
#[inline]
pub fn eval_cards(cards: &[u8]) -> u32 {
    eval_masks(masks_of(cards))
}

#[inline]
pub fn category(score: u32) -> u32 {
    score >> 20
}

#[cfg(test)]
mod tests {
    use super::*;

    fn parse(s: &str) -> Vec<u8> {
        s.split_whitespace()
            .map(|t| {
                let r = "23456789TJQKA".find(&t[0..1]).unwrap() as u8;
                let su = "hdcs".find(&t[1..2]).unwrap() as u8;
                r * 4 + su
            })
            .collect()
    }

    #[test]
    fn categories() {
        assert_eq!(category(eval_cards(&parse("Ah Kh Qh Jh Th 2c 3d"))), STRAIGHT_FLUSH);
        assert_eq!(category(eval_cards(&parse("Ah 2h 3h 4h 5h 9c 9d"))), STRAIGHT_FLUSH);
        assert_eq!(eval_cards(&parse("Ah 2h 3h 4h 5h 9c 9d")) >> 16 & 15, 5);
        assert_eq!(category(eval_cards(&parse("9h 9d 9c 9s Kh 2c 3d"))), QUADS);
        assert_eq!(category(eval_cards(&parse("9h 9d 9c Ks Kh 2c 3d"))), FULL_HOUSE);
        assert_eq!(category(eval_cards(&parse("9h 9d 9c Ks Kh Kc 3d"))), FULL_HOUSE);
        assert_eq!(eval_cards(&parse("9h 9d 9c Ks Kh Kc 3d")) >> 16 & 15, 13);
        assert_eq!(category(eval_cards(&parse("2h 7h 9h Jh Kh 2c 3d"))), FLUSH);
        assert_eq!(category(eval_cards(&parse("Ah 2d 3c 4s 5h 9c Kd"))), STRAIGHT);
        assert_eq!(category(eval_cards(&parse("9h 9d 9c 2s Kh 4c 3d"))), TRIPS);
        assert_eq!(category(eval_cards(&parse("9h 9d Kc 2s Kh 4c 3d"))), TWO_PAIR);
        assert_eq!(category(eval_cards(&parse("9h 9d Kc 2s Qh 4c 3d"))), PAIR);
        assert_eq!(category(eval_cards(&parse("9h 8d Kc 2s Qh 4c 3d"))), HIGH_CARD);
        // three pairs: kicker is the best remaining card, here the third pair
        let s = eval_cards(&parse("9h 9d Kc Ks 4h 4c 3d"));
        assert_eq!((s >> 16 & 15, s >> 12 & 15, s >> 8 & 15), (13, 9, 4));
    }
}
