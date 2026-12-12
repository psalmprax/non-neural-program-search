//! Development-only acquisition-inclusive measurement; NOT a blind benchmark.
use std::time::Instant;
use axiom_x::{Expr,concept,grammar::{Grammar,Term},counterexample::Observation,library_search};
fn training(i:usize)->Expr{
    Expr::Mul(Box::new(Expr::Var(i)),
              Box::new(Expr::Add(Box::new(Expr::Var(i)),Box::new(Expr::Const(1)))))
}
fn manual()->Term{
    Term::Mul(Box::new(Term::Var(0)),
              Box::new(Term::Add(Box::new(Term::Var(0)),Box::new(Term::Const(1)))))
}
fn run(arm:&str)->(u128,u128,usize,usize,bool){
    let start=Instant::now();
    let mut g=Grammar::default();
    match arm{
        "manual"=>{g.add(manual()).unwrap();},
        "learned"=>{
            let concepts=concept::extract(&[training(0),training(1),training(2)],8,3,15).unwrap();
            let c=concepts.iter().find(|c|c.nodes==5).unwrap();
            g.add_concept(c).unwrap();
        },
        "primitive"=>{},
        _=>panic!("invalid benchmark arm"),
    };
    let acquisition_ns=start.elapsed().as_nanos();
    let obs=[Observation{x:2,y:42},Observation{x:3,y:156}];
    let search_start=Instant::now();
    let r=library_search::search(&g,&obs,2,100,1000).unwrap();
    let search_ns=search_start.elapsed().as_nanos();
    assert!(r.complete,"development fixture search must be complete");
    let discovered=if arm=="primitive"{false}else{
        let term=Term::Call(0,Box::new(Term::Call(0,Box::new(Term::Var(0)))));
        assert_eq!(g.executable(&term,1,4096).unwrap().integer(&[4],128),Ok(420));
        r.consistent.contains(&term)
    };
    (acquisition_ns,search_ns,r.attempts,r.evaluations,discovered)
}
fn median(mut v:Vec<u128>)->u128{v.sort_unstable();v[v.len()/2]}
fn main(){
    println!("{{\"protocol\":\"AXIOM-X-TRANSFER-DEVELOPMENT-001\",\"blind\":false,\"rounds\":21,\"metrics\":[");
    for (i,arm) in ["primitive","manual","learned"].iter().enumerate(){
        let mut a=Vec::new();let mut b=Vec::new();let mut counts=None;
        for _ in 0..21{
            let (setup,search,attempts,evaluations,recovered)=run(arm);
            a.push(setup);b.push(search);counts=Some((attempts,evaluations,recovered));
        }
        let (attempts,evaluations,recovered)=counts.unwrap();
        println!("{{\"arm\":\"{}\",\"median_acquisition_ns\":{},\"median_search_ns\":{},\"attempts\":{},\"evaluations\":{},\"target_found\":{}}}{}",
                 arm,median(a),median(b),attempts,evaluations,recovered,if i==2{""}else{","});
    }
    println!("],\"limitations\":\"public fixture; weak restricted grammar; no strong baseline, CPU energy or per-arm peak RSS; acquisition+search medians should not be added as paired measurements\"}}");
}
