//! Bounded quadratic coefficient grammar with counterexample filtering.
use crate::{Error,Expr,cell::Cell,counterexample::Observation};
use std::collections::BTreeMap;
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub struct Polynomial {pub a:i64,pub b:i64,pub c:i64}
impl Polynomial{
    pub fn expression(self)->Expr{
        fn m(a:Expr,b:Expr)->Expr{Expr::Mul(Box::new(a),Box::new(b))}
        fn s(a:Expr,b:Expr)->Expr{Expr::Add(Box::new(a),Box::new(b))}
        // Horner form, fixed checked-machine semantics.
        s(m(s(m(Expr::Const(self.a),Expr::Var(0)),Expr::Const(self.b)),Expr::Var(0)),Expr::Const(self.c))
    }
}
#[derive(Clone,Debug,PartialEq,Eq)]
pub enum Outcome { Contradicted(Observation), Consistent, Unresolved }
#[derive(Clone,Debug,PartialEq,Eq)]
pub struct Trial {pub polynomial:Polynomial,pub outcome:Outcome}
#[derive(Clone,Debug,PartialEq,Eq)]
pub struct Report {pub trials:Vec<Trial>,pub complete:bool,pub evaluations:usize,pub inconsistent_evidence:bool}
pub fn search(observations:&[Observation],bound:i64,candidate_limit:usize,evaluation_limit:usize)->Result<Report,Error>{
    if !(0..=32).contains(&bound)||observations.len()>4096||candidate_limit>100000||evaluation_limit>1000000{return Err(Error::Budget);}
    let mut seen=BTreeMap::new();
    for o in observations{
        if let Some(y)=seen.insert(o.x,o.y){if y!=o.y{return Ok(Report{trials:vec![],complete:false,evaluations:0,inconsistent_evidence:true});}}
    }
    let mut r=Report{trials:vec![],complete:false,evaluations:0,inconsistent_evidence:false};
    for a in -bound..=bound{for b in -bound..=bound{for c in -bound..=bound{
        if r.trials.len()>=candidate_limit{return Ok(r);}
        let p=Polynomial{a,b,c};
        let cell=Cell::new(&p.expression(),1,9)?;
        let mut outcome=if observations.is_empty(){Outcome::Unresolved}else{Outcome::Consistent};
        for o in observations{
            if r.evaluations>=evaluation_limit{return Ok(r);}
            r.evaluations+=1;
            match cell.integer(&[o.x],9){
                Ok(y) if y!=o.y=>{outcome=Outcome::Contradicted(*o);break;}
                Ok(_)=>{},
                Err(_)=>outcome=Outcome::Unresolved,
            }
        }
        r.trials.push(Trial{polynomial:p,outcome});
    }}}
    r.complete=true;Ok(r)
}
#[cfg(test)]
mod tests{
    use super::*;
    #[test] fn distinguish_candidates(){
        let mut obs=vec![Observation{x:0,y:0},Observation{x:1,y:2}];
        let r=search(&obs,2,125,1000).unwrap();
        assert!(r.complete);
        assert!(r.trials.iter().filter(|t|t.outcome==Outcome::Consistent).count()>1);
        obs.push(Observation{x:2,y:6});
        let r=search(&obs,2,125,1000).unwrap();
        let survivors:Vec<_>=r.trials.iter().filter(|t|t.outcome==Outcome::Consistent).map(|t|t.polynomial).collect();
        assert_eq!(survivors,vec![Polynomial{a:1,b:1,c:0}]);
        assert!(r.trials.iter().any(|t|t.polynomial==Polynomial{a:0,b:2,c:0}&&t.outcome==Outcome::Contradicted(obs[2])));
    }
    #[test] fn abstention_controls(){
        let o=Observation{x:1,y:2};
        assert!(!search(&[o],2,1,100).unwrap().complete);
        assert!(!search(&[o],2,125,0).unwrap().complete);
        assert!(search(&[o,Observation{x:1,y:3}],2,125,100).unwrap().inconsistent_evidence);
        assert!(search(&[],1,27,0).unwrap().trials.iter().all(|t|t.outcome==Outcome::Unresolved));
        let r=search(&[Observation{x:i64::MAX,y:0}],1,27,27).unwrap();
        assert!(r.trials.iter().any(|t|t.outcome==Outcome::Unresolved));
    }
}
