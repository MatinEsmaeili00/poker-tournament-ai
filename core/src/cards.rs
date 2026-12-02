//! Cards are u8 in 0..52: rank index = c >> 2 (0 = deuce .. 12 = ace),
//! suit index = c & 3 (0 hearts, 1 diamonds, 2 clubs, 3 spades) — the same encoding as
//! the RangeEV bot, so ranges and tables can be shared with Python.
//!
//! A "combo" is one of the 1326 two-card hands; COMBOS[i] = (low card, high card) in the
//! order `for a in 0..52 { for b in a+1..52 }`.

pub const NUM_COMBOS: usize = 1326;

pub const COMBOS: [(u8, u8); NUM_COMBOS] = build_combos();

const fn build_combos() -> [(u8, u8); NUM_COMBOS] {
    let mut out = [(0u8, 0u8); NUM_COMBOS];
    let mut i = 0;
    let mut a = 0;
    while a < 52 {
        let mut b = a + 1;
        while b < 52 {
            out[i] = (a as u8, b as u8);
            i += 1;
            b += 1;
        }
        a += 1;
    }
    out
}

/// Index of the combo (a, b) in COMBOS (order of a and b does not matter).
#[inline]
pub fn combo_index(a: u8, b: u8) -> usize {
    let (a, b) = if a < b { (a as usize, b as usize) } else { (b as usize, a as usize) };
    // combos before row a: sum_{i<a} (51 - i) = a*51 - a*(a-1)/2
    a * 51 - a * a.saturating_sub(1) / 2 + (b - a - 1)
}

#[inline]
pub fn rank(c: u8) -> u32 {
    (c >> 2) as u32
}

#[inline]
pub fn suit(c: u8) -> usize {
    (c & 3) as usize
}

#[inline]
pub fn bit(c: u8) -> u64 {
    1u64 << c
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn combo_index_roundtrip() {
        for (i, &(a, b)) in COMBOS.iter().enumerate() {
            assert_eq!(combo_index(a, b), i);
            assert_eq!(combo_index(b, a), i);
        }
    }
}
