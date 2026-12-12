//! Bounded exact quadratic search CLI for public comparative evaluation.
use axiom_x::{synthesis::{search,Outcome},counterexample::Observation};
fn main(){
    let args:Vec<String>=std::env::args().skip(1).collect();
    if args.len()>4096 {std::process::exit(2);}
    let mut obs=Vec::new();
    for arg in args {
        let Some((x,y))=arg.split_once(':') else {std::process::exit(2)};
        let (Ok(x),Ok(y))=(x.parse::<i64>(),y.parse::<i64>()) else {std::process::exit(2)};
        obs.push(Observation{x,y});
    }
    let Ok(r)=search(&obs,8,4913,1000000) else {std::process::exit(2)};
    let survivors:Vec<_>=r.trials.iter().filter(|t|t.outcome==Outcome::Consistent).collect();
    let unresolved=r.trials.iter().filter(|t|t.outcome==Outcome::Unresolved).count();
    let status=if r.inconsistent_evidence {"CONTRADICTORY"} else if !r.complete || unresolved>0 {"UNRESOLVED"} else if survivors.len()==1 {"CONSISTENT"} else if survivors.is_empty() {"NO_CONSISTENT_POLYNOMIAL"} else {"MULTIPLE"};
    let coeff=if status=="CONSISTENT" {let p=survivors[0].polynomial;format!("[{},{},{}]",p.c,p.b,p.a)} else {"null".into()};
    println!("{{\"status\":\"{}\",\"coefficients\":{},\"candidates\":{},\"evaluations\":{},\"complete\":{}}}",status,coeff,r.trials.len(),r.evaluations,r.complete);
}
