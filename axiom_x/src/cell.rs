//! Immutable executable cells with explicit input and provenance contracts.
use crate::{compile,execute,Error,Expr,Op};
use crate::rational::{self,Rational};
use crate::search::{self,Candidate};
#[derive(Clone,Debug,PartialEq,Eq)]
pub enum Provenance { Original, AlgebraicReplay(Candidate) }
#[derive(Clone,Debug,PartialEq,Eq)]
pub struct Cell {
    source:Expr,
    program:Vec<Op>,
    arity:usize,
    provenance:Provenance,
}
impl Cell {
    pub fn new(source:&Expr,arity:usize,limit:usize)->Result<Self,Error>{
        let program=compile(source,limit.min(128))?;
        if program.iter().any(|op|matches!(op,Op::Load(i) if *i>=arity)){return Err(Error::MissingVariable);}
        Ok(Self{source:source.clone(),program,arity,provenance:Provenance::Original})
    }
    // Preserve the original executable program: algebraic replay is not a
    // certificate of bounded-machine equivalence.
    pub fn with_candidate(mut self,candidate:&Candidate,limit:usize)->Result<Self,Error>{
        if !search::replay(&self.source,candidate,limit){return Err(Error::InvalidProgram);}
        self.provenance=Provenance::AlgebraicReplay(candidate.clone());
        Ok(self)
    }
    pub fn arity(&self)->usize{self.arity}
    pub fn source(&self)->&Expr{&self.source}
    pub fn provenance(&self)->&Provenance{&self.provenance}
    pub fn instruction_count(&self)->usize{self.program.len()}
    pub fn integer(&self,inputs:&[i64],fuel:usize)->Result<i64,Error>{
        if inputs.len()!=self.arity{return Err(Error::MissingVariable);}
        execute(&self.program,inputs,fuel)
    }
    pub fn rational(&self,inputs:&[Rational],fuel:usize)->Result<Rational,Error>{
        if inputs.len()!=self.arity{return Err(Error::MissingVariable);}
        rational::execute(&self.program,inputs,fuel)
    }
}
// Ordered composition with explicit per-cell fuel; no hidden search or mutation.
pub fn compose_integer(cells:&[Cell],input:i64,mut fuel:usize)->Result<i64,Error>{
    let mut value=input;
    for cell in cells{
        fuel=fuel.checked_sub(cell.instruction_count()).ok_or(Error::Budget)?;
        value=cell.integer(&[value],cell.instruction_count())?;
    }
    Ok(value)
}
#[cfg(test)]
mod tests{
    use super::*;
    #[test] fn reusable_and_composable(){
        let a=Cell::new(&Expr::Add(Box::new(Expr::Var(0)),Box::new(Expr::Const(2))),1,3).unwrap();
        let b=Cell::new(&Expr::Mul(Box::new(Expr::Var(0)),Box::new(Expr::Const(3))),1,3).unwrap();
        assert_eq!(compose_integer(&[a.clone(),b.clone()],4,6),Ok(18));
        assert_eq!(compose_integer(&[a.clone(),b],4,5),Err(Error::Budget));
        assert_eq!(a.integer(&[],3),Err(Error::MissingVariable));
        assert_eq!(a.rational(&[Rational::new(1,2).unwrap()],3).unwrap().parts(),(5,2));
        assert_eq!(Cell::new(&Expr::Var(1),1,1),Err(Error::MissingVariable));
    }
    #[test] fn replay_does_not_change_machine_semantics(){
        let m=|n|Expr::Mul(Box::new(Expr::Var(0)),Box::new(Expr::Const(n)));
        let e=Expr::Add(Box::new(m(2)),Box::new(m(-2)));
        let r=search::search(&e,16,128,10000).unwrap();
        let best=r.candidates.iter().min_by_key(|c|c.cost).unwrap();
        assert_eq!(best.cost,5);
        let c=Cell::new(&e,1,7).unwrap().with_candidate(best,16).unwrap();
        assert_eq!(c.instruction_count(),7);
        assert_eq!(c.integer(&[i64::MAX],7),Err(Error::Overflow));
        assert_eq!(c.integer(&[3],7),Ok(0));
        let mut bad=best.clone();bad.cost=0;
        assert_eq!(c.with_candidate(&bad,16),Err(Error::InvalidProgram));
    }
}
