//! Acyclic unary concept-call IR; execution by bounded syntactic expansion.
use crate::{compile,Error,Expr,cell::Cell,concept::Concept};
#[derive(Clone,Debug,PartialEq,Eq)]
pub enum Term{Const(i64),Var(usize),Add(Box<Term>,Box<Term>),Mul(Box<Term>,Box<Term>),Neg(Box<Term>),Call(usize,Box<Term>)}
#[derive(Clone,Debug,Default,PartialEq,Eq)]
pub struct Grammar{definitions:Vec<Term>}
impl Grammar{
    pub fn len(&self)->usize{self.definitions.len()}
    pub fn add(&mut self,t:Term)->Result<usize,Error>{
        if self.len()>=256{return Err(Error::Budget);}
        let e=self.expand(&t,4096)?;
        Cell::new(&e,1,128)?;
        let id=self.len();self.definitions.push(t);Ok(id)
    }
    pub fn add_concept(&mut self,c:&Concept)->Result<usize,Error>{
        compile(&c.definition,128)?;
        fn lower(e:&Expr)->Term{match e{
            Expr::Const(n)=>Term::Const(*n),Expr::Var(i)=>Term::Var(*i),
            Expr::Add(a,b)=>Term::Add(Box::new(lower(a)),Box::new(lower(b))),
            Expr::Mul(a,b)=>Term::Mul(Box::new(lower(a)),Box::new(lower(b))),
            Expr::Neg(a)=>Term::Neg(Box::new(lower(a))),
        }}
        self.add(lower(&c.definition))
    }
    pub fn expand(&self,t:&Term,budget:usize)->Result<Expr,Error>{
        // Count all visits and substitution copies, not just output nodes.
        fn tick(f:&mut usize)->Result<(),Error>{*f=f.checked_sub(1).ok_or(Error::Budget)?;Ok(())}
        fn copy(e:&Expr,f:&mut usize,depth:usize)->Result<Expr,Error>{
            if depth>128{return Err(Error::Budget);}tick(f)?;
            Ok(match e{
                Expr::Const(n)=>Expr::Const(*n),Expr::Var(i)=>Expr::Var(*i),
                Expr::Add(a,b)=>Expr::Add(Box::new(copy(a,f,depth+1)?),Box::new(copy(b,f,depth+1)?)),
                Expr::Mul(a,b)=>Expr::Mul(Box::new(copy(a,f,depth+1)?),Box::new(copy(b,f,depth+1)?)),
                Expr::Neg(a)=>Expr::Neg(Box::new(copy(a,f,depth+1)?)),
            })
        }
        fn go(g:&Grammar,t:&Term,arg:Option<&Expr>,ceiling:usize,f:&mut usize,depth:usize)->Result<Expr,Error>{
            if depth>128{return Err(Error::Budget);}tick(f)?;
            Ok(match t{
                Term::Const(n)=>Expr::Const(*n),
                Term::Var(i)=>match arg{Some(e) if *i==0=>copy(e,f,depth+1)?,Some(_)=>return Err(Error::MissingVariable),None=>Expr::Var(*i)},
                Term::Add(a,b)=>Expr::Add(Box::new(go(g,a,arg,ceiling,f,depth+1)?),Box::new(go(g,b,arg,ceiling,f,depth+1)?)),
                Term::Mul(a,b)=>Expr::Mul(Box::new(go(g,a,arg,ceiling,f,depth+1)?),Box::new(go(g,b,arg,ceiling,f,depth+1)?)),
                Term::Neg(a)=>Expr::Neg(Box::new(go(g,a,arg,ceiling,f,depth+1)?)),
                Term::Call(i,a)=>{
                    if *i>=ceiling{return Err(Error::InvalidProgram);}
                    let d=g.definitions.get(*i).ok_or(Error::InvalidProgram)?;
                    let value=go(g,a,arg,ceiling,f,depth+1)?;
                    go(g,d,Some(&value),*i,f,depth+1)?
                }
            })
        }
        let mut fuel=budget.min(4096);
        let e=go(self,t,None,self.len(),&mut fuel,0)?;
        compile(&e,128)?;Ok(e)
    }
    pub fn executable(&self,t:&Term,arity:usize,budget:usize)->Result<Cell,Error>{
        Cell::new(&self.expand(t,budget)?,arity,128)
    }
}
#[cfg(test)]
mod tests{
    use super::*;
    fn call(i:usize,t:Term)->Term{Term::Call(i,Box::new(t))}
    #[test] fn extracted_concept_composition(){
        let f=|i|Expr::Mul(Box::new(Expr::Var(i)),Box::new(Expr::Add(Box::new(Expr::Var(i)),Box::new(Expr::Const(1)))));
        let cs=crate::concept::extract(&[f(0),f(1),f(2)],8,3,15).unwrap();
        let c=cs.iter().find(|c|c.nodes==5).unwrap();
        let mut g=Grammar::default();let id=g.add_concept(c).unwrap();
        let t=call(id,Term::Var(0));
        assert_eq!(g.expand(&t,100),Ok(f(0)));
        assert_eq!(g.executable(&t,1,100).unwrap().integer(&[7],5),Ok(56));
        let next=g.add(call(id,call(id,Term::Var(0)))).unwrap();
        assert_eq!(g.executable(&call(next,Term::Var(0)),1,1000).unwrap().integer(&[2],128),Ok(42));
    }
    #[test] fn rejects_cycles_and_limits(){
        let mut g=Grammar::default();
        assert_eq!(g.add(call(0,Term::Var(0))),Err(Error::InvalidProgram));
        assert_eq!(g.add(Term::Var(1)),Err(Error::MissingVariable));
        assert_eq!(g.add(Term::Var(0)),Ok(0));
        assert_eq!(g.add(call(1,Term::Var(0))),Err(Error::InvalidProgram));
        assert_eq!(g.expand(&call(0,Term::Var(0)),1),Err(Error::Budget));
        assert_eq!(g.len(),1);
    }
}
