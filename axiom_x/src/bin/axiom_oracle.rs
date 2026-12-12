//! CLI boundary for checked AXIOM-X polynomial execution; no scientific verdicts.
use axiom_x::{cell::Cell,synthesis::Polynomial};
fn run(args:&[String])->Result<i64,String>{
    if args.len()!=5{return Err("usage: axiom_oracle <a> <b> <c> <x>".into());}
    let mut n=[0i64;4];
    for (dst,s) in n.iter_mut().zip(args[1..].iter()){
        *dst=s.parse::<i64>().map_err(|_|"invalid signed 64-bit integer")?;
    }
    let p=Polynomial{a:n[0],b:n[1],c:n[2]};
    let cell=Cell::new(&p.expression(),1,9).map_err(|e|format!("{e:?}"))?;
    cell.integer(&[n[3]],9).map_err(|e|format!("{e:?}"))
}
fn main(){
    let args:Vec<String>=std::env::args().collect();
    match run(&args){
        Ok(value)=>println!("{value}"),
        Err(e)=>{eprintln!("{e}");std::process::exit(2);}
    }
}
#[cfg(test)]
mod tests{
    use super::*;
    #[test] fn exact_and_fail_closed(){
        let args=vec!["axiom_oracle","1","1","0","4"].into_iter().map(str::to_string).collect::<Vec<_>>();
        assert_eq!(run(&args),Ok(20));
        let bad=vec!["axiom_oracle","1","0","0","9223372036854775807"].into_iter().map(str::to_string).collect::<Vec<_>>();
        assert!(run(&bad).unwrap_err().contains("Overflow"));
        assert!(run(&args[..4]).is_err());
    }
}
