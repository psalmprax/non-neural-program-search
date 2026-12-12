//! Bounded tree rewriting baseline, not equality saturation.
//! Certificates establish algebraic identities, not bounded VM error equivalence.
use crate::{compile, Error, Expr};
use std::collections::HashSet;
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Rule { Commute, Factor, AddZero, MulOne }
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Step { pub path: Vec<u8>, pub rule: Rule }
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Candidate { pub expr: Expr, pub history: Vec<Step>, pub cost: usize }
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Report { pub candidates: Vec<Candidate>, pub attempts: usize, pub exhausted: bool }
const RULES:[Rule;4]=[Rule::Commute,Rule::Factor,Rule::AddZero,Rule::MulOne];
fn local(e:&Expr,r:Rule)->Option<Expr>{
    match (r,e) {
        (Rule::Commute,Expr::Add(a,b))=>Some(Expr::Add(b.clone(),a.clone())),
        (Rule::Commute,Expr::Mul(a,b))=>Some(Expr::Mul(b.clone(),a.clone())),
        (Rule::Factor,Expr::Add(l,r))=>match (&**l,&**r){
            (Expr::Mul(a,b),Expr::Mul(c,d)) if a==c=>Some(Expr::Mul(a.clone(),Box::new(Expr::Add(b.clone(),d.clone())))),
            _=>None,
        },
        (Rule::AddZero,Expr::Add(a,b)) if **b==Expr::Const(0)=>Some((**a).clone()),
        (Rule::MulOne,Expr::Mul(a,b)) if **b==Expr::Const(1)=>Some((**a).clone()),
        _=>None,
    }
}
pub fn apply(e:&Expr,step:&Step)->Option<Expr>{
    fn go(e:&Expr,p:&[u8],r:Rule)->Option<Expr>{
        if p.is_empty(){return local(e,r);}
        match (e,p[0]){
            (Expr::Add(a,b),0)=>Some(Expr::Add(Box::new(go(a,&p[1..],r)?),b.clone())),
            (Expr::Add(a,b),1)=>Some(Expr::Add(a.clone(),Box::new(go(b,&p[1..],r)?))),
            (Expr::Mul(a,b),0)=>Some(Expr::Mul(Box::new(go(a,&p[1..],r)?),b.clone())),
            (Expr::Mul(a,b),1)=>Some(Expr::Mul(a.clone(),Box::new(go(b,&p[1..],r)?))),
            (Expr::Neg(a),0)=>Some(Expr::Neg(Box::new(go(a,&p[1..],r)?))),
            _=>None,
        }
    }
    if step.path.len()>128{return None;}
    go(e,&step.path,step.rule)
}
pub fn replay(root:&Expr,c:&Candidate,node_limit:usize)->bool{
    if compile(root,node_limit.min(128)).is_err(){return false;}
    let mut e=root.clone();
    for step in &c.history {
        match apply(&e,step){Some(next)=>e=next,None=>return false}
    }
    e==c.expr && compile(&e,node_limit.min(128)).map(|p|p.len())==Ok(c.cost)
}
pub fn search(root:&Expr,node_limit:usize,state_limit:usize,attempt_limit:usize)->Result<Report,Error>{
    // Bound recursive tree operations on this experimental path.
    let n=compile(root,node_limit.min(128))?.len();
    if state_limit==0{return Err(Error::Budget);}
    let mut out=Report{candidates:vec![Candidate{expr:root.clone(),history:vec![],cost:n}],attempts:0,exhausted:false};
    let mut seen=HashSet::from([root.clone()]);
    let mut i=0;
    while i<out.candidates.len(){
        let c=out.candidates[i].clone();
        let mut todo=vec![(&c.expr,Vec::new())];
        while let Some((e,path))=todo.pop(){
            for rule in RULES {
                if out.attempts==attempt_limit{out.exhausted=true;return Ok(out);}
                out.attempts+=1;
                let step=Step{path:path.clone(),rule};
                if let Some(next)=apply(&c.expr,&step){
                    if seen.contains(&next){continue;}
                    if out.candidates.len()==state_limit{out.exhausted=true;return Ok(out);}
                    let cost=compile(&next,node_limit.min(128))?.len();
                    let mut history=c.history.clone();history.push(step);
                    seen.insert(next.clone());
                    out.candidates.push(Candidate{expr:next,history,cost});
                }
            }
            match e {
                Expr::Add(a,b)|Expr::Mul(a,b)=>{let mut p=path.clone();p.push(1);todo.push((b,p));let mut p=path;p.push(0);todo.push((a,p));}
                Expr::Neg(a)=>{let mut p=path;p.push(0);todo.push((a,p));}
                _=>{}
            }
        }
        i+=1;
    }
    Ok(out)
}
#[cfg(test)]
mod tests{
    use super::*;
    fn mul(a:Expr,b:Expr)->Expr{Expr::Mul(Box::new(a),Box::new(b))}
    #[test] fn multi_step_and_replay(){
        let e=Expr::Add(Box::new(mul(Expr::Var(0),Expr::Var(1))),Box::new(mul(Expr::Var(2),Expr::Var(0))));
        let r=search(&e,32,256,10000).unwrap();
        assert!(!r.exhausted);
        let best=r.candidates.iter().min_by_key(|c|c.cost).unwrap();
        assert_eq!(best.cost,5);
        assert!(best.history.len()>=2);
        assert!(r.candidates.iter().all(|c|replay(&e,c,32)));
        assert_eq!(r,search(&e,32,256,10000).unwrap());
        let mut bad=best.clone();bad.cost=0;assert!(!replay(&e,&bad,32));
        let mut bad=best.clone();bad.history[0].path=vec![9];assert!(!replay(&e,&bad,32));
    }
    #[test] fn budgets_and_negative_control(){
        let e=Expr::Var(0);
        let r=search(&e,1,1,4).unwrap();assert!(!r.exhausted);assert_eq!(r.candidates.len(),1);
        assert!(search(&e,1,1,0).unwrap().exhausted);
        assert_eq!(search(&e,1,0,4),Err(Error::Budget));
        let e=Expr::Add(Box::new(Expr::Var(0)),Box::new(Expr::Var(1)));
        assert!(search(&e,3,1,100).unwrap().exhausted);
    }
}
