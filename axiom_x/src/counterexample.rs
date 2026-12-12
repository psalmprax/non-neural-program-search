//! Exact integer observations, scoped hypotheses, explicit unresolved results.
use crate::{Error,Expr,cell::Cell};
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub struct Domain { lo:i64, hi:i64 }
impl Domain {
    pub fn new(lo:i64,hi:i64)->Result<Self,Error>{
        if lo>hi{return Err(Error::InvalidProgram);}
        Ok(Self{lo,hi})
    }
    fn contains(self,x:i64)->bool{x>=self.lo&&x<=self.hi}
}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub struct Observation {pub x:i64,pub y:i64}
#[derive(Clone,Debug,PartialEq,Eq)]
pub enum Finding { Match, Counterexample{predicted:i64}, OutsideDomain, Unresolved(Error), ConflictingObservation }
#[derive(Clone,Debug,PartialEq,Eq)]
pub struct Record {pub observation:Observation,pub finding:Finding}
#[derive(Clone,Debug,PartialEq,Eq)]
pub struct Hypothesis {cell:Cell,domain:Domain,records:Vec<Record>,limit:usize}
impl Hypothesis{
    pub fn new(expr:&Expr,domain:Domain,node_limit:usize,record_limit:usize)->Result<Self,Error>{
        Ok(Self{cell:Cell::new(expr,1,node_limit)?,domain,records:Vec::new(),limit:record_limit.min(4096)})
    }
    pub fn records(&self)->&[Record]{&self.records}
    // Contradictory input evidence prevents a definitive refutation.
    // No finite collection of matches certifies a universal law.
    pub fn verdict(&self)->Verdict{
        if self.records.iter().any(|r|r.finding==Finding::ConflictingObservation){Verdict::InconsistentEvidence}
        else if self.records.iter().any(|r|matches!(r.finding,Finding::Counterexample{..})){Verdict::Refuted}
        else{Verdict::Unresolved}
    }
    pub fn observe(&mut self,o:Observation,fuel:usize)->Result<Finding,Error>{
        if self.records.len()>=self.limit{return Err(Error::Budget);}
        let finding=if !self.domain.contains(o.x){Finding::OutsideDomain}
        else if self.records.iter().any(|r|r.observation.x==o.x&&r.observation.y!=o.y){
            Finding::ConflictingObservation
        }else{match self.cell.integer(&[o.x],fuel){
            Ok(y) if y==o.y=>Finding::Match,
            Ok(y)=>Finding::Counterexample{predicted:y},
            Err(e)=>Finding::Unresolved(e),
        }};
        self.records.push(Record{observation:o,finding:finding.clone()});
        Ok(finding)
    }
}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum Verdict { Refuted, Unresolved, InconsistentEvidence }
// A bounded hypothesis pool: preserve all outcomes, never choose an argmax.
pub fn update_pool(pool:&mut [Hypothesis],o:Observation,fuel:usize)->Result<Vec<Finding>,Error>{
    if pool.len()>256||pool.iter().any(|h|h.records.len()>=h.limit){return Err(Error::Budget);}
    pool.iter_mut().map(|h|h.observe(o,fuel)).collect()
}
#[cfg(test)]
mod tests{
    use super::*;
    fn linear()->Expr{Expr::Mul(Box::new(Expr::Const(2)),Box::new(Expr::Var(0)))}
    #[test] fn refutation_and_conflict(){
        let mut h=Hypothesis::new(&linear(),Domain::new(1,10).unwrap(),8,10).unwrap();
        for x in 1..=3{assert_eq!(h.observe(Observation{x,y:2*x},3),Ok(Finding::Match));}
        assert_eq!(h.verdict(),Verdict::Unresolved);
        assert_eq!(h.observe(Observation{x:4,y:9},3),Ok(Finding::Counterexample{predicted:8}));
        assert_eq!(h.verdict(),Verdict::Refuted);
        assert_eq!(h.observe(Observation{x:4,y:8},3),Ok(Finding::ConflictingObservation));
        assert_eq!(h.verdict(),Verdict::InconsistentEvidence);
    }
    #[test] fn domain_and_arithmetic_failures(){
        let mut h=Hypothesis::new(&linear(),Domain::new(0,i64::MAX).unwrap(),8,3).unwrap();
        assert_eq!(h.observe(Observation{x:-1,y:99},3),Ok(Finding::OutsideDomain));
        assert_eq!(h.observe(Observation{x:i64::MAX,y:0},3),Ok(Finding::Unresolved(Error::Overflow)));
        assert_eq!(h.observe(Observation{x:2,y:4},2),Ok(Finding::Unresolved(Error::Budget)));
        assert_eq!(h.verdict(),Verdict::Unresolved);
        assert_eq!(h.observe(Observation{x:2,y:4},3),Err(Error::Budget));
    }
    #[test] fn competing_hypotheses(){
        let d=Domain::new(1,10).unwrap();
        let alternative=Expr::Add(Box::new(linear()),Box::new(Expr::Const(1)));
        let mut p=[Hypothesis::new(&linear(),d,8,2).unwrap(),Hypothesis::new(&alternative,d,8,2).unwrap()];
        assert_eq!(update_pool(&mut p,Observation{x:4,y:9},5),Ok(vec![Finding::Counterexample{predicted:8},Finding::Match]));
        assert_eq!(p[0].verdict(),Verdict::Refuted);
        assert_eq!(p[1].verdict(),Verdict::Unresolved);
    }
}
