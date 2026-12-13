use axiom_x::{cell::Cell, rational::Rational, Error, Expr};

fn product(arity: usize, right: usize) -> Result<Cell, Error> {
    let expr = Expr::Mul(Box::new(Expr::Var(0)), Box::new(Expr::Var(right)));
    Cell::new(&expr, arity, 3)
}

#[test]
fn photon_energy_times_one_period_given_planck_relation() -> Result<(), Error> {
    // Scaled units for a bounded algebraic check of the assumed relations.
    let h = Rational::new(7, 5)?;
    let mul = product(2, 1)?;
    for (n, d) in [(1, 1), (2, 3), (5, 2), (17, 13)] {
        let period = Rational::new(n, d)?;
        let frequency = Rational::new(d, n)?;
        let energy = Rational::new(7 * d, 5 * n)?;
        assert_eq!(mul.rational(&[frequency, period], 3)?.parts(), (1, 1));
        assert_eq!(mul.rational(&[h, frequency], 3)?, energy);
        assert_eq!(mul.rational(&[energy, period], 3)?, h);
    }
    Ok(())
}

#[test]
fn one_period_does_not_determine_elapsed_reference_time() -> Result<(), Error> {
    let one_period = product(3, 1)?;
    let observed_cycles = product(3, 2)?;
    let frequency = Rational::new(3, 2)?;
    let period = Rational::new(2, 3)?;
    for (elapsed, cycles) in [(Rational::new(2, 3)?, 1), (Rational::new(4, 3)?, 2)] {
        let inputs = [frequency, period, elapsed];
        assert_eq!(one_period.rational(&inputs, 3)?.parts(), (1, 1));
        assert_eq!(observed_cycles.rational(&inputs, 3)?.parts(), (cycles, 1));
    }
    Ok(())
}
