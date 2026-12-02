//! apex_core: fast poker primitives for the tournament bot.
//!
//! Rust is used where it measurably wins (see PROGRESS.md benchmarks): hand evaluation,
//! range-weighted Monte Carlo, hand-strength tables. The Python layer keeps the protocol,
//! tracking and decision logic.

pub mod cards;
pub mod equity;
pub mod eval;
pub mod rng;

#[cfg(feature = "python")]
mod python {
    use super::*;
    use numpy::ndarray::Array2;
    use numpy::{IntoPyArray, PyArray1, PyArray2, PyReadonlyArray1, PyReadonlyArray2, PyArrayMethods};
    use pyo3::exceptions::PyValueError;
    use pyo3::prelude::*;

    fn check_cards(cards: &[u8]) -> PyResult<()> {
        let mut seen = 0u64;
        for &c in cards {
            if c >= 52 {
                return Err(PyValueError::new_err("card out of range 0..52"));
            }
            if seen & (1 << c) != 0 {
                return Err(PyValueError::new_err("duplicate card"));
            }
            seen |= 1 << c;
        }
        Ok(())
    }

    /// Score of 5..7 cards (higher wins), engine-compatible tie-breaks.
    #[pyfunction]
    fn eval_cards(cards: Vec<u8>) -> PyResult<u32> {
        if cards.len() < 5 || cards.len() > 7 {
            return Err(PyValueError::new_err("need 5..7 cards"));
        }
        check_cards(&cards)?;
        Ok(eval::eval_cards(&cards))
    }

    /// Evaluate many hands at once: uint8 array (m, c) with c in 5..7.
    #[pyfunction]
    fn eval_batch<'py>(py: Python<'py>, hands: PyReadonlyArray2<'py, u8>) -> PyResult<Bound<'py, PyArray1<u32>>> {
        let view = hands.as_array();
        let cols = view.ncols();
        if !(5..=7).contains(&cols) {
            return Err(PyValueError::new_err("need 5..7 columns"));
        }
        let rows: Vec<Vec<u8>> = view.rows().into_iter().map(|r| r.to_vec()).collect();
        let out: Vec<u32> = py.allow_threads(|| rows.iter().map(|r| eval::eval_cards(r)).collect());
        Ok(out.into_pyarray(py))
    }

    /// Range-weighted Monte Carlo. ranges: float32 (k, 1326). Returns
    /// (my_scores uint32[n], opp_scores uint32[n, k], opp_combos uint16[n, k]).
    #[pyfunction]
    #[pyo3(signature = (hero, board, ranges, n, seed, threads=1))]
    fn simulate<'py>(py: Python<'py>, hero: Vec<u8>, board: Vec<u8>, ranges: PyReadonlyArray2<'py, f32>,
                     n: usize, seed: u64, threads: usize)
                     -> PyResult<(Bound<'py, PyArray1<u32>>, Bound<'py, PyArray2<u32>>, Bound<'py, PyArray2<u16>>)> {
        if hero.len() != 2 || board.len() > 5 || board.len() == 1 || board.len() == 2 {
            return Err(PyValueError::new_err("hero needs 2 cards, board 0/3/4/5"));
        }
        let mut all = hero.clone();
        all.extend_from_slice(&board);
        check_cards(&all)?;
        let view = ranges.as_array();
        if view.ncols() != cards::NUM_COMBOS {
            return Err(PyValueError::new_err("ranges must have 1326 columns"));
        }
        let k = view.nrows();
        if k == 0 || k > 22 || n == 0 {
            return Err(PyValueError::new_err("need 1..22 opponents and n > 0"));
        }
        let rows: Vec<Vec<f32>> = view.rows().into_iter().map(|r| r.to_vec()).collect();
        let sd = py.allow_threads(|| {
            let refs: Vec<&[f32]> = rows.iter().map(|r| r.as_slice()).collect();
            equity::simulate([hero[0], hero[1]], &board, &refs, n, seed, threads)
        });
        let opp = Array2::from_shape_vec((n, k), sd.opp).unwrap();
        let combos = Array2::from_shape_vec((n, k), sd.combos).unwrap();
        Ok((sd.my.into_pyarray(py), opp.into_pyarray(py), combos.into_pyarray(py)))
    }

    /// Equity vs n_opp uniformly random hands (ties split).
    #[pyfunction]
    fn equity_vs_random(py: Python<'_>, hero: Vec<u8>, board: Vec<u8>, n_opp: usize, n: usize, seed: u64) -> PyResult<f64> {
        if hero.len() != 2 || board.len() > 5 || n_opp > 22 || n == 0 {
            return Err(PyValueError::new_err("bad arguments"));
        }
        let mut all = hero.clone();
        all.extend_from_slice(&board);
        check_cards(&all)?;
        Ok(py.allow_threads(|| equity::equity_vs_random([hero[0], hero[1]], &board, n_opp, n, seed)))
    }

    /// Strength of each combo on a 3/4/5-card board (made-hand percentile + draw bonus); -1 = dead.
    #[pyfunction]
    fn board_strength<'py>(py: Python<'py>, board: Vec<u8>) -> PyResult<Bound<'py, PyArray1<f32>>> {
        if !(3..=5).contains(&board.len()) {
            return Err(PyValueError::new_err("board must have 3..5 cards"));
        }
        check_cards(&board)?;
        Ok(equity::board_strength(&board).into_pyarray(py))
    }

    /// Position of each combo inside a weighted range (0 weakest .. 1 strongest).
    #[pyfunction]
    fn range_percentiles<'py>(py: Python<'py>, weights: PyReadonlyArray1<'py, f32>, strength: PyReadonlyArray1<'py, f32>)
                              -> PyResult<Bound<'py, PyArray1<f32>>> {
        let w = weights.as_slice()?;
        let s = strength.as_slice()?;
        if w.len() != cards::NUM_COMBOS || s.len() != cards::NUM_COMBOS {
            return Err(PyValueError::new_err("need 1326 weights and strengths"));
        }
        Ok(equity::range_percentiles(w, s).into_pyarray(py))
    }

    #[pymodule]
    fn apex_core(m: &Bound<'_, PyModule>) -> PyResult<()> {
        m.add_function(wrap_pyfunction!(eval_cards, m)?)?;
        m.add_function(wrap_pyfunction!(eval_batch, m)?)?;
        m.add_function(wrap_pyfunction!(simulate, m)?)?;
        m.add_function(wrap_pyfunction!(equity_vs_random, m)?)?;
        m.add_function(wrap_pyfunction!(board_strength, m)?)?;
        m.add_function(wrap_pyfunction!(range_percentiles, m)?)?;
        Ok(())
    }
}
