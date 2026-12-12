//! Public development session: acquire once, search multiple training-only tasks.
use axiom_x::{Expr, concept, grammar::{Grammar,Term}, counterexample::Observation, library_search};
use std::time::Instant;

fn source(i:usize)->Expr {
    Expr::Mul(Box::new(Expr::Var(i)), Box::new(Expr::Add(Box::new(Expr::Var(i)),Box::new(Expr::Const(1)))))
}
fn grammar(arm:&str)->Grammar {
    let mut g=Grammar::default();
    match arm {
        "primitive"=>{},
        "manual"=>{g.add(Term::Mul(Box::new(Term::Var(0)),Box::new(Term::Add(Box::new(Term::Var(0)),Box::new(Term::Const(1)))))).unwrap();},
        "learned"=>{
            let concepts=concept::extract(&[source(0),source(1),source(2)],8,3,15).unwrap();
            // Ranking is source-only; no target or evaluation data enters acquisition.
            if let Some(c)=concepts.iter().max_by_key(|c|c.saved_nodes){g.add_concept(c).unwrap();}
        },
        _=>panic!("invalid arm")
    }
    g
}
fn encode(e:&Expr)->String {
    match e {
        Expr::Const(n)=>format!("[\"const\",{}]",n),
        Expr::Var(i)=>format!("[\"var\",{}]",i),
        Expr::Add(a,b)=>format!("[\"add\",{},{}]",encode(a),encode(b)),
        Expr::Mul(a,b)=>format!("[\"mul\",{},{}]",encode(a),encode(b)),
        Expr::Neg(a)=>format!("[\"neg\",{}]",encode(a)),
    }
}
fn parse(s:&str)->Option<Vec<Observation>> {
    if s.is_empty() || s.len()>65536{return None;}
    let mut out=Vec::new();
    for pair in s.split(','){
        let (x,y)=pair.split_once(':')?;
        out.push(Observation{x:x.parse().ok()?,y:y.parse().ok()?});
        if out.len()>4096{return None;}
    }
    Some(out)
}
fn main(){
    let args:Vec<String>=std::env::args().skip(1).collect();
    if args.len()<2 || args.len()>65 || !["primitive","manual","learned"].contains(&args[0].as_str()){std::process::exit(2);}
    let start=Instant::now();
    let g=grammar(&args[0]);
    let acquisition_ns=start.elapsed().as_nanos();
    println!("{{\"acquisition_ns\":{},\"concept_count\":{},\"tasks\":[",acquisition_ns,g.len());
    for (i,s) in args[1..].iter().enumerate(){
        let Some(obs)=parse(s) else{std::process::exit(2);};
        let start=Instant::now();
        let r=library_search::search(&g,&obs,2,100,1000).unwrap();
        let status=if r.inconsistent_evidence{"CONTRADICTORY"}else if !r.complete || r.unresolved>0{"UNRESOLVED"}else if r.consistent.is_empty(){"NO_CANDIDATE"}else if r.consistent.len()!=1{"MULTIPLE"}else{"CONSISTENT"};
        let expression=if status=="CONSISTENT"{encode(&g.expand(&r.consistent[0],4096).unwrap())}else{"null".into()};
        println!("{{\"status\":\"{}\",\"expression\":{},\"attempts\":{},\"evaluations\":{},\"unresolved\":{},\"complete\":{},\"survivors\":{},\"search_ns\":{}}}{}",status,expression,r.attempts,r.evaluations,r.unresolved,r.complete,r.consistent.len(),start.elapsed().as_nanos(),if i+2==args.len(){""}else{","});
    }
    println!("]}}");
}
#[cfg(test)]
mod tests{
    use super::*;
    #[test] fn acquired_once_from_sources(){
        assert_eq!(grammar("learned"),grammar("manual"));
        assert_eq!(grammar("primitive").len(),0);
    }
    #[test] fn parser_fails_closed(){
        assert!(parse("").is_none());
        assert!(parse("1:2,3:bad").is_none());
        assert_eq!(parse("1:2,3:4").unwrap().len(),2);
    }
}
