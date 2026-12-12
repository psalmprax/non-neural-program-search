//! Restricted affine normalisation, followed by structural abstraction.
//! Algebraic certificates do not establish bounded VM error equivalence.
use crate::{compile,Error,Expr};
use crate::abstraction::{self,Abstraction};
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub struct Affine { pub slope:i64,pub offset:i64 }
fn add(a:i64,b:i64)->Result<i64,Error>{a.checked_add(b).ok_or(Error::Overflow)}
fn mul(a:i64,b:i64)->Result<i64,Error>{a.checked_mul(b).ok_or(Error::Overflow)}
pub fn coefficients(e:&Expr,limit:usize)->Result<Option<Affine>,Error>{
    compile(e,limit.min(128))?;
    fn go(e:&Expr)->Result<Option<Affine>,Error>{
        let c=match e{
            Expr::Const(n)=>Affine{slope:0,offset:*n},
            Expr::Var(0)=>Affine{slope:1,offset:0},
            Expr::Var(_)=>return Ok(None),
            Expr::Neg(a)=>{let Some(a)=go(a)? else{return Ok(None)};Affine{slope:mul(-1,a.slope)?,offset:mul(-1,a.offset)?}},
            Expr::Add(a,b)|Expr::Mul(a,b)=>{
                let (Some(a),Some(b))=(go(a)?,go(b)?) else{return Ok(None)};
                if matches!(e,Expr::Add(..)){Affine{slope:add(a.slope,b.slope)?,offset:add(a.offset,b.offset)?}}
                else if a.slope==0 {Affine{slope:mul(a.offset,b.slope)?,offset:mul(a.offset,b.offset)?}}
                else if b.slope==0 {Affine{slope:mul(b.offset,a.slope)?,offset:mul(b.offset,a.offset)?}}
                else{return Ok(None)}
            }
        };Ok(Some(c))
    }
    go(e)
}
fn factored(c:Affine)->Option<Expr>{
    if c.slope==0{return None;}
    let q=c.offset.checked_div(c.slope)?;
    if q.checked_mul(c.slope)!=Some(c.offset){return None;}
    Some(Expr::Mul(Box::new(Expr::Const(c.slope)),Box::new(Expr::Add(Box::new(Expr::Var(0)),Box::new(Expr::Const(q))))))
}
#[derive(Clone,Debug,PartialEq,Eq)]
pub struct Certificate {pub original:Expr,pub aligned:Expr,pub coefficients:Affine}
pub fn verify(c:&Certificate,limit:usize)->bool{
    // Recompute both sides; do not trust claimed coefficients.
    coefficients(&c.original,limit)==Ok(Some(c.coefficients)) &&
    coefficients(&c.aligned,limit)==Ok(Some(c.coefficients))
}
#[derive(Clone,Debug,PartialEq,Eq)]
pub struct AlignedFamily {pub abstraction:Abstraction,pub certificates:Vec<Certificate>}
pub fn learn(examples:&[Expr],node_limit:usize,example_limit:usize)->Result<Option<AlignedFamily>,Error>{
    if examples.len()<2{return Ok(None);}
    if examples.len()>example_limit.min(256){return Err(Error::Budget);}
    let mut certificates=Vec::new();
    for e in examples{
        let Some(c)=coefficients(e,node_limit)? else{return Ok(None)};
        let Some(aligned)=factored(c) else{return Ok(None)};
        let cert=Certificate{original:e.clone(),aligned,coefficients:c};
        compile(&cert.aligned,node_limit.min(128))?;
        if !verify(&cert,node_limit){return Err(Error::InvalidProgram);}
        certificates.push(cert);
    }
    let aligned:Vec<_>=certificates.iter().map(|c|c.aligned.clone()).collect();
    let Some(abstraction)=abstraction::learn(&aligned,node_limit,example_limit)? else{return Ok(None)};
    Ok(Some(AlignedFamily{abstraction,certificates}))
}
#[cfg(test)]
mod tests{
    use super::*;
    fn m(a:Expr,b:Expr)->Expr{Expr::Mul(Box::new(a),Box::new(b))}
    fn a(a:Expr,b:Expr)->Expr{Expr::Add(Box::new(a),Box::new(b))}
    fn expanded(n:i64,k:i64)->Expr{a(m(Expr::Const(n),Expr::Var(0)),Expr::Const(k))}
    #[test] fn mixed_representation(){
        let f=learn(&[expanded(3,6),m(Expr::Const(5),a(Expr::Var(0),Expr::Const(2))),expanded(7,14)],16,3).unwrap().unwrap();
        assert_eq!(f.abstraction.parameters(),1);
        assert!(f.certificates.iter().all(|c|verify(c,16)));
        let unseen=f.abstraction.instantiate(&[11]).unwrap();
        assert_eq!(coefficients(&unseen,16),coefficients(&expanded(11,22),16));
        let mut bad=f.certificates[0].clone();bad.aligned=expanded(3,7);assert!(!verify(&bad,16));
    }
    #[test] fn negative_controls(){
        assert_eq!(learn(&[expanded(3,7),expanded(5,10)],16,2),Ok(None));
        assert_eq!(coefficients(&m(Expr::Var(0),Expr::Var(0)),16),Ok(None));
        assert_eq!(coefficients(&Expr::Var(1),16),Ok(None));
        assert_eq!(coefficients(&a(Expr::Const(i64::MAX),Expr::Const(1)),16),Err(Error::Overflow));
        let f=learn(&[expanded(3,6),expanded(5,15)],16,2).unwrap().unwrap();
        assert_eq!(f.abstraction.parameters(),2);
    }
}
