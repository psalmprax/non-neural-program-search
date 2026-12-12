//! Compile learned constant parameters into explicit input ports.
use crate::{Error,Expr};
use crate::abstraction::{Abstraction,Template};
use crate::cell::Cell;
#[derive(Clone,Debug,PartialEq,Eq)]
pub struct Reusable { cell:Cell, variables:usize, parameters:usize }
impl Reusable {
    pub fn new(a:&Abstraction,variables:usize,limit:usize)->Result<Self,Error>{
        let arity=variables.checked_add(a.parameters()).ok_or(Error::Overflow)?;
        fn lower(t:&Template,v:usize)->Result<Expr,Error>{
            Ok(match t{
                Template::Const(n)=>Expr::Const(*n),
                Template::Var(i) if *i<v=>Expr::Var(*i),
                Template::Var(_)=>return Err(Error::MissingVariable),
                Template::Param(i)=>Expr::Var(v.checked_add(*i).ok_or(Error::Overflow)?),
                Template::Add(a,b)=>Expr::Add(Box::new(lower(a,v)?),Box::new(lower(b,v)?)),
                Template::Mul(a,b)=>Expr::Mul(Box::new(lower(a,v)?),Box::new(lower(b,v)?)),
                Template::Neg(a)=>Expr::Neg(Box::new(lower(a,v)?)),
            })
        }
        let cell=Cell::new(&lower(a.template(),variables)?,arity,limit)?;
        Ok(Self{cell,variables,parameters:a.parameters()})
    }
    pub fn instructions(&self)->usize{self.cell.instruction_count()}
    pub fn run(&self,vars:&[i64],params:&[i64],fuel:usize)->Result<i64,Error>{
        if vars.len()!=self.variables||params.len()!=self.parameters{return Err(Error::MissingVariable);}
        if fuel<self.instructions(){return Err(Error::Budget);}
        let mut inputs=vars.to_vec();inputs.extend_from_slice(params);
        self.cell.integer(&inputs,fuel)
    }
}
#[derive(Clone,Debug,PartialEq,Eq)]
pub struct Comparison{
    pub tasks:usize,pub baseline_compile_nodes:usize,pub reuse_compile_nodes:usize,
    pub baseline_execution_instructions:usize,pub reuse_execution_instructions:usize,
    pub matched:usize,pub mismatched:usize,
}
// Counts compilation and planned execution separately. Acquisition, verification,
// allocations and wall time are NOT represented by these counts.
pub fn compare(a:&Abstraction,variables:usize,tasks:&[(Vec<i64>,Vec<i64>)],limit:usize,task_limit:usize)->Result<Comparison,Error>{
    if tasks.len()>task_limit.min(10000){return Err(Error::Budget);}
    let reuse=Reusable::new(a,variables,limit)?;
    let mut r=Comparison{tasks:tasks.len(),baseline_compile_nodes:0,reuse_compile_nodes:reuse.instructions(),baseline_execution_instructions:0,reuse_execution_instructions:0,matched:0,mismatched:0};
    for (vars,params) in tasks{
        if vars.len()!=variables||params.len()!=a.parameters(){return Err(Error::MissingVariable);}
        let cell=Cell::new(&a.instantiate(params)?,variables,limit)?;
        let n=cell.instruction_count();
        r.baseline_compile_nodes+=n;
        r.baseline_execution_instructions+=n;
        r.reuse_execution_instructions+=reuse.instructions();
        if cell.integer(vars,n)==reuse.run(vars,params,reuse.instructions()){r.matched+=1;}else{r.mismatched+=1;}
    }
    Ok(r)
}
#[cfg(test)]
mod tests{
    use super::*;
    use crate::abstraction::learn;
    fn family(n:i64)->Expr{Expr::Mul(Box::new(Expr::Const(n)),Box::new(Expr::Add(Box::new(Expr::Var(0)),Box::new(Expr::Const(2)))))}
    #[test] fn reusable_ports(){
        let a=learn(&[family(3),family(5),family(7)],16,3).unwrap().unwrap();
        let r=Reusable::new(&a,1,16).unwrap();
        assert_eq!(r.run(&[4],&[11],5),Ok(66));
        assert_eq!(r.run(&[4],&[],5),Err(Error::MissingVariable));
        assert_eq!(r.run(&[4],&[11],4),Err(Error::Budget));
        assert_eq!(r.run(&[i64::MAX],&[11],5),Err(Error::Overflow));
        assert_eq!(Reusable::new(&a,0,16),Err(Error::MissingVariable));
        let tasks:Vec<_>=(20..120).map(|n|(vec![4],vec![n])).collect();
        let c=compare(&a,1,&tasks,16,100).unwrap();
        assert_eq!((c.matched,c.mismatched),(100,0));
        assert_eq!((c.baseline_compile_nodes,c.reuse_compile_nodes),(500,5));
        assert_eq!((c.baseline_execution_instructions,c.reuse_execution_instructions),(500,500));
        assert_eq!(compare(&a,1,&tasks,16,99),Err(Error::Budget));
    }
}
