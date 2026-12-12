//! Constant-parameter anti-unification for aligned expression families.
//! No algebraic equivalence or unseen-family claim follows from reconstruction.
use crate::{compile,Error,Expr};
#[derive(Clone,Debug,PartialEq,Eq)]
pub enum Template {
    Const(i64), Var(usize), Param(usize),
    Add(Box<Template>,Box<Template>), Mul(Box<Template>,Box<Template>), Neg(Box<Template>),
}
#[derive(Clone,Debug,PartialEq,Eq)]
pub struct Abstraction { template:Template, columns:Vec<Vec<i64>>, examples:usize }
impl Abstraction {
    pub fn template(&self)->&Template{&self.template}
    pub fn parameters(&self)->usize{self.columns.len()}
    pub fn training_parameters(&self,i:usize)->Option<Vec<i64>>{
        if i>=self.examples{return None;}
        Some(self.columns.iter().map(|c|c[i]).collect())
    }
    pub fn instantiate(&self,params:&[i64])->Result<Expr,Error>{
        if params.len()!=self.parameters(){return Err(Error::MissingVariable);}
        fn go(t:&Template,p:&[i64])->Expr{
            match t {
                Template::Const(n)=>Expr::Const(*n),Template::Var(i)=>Expr::Var(*i),
                Template::Param(i)=>Expr::Const(p[*i]),
                Template::Add(a,b)=>Expr::Add(Box::new(go(a,p)),Box::new(go(b,p))),
                Template::Mul(a,b)=>Expr::Mul(Box::new(go(a,p)),Box::new(go(b,p))),
                Template::Neg(a)=>Expr::Neg(Box::new(go(a,p))),
            }
        }
        Ok(go(&self.template,params))
    }
}
pub fn learn(examples:&[Expr],node_limit:usize,example_limit:usize)->Result<Option<Abstraction>,Error>{
    if examples.len()<2{return Ok(None);}
    if examples.len()>example_limit.min(256){return Err(Error::Budget);}
    for e in examples{compile(e,node_limit.min(128))?;}
    fn go(es:&[&Expr],cols:&mut Vec<Vec<i64>>)->Option<Template>{
        match es[0] {
            Expr::Const(_)=>{
                let values:Vec<i64>=es.iter().map(|e|if let Expr::Const(n)=e{Some(*n)}else{None}).collect::<Option<_>>()?;
                if values.iter().all(|n|*n==values[0]){return Some(Template::Const(values[0]));}
                let i=match cols.iter().position(|c|*c==values){Some(i)=>i,None=>{cols.push(values);cols.len()-1}};
                Some(Template::Param(i))
            }
            Expr::Var(i)=>if es.iter().all(|e|matches!(e,Expr::Var(j) if j==i)){Some(Template::Var(*i))}else{None},
            Expr::Add(..)|Expr::Mul(..)=>{
                let add=matches!(es[0],Expr::Add(..));
                let pairs:Vec<(&Expr,&Expr)>=es.iter().map(|e|match e{
                    Expr::Add(a,b) if add=>Some((&**a,&**b)),
                    Expr::Mul(a,b) if !add=>Some((&**a,&**b)),
                    _=>None,
                }).collect::<Option<_>>()?;
                let l:Vec<_>=pairs.iter().map(|p|p.0).collect();
                let r:Vec<_>=pairs.iter().map(|p|p.1).collect();
                let a=Box::new(go(&l,cols)?);let b=Box::new(go(&r,cols)?);
                Some(if add{Template::Add(a,b)}else{Template::Mul(a,b)})
            }
            Expr::Neg(_)=>{
                let inner:Vec<&Expr>=es.iter().map(|e|if let Expr::Neg(a)=e{Some(&**a)}else{None}).collect::<Option<_>>()?;
                Some(Template::Neg(Box::new(go(&inner,cols)?)))
            }
        }
    }
    let refs:Vec<_>=examples.iter().collect();let mut columns=Vec::new();
    let Some(template)=go(&refs,&mut columns) else{return Ok(None);};
    if columns.is_empty(){return Ok(None);}
    let a=Abstraction{template,columns,examples:examples.len()};
    for (i,e) in examples.iter().enumerate(){
        if a.instantiate(&a.training_parameters(i).ok_or(Error::InvalidProgram)?)?!=*e{return Err(Error::InvalidProgram);}
    }
    Ok(Some(a))
}
#[cfg(test)]
mod tests{
    use super::*;
    use crate::cell::Cell;
    fn family(n:i64)->Expr{
        Expr::Mul(Box::new(Expr::Const(n)),Box::new(Expr::Add(Box::new(Expr::Var(0)),Box::new(Expr::Const(2)))))
    }
    #[test] fn transfer_control(){
        let a=learn(&[family(3),family(5),family(7)],16,3).unwrap().unwrap();
        assert_eq!(a.parameters(),1);
        assert_eq!(a.training_parameters(1),Some(vec![5]));
        assert_eq!(a.training_parameters(3),None);
        assert_eq!(a.instantiate(&[11]),Ok(family(11)));
        let cell=Cell::new(&a.instantiate(&[11]).unwrap(),1,5).unwrap();
        assert_eq!(cell.integer(&[4],5),Ok(66));
        assert_eq!(a.instantiate(&[]),Err(Error::MissingVariable));
    }
    #[test] fn repeated_columns_and_negative_controls(){
        let pair=|a,b|Expr::Add(Box::new(Expr::Const(a)),Box::new(Expr::Const(b)));
        let a=learn(&[pair(2,2),pair(3,3)],3,2).unwrap().unwrap();
        assert_eq!(a.parameters(),1);assert_eq!(a.instantiate(&[9]),Ok(pair(9,9)));
        let b=learn(&[pair(2,2),pair(3,4)],3,2).unwrap().unwrap();
        assert_eq!(b.parameters(),2);
        assert_eq!(learn(&[Expr::Var(0),Expr::Var(1)],3,2),Ok(None));
        assert_eq!(learn(&[family(3),family(3)],5,2),Ok(None));
        assert_eq!(learn(&[family(3),family(5)],4,2),Err(Error::Budget));
        assert_eq!(learn(&[family(3),family(5)],5,1),Err(Error::Budget));
    }
}
