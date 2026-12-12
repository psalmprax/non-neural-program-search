#![forbid(unsafe_code)]
//! Bounded exact integer expression execution. No theorem or discovery claims.
#[derive(Clone, Debug, PartialEq, Eq, Hash)]
pub enum Expr {
    Const(i64), Var(usize), Add(Box<Expr>, Box<Expr>),
    Mul(Box<Expr>, Box<Expr>), Neg(Box<Expr>),
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Error { Budget, MissingVariable, Overflow, InvalidProgram, ZeroDenominator }
pub mod rational;
pub mod representation;
pub mod search;
pub mod cell;
pub mod abstraction;
pub mod alignment;
pub mod inheritance;
pub mod knowledge;
pub mod counterexample;
pub mod synthesis;
pub mod experiment;
pub mod concept;
pub mod grammar;
pub mod library_search;
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Op { Const(i64), Load(usize), Add, Mul, Neg }

pub fn compile(root: &Expr, limit: usize) -> Result<Vec<Op>, Error> {
    let mut pending = vec![(root, false)];
    let mut code = Vec::new();
    while let Some((e, visited)) = pending.pop() {
        if code.len().saturating_add(pending.len()) >= limit {
            return Err(Error::Budget);
        }
        match (e, visited) {
            (Expr::Const(n), _) => code.push(Op::Const(*n)),
            (Expr::Var(i), _) => code.push(Op::Load(*i)),
            (Expr::Add(a,b) | Expr::Mul(a,b), false) => {
                if pending.len().saturating_add(code.len()).saturating_add(3) > limit {
                    return Err(Error::Budget);
                }
                pending.push((e,true)); pending.push((b,false)); pending.push((a,false));
            }
            (Expr::Neg(a), false) => {
                if pending.len().saturating_add(code.len()).saturating_add(2) > limit {
                    return Err(Error::Budget);
                }
                pending.push((e,true)); pending.push((a,false));
            }
            (Expr::Add(..), true) => code.push(Op::Add),
            (Expr::Mul(..), true) => code.push(Op::Mul),
            (Expr::Neg(..), true) => code.push(Op::Neg),
        }
    }
    Ok(code)
}

pub fn execute(code: &[Op], vars: &[i64], fuel: usize) -> Result<i64, Error> {
    if code.len() > fuel { return Err(Error::Budget); }
    let mut stack = Vec::new();
    for op in code {
        match *op {
            Op::Const(n) => stack.push(n),
            Op::Load(i) => stack.push(*vars.get(i).ok_or(Error::MissingVariable)?),
            Op::Neg => {
                let a = stack.pop().ok_or(Error::InvalidProgram)?;
                stack.push(a.checked_neg().ok_or(Error::Overflow)?);
            }
            Op::Add | Op::Mul => {
                let b = stack.pop().ok_or(Error::InvalidProgram)?;
                let a = stack.pop().ok_or(Error::InvalidProgram)?;
                let v = if *op == Op::Add { a.checked_add(b) } else { a.checked_mul(b) };
                stack.push(v.ok_or(Error::Overflow)?);
            }
        }
    }
    if stack.len() != 1 { return Err(Error::InvalidProgram); }
    Ok(stack[0])
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn exact_execution() {
        let e = Expr::Mul(Box::new(Expr::Add(Box::new(Expr::Var(0)), Box::new(Expr::Const(2)))), Box::new(Expr::Const(3)));
        let p = compile(&e, 5).unwrap();
        assert_eq!(p.len(), 5);
        assert_eq!(execute(&p, &[4], 5), Ok(18));
        assert_eq!(compile(&e, 4), Err(Error::Budget));
        assert_eq!(execute(&p, &[4], 4), Err(Error::Budget));
    }
    #[test]
    fn failures_are_explicit() {
        assert_eq!(execute(&[Op::Load(1)], &[0], 1), Err(Error::MissingVariable));
        assert_eq!(execute(&[Op::Add], &[], 1), Err(Error::InvalidProgram));
        assert_eq!(execute(&[Op::Const(1), Op::Const(2)], &[], 2), Err(Error::InvalidProgram));
        assert_eq!(execute(&[Op::Const(i64::MAX), Op::Const(1), Op::Add], &[], 3), Err(Error::Overflow));
        assert_eq!(execute(&[Op::Const(i64::MIN), Op::Neg], &[], 2), Err(Error::Overflow));
        assert_eq!(compile(&Expr::Const(0), 0), Err(Error::Budget));
    }
}
