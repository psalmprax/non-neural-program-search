//! Exact recurring subtree extraction with unary variable renaming.
use crate::{compile,Error,Expr,cell::Cell};
use std::collections::HashMap;
#[derive(Clone,Debug,PartialEq,Eq)]
pub struct Concept {pub definition:Expr,pub occurrences:usize,pub distinct_examples:usize,pub nodes:usize,pub saved_nodes:usize}
impl Concept{
    pub fn executable(&self)->Result<Cell,Error>{Cell::new(&self.definition,1,128)}
}
fn normalise(e:&Expr)->Option<Expr>{
    fn go(e:&Expr,v:&mut Option<usize>)->Option<Expr>{
        Some(match e{
            Expr::Const(n)=>Expr::Const(*n),
            Expr::Var(i)=>{if let Some(j)=*v{if j!=*i{return None;}}else{*v=Some(*i);}Expr::Var(0)},
            Expr::Add(a,b)=>Expr::Add(Box::new(go(a,v)?),Box::new(go(b,v)?)),
            Expr::Mul(a,b)=>Expr::Mul(Box::new(go(a,v)?),Box::new(go(b,v)?)),
            Expr::Neg(a)=>Expr::Neg(Box::new(go(a,v)?)),
        })
    }
    let mut v=None;let r=go(e,&mut v)?;v.map(|_|r)
}
pub fn extract(examples:&[Expr],node_limit:usize,example_limit:usize,visit_limit:usize)->Result<Vec<Concept>,Error>{
    if examples.len()>example_limit.min(256)||visit_limit>32768{return Err(Error::Budget);}
    let mut visits=0usize;
    let mut index:HashMap<Expr,usize>=HashMap::new();
    let mut counts:Vec<(Expr,usize,usize,usize)>=Vec::new();
    for (i,e) in examples.iter().enumerate(){
        compile(e,node_limit.min(128))?;
        // Duplicate source expressions do not count as independent examples.
        if examples[..i].contains(e){continue;}
        let mut stack=vec![e];
        let mut local=std::collections::HashSet::new();
        while let Some(t)=stack.pop(){
            if visits>=visit_limit{return Err(Error::Budget);}
            visits+=1;
            match t{Expr::Add(a,b)|Expr::Mul(a,b)=>{stack.push(b);stack.push(a);},Expr::Neg(a)=>stack.push(a),_=>{}}
            let Some(d)=normalise(t) else{continue};
            let n=compile(&d,128)?.len();
            if n<3{continue;}
            let j=if let Some(&j)=index.get(&d){j}else{
                let j=counts.len();index.insert(d.clone(),j);counts.push((d,n,0,0));j
            };
            counts[j].2+=1;
            if local.insert(j){counts[j].3+=1;}
        }
    }
    // Each concept is scored separately: nested concepts' savings cannot be added.
    Ok(counts.into_iter().filter_map(|(definition,n,k,distinct)|{
        // Definition n nodes; each call costs one call and one argument node.
        let saved=k*n;
        let cost=n+2*k;
        if distinct<2||saved<=cost{return None;}
        Some(Concept{definition,occurrences:k,distinct_examples:distinct,nodes:n,saved_nodes:saved-cost})
    }).collect())
}
#[cfg(test)]
mod tests{
    use super::*;
    fn f(i:usize)->Expr{Expr::Mul(Box::new(Expr::Var(i)),Box::new(Expr::Add(Box::new(Expr::Var(i)),Box::new(Expr::Const(1)))))}
    #[test] fn recurring_unary_definition(){
        let es=[f(0),f(1),f(2)];
        let r=extract(&es,8,3,15).unwrap();
        let c=r.iter().find(|c|c.definition==f(0)).unwrap();
        assert_eq!((c.occurrences,c.distinct_examples,c.nodes,c.saved_nodes),(3,3,5,4));
        assert_eq!(c.executable().unwrap().integer(&[7],5),Ok(56));
        assert_eq!(extract(&es,8,3,14),Err(Error::Budget));
        assert_eq!(extract(&es,8,3,15),Ok(r));
    }
    #[test] fn negative_controls(){
        assert!(extract(&[f(0),f(0),f(0)],8,3,15).unwrap().is_empty());
        let e=Expr::Mul(Box::new(Expr::Var(0)),Box::new(Expr::Add(Box::new(Expr::Var(1)),Box::new(Expr::Const(1)))));
        assert!(extract(&[e,f(0)],8,2,10).unwrap().is_empty());
    }
}
