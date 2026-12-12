//! Bounded enumeration of unary compositions using supplied or learned concepts.
use crate::{Error,Expr,grammar::{Grammar,Term},counterexample::Observation};
use std::collections::{VecDeque,HashSet,BTreeMap};
#[derive(Clone,Debug,PartialEq,Eq)]
pub struct Report{pub consistent:Vec<Term>,pub attempts:usize,pub evaluations:usize,pub unresolved:usize,pub complete:bool,pub inconsistent_evidence:bool}
pub fn search(g:&Grammar,obs:&[Observation],depth:usize,attempt_limit:usize,evaluation_limit:usize)->Result<Report,Error>{
    if depth>8||attempt_limit>10000||evaluation_limit>1000000||obs.len()>4096{return Err(Error::Budget);}
    let mut r=Report{consistent:vec![],attempts:0,evaluations:0,unresolved:0,complete:false,inconsistent_evidence:false};
    let mut seen=BTreeMap::new();
    for o in obs{if let Some(y)=seen.insert(o.x,o.y){if y!=o.y{r.inconsistent_evidence=true;return Ok(r);}}}
    if obs.is_empty(){return Ok(r);}
    let mut queue=VecDeque::from([(Term::Var(0),0usize)]);
    let mut expanded:HashSet<Expr>=HashSet::new();
    while let Some((t,d))=queue.pop_front(){
        if r.attempts>=attempt_limit{return Ok(r);}
        r.attempts+=1;
        match g.expand(&t,4096){
            Ok(e)=>{
                if expanded.insert(e.clone()){
                    let cell=crate::cell::Cell::new(&e,1,128)?;
                    let mut consistent=true;let mut unresolved=false;
                    for o in obs{
                        if r.evaluations>=evaluation_limit{return Ok(r);}
                        r.evaluations+=1;
                        match cell.integer(&[o.x],128){
                            Ok(y) if y!=o.y=>{consistent=false;break;},
                            Ok(_)=>{},Err(_)=>unresolved=true,
                        }
                    }
                    if consistent{if unresolved{r.unresolved+=1;}else{r.consistent.push(t.clone());}}
                }
            },
            Err(Error::Budget)=>{r.unresolved+=1;},
            Err(e)=>return Err(e),
        }
        if d<depth{
            // Same primitive unary constructors for every arm.
            let mut children=vec![
                Term::Add(Box::new(t.clone()),Box::new(Term::Const(1))),
                Term::Mul(Box::new(t.clone()),Box::new(Term::Var(0))),
                Term::Neg(Box::new(t.clone())),
            ];
            for i in 0..g.len(){children.push(Term::Call(i,Box::new(t.clone())));}
            for child in children{
                if queue.len()>=attempt_limit{return Ok(r);}
                queue.push_back((child,d+1));
            }
        }
    }
    r.complete=true;Ok(r)
}
#[cfg(test)]
mod tests{
    use super::*;
    fn f(i:usize)->Expr{Expr::Mul(Box::new(Expr::Var(i)),Box::new(Expr::Add(Box::new(Expr::Var(i)),Box::new(Expr::Const(1)))))}
    #[test] fn learned_and_manual_controls(){
        let cs=crate::concept::extract(&[f(0),f(1),f(2)],8,3,15).unwrap();
        let mut learned=Grammar::default();learned.add_concept(cs.iter().find(|c|c.nodes==5).unwrap()).unwrap();
        let mut manual=Grammar::default();
        manual.add(Term::Mul(Box::new(Term::Var(0)),Box::new(Term::Add(Box::new(Term::Var(0)),Box::new(Term::Const(1)))))).unwrap();
        let obs=[Observation{x:2,y:42},Observation{x:3,y:156}];
        let base=search(&Grammar::default(),&obs,2,100,1000).unwrap();
        let a=search(&learned,&obs,2,100,1000).unwrap();
        let b=search(&manual,&obs,2,100,1000).unwrap();
        assert!(base.complete&&a.complete&&b.complete);
        assert!(base.consistent.is_empty());
        assert_eq!(a,b);
        let target=Term::Call(0,Box::new(Term::Call(0,Box::new(Term::Var(0)))));
        assert!(a.consistent.contains(&target));
        assert_eq!(learned.executable(&target,1,4096).unwrap().integer(&[4],128),Ok(420));
    }
    #[test] fn budget_and_conflict(){
        let g=Grammar::default();let o=Observation{x:1,y:2};
        assert!(!search(&g,&[o],2,1,100).unwrap().complete);
        assert!(!search(&g,&[o],2,100,0).unwrap().complete);
        assert!(search(&g,&[o,Observation{x:1,y:3}],2,100,100).unwrap().inconsistent_evidence);
        assert!(!search(&g,&[],2,100,100).unwrap().complete);
    }
}
