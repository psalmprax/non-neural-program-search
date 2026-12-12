//! Root-level factoring proposals. Certificates are checked against syntax.
//! Algebraic equivalence over unbounded integers/rationals does NOT imply
//! identical overflow or missing-variable behaviour in the bounded VM.
use crate::{Expr, Error, compile};
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct FactorCertificate { pub original: Expr, pub transformed: Expr }
pub fn verify(c:&FactorCertificate)->bool {
    match (&c.original,&c.transformed) {
        (Expr::Add(l,r),Expr::Mul(f,s))=>match (&**l,&**r,&**s) {
            (Expr::Mul(a,b),Expr::Mul(d,e),Expr::Add(x,y))=>a==d && a==f && b==x && e==y,
            _=>false,
        },
        _=>false,
    }
}
pub fn propose(root:&Expr, limit:usize)->Result<Option<FactorCertificate>,Error>{
    let before=compile(root,limit)?.len();
    if let Expr::Add(l,r)=root {
        if let (Expr::Mul(a,b),Expr::Mul(d,e))=(&**l,&**r) {
            if a==d {
                let transformed=Expr::Mul(a.clone(),Box::new(Expr::Add(b.clone(),e.clone())));
                let c=FactorCertificate{original:root.clone(),transformed};
                if verify(&c) && compile(&c.transformed,limit)?.len()<before {return Ok(Some(c));}
            }
        }
    }
    Ok(None)
}
#[cfg(test)]
mod tests {
    use super::*;
    use crate::execute;
    fn m(a:Expr,b:Expr)->Expr{Expr::Mul(Box::new(a),Box::new(b))}
    #[test] fn factor_and_reject_tampering(){
        let x=Expr::Var(0);
        let e=Expr::Add(Box::new(m(x.clone(),Expr::Var(1))),Box::new(m(x,Expr::Var(2))));
        let mut c=propose(&e,7).unwrap().unwrap();
        assert!(verify(&c));
        let p=compile(&e,7).unwrap();let q=compile(&c.transformed,7).unwrap();
        assert_eq!((p.len(),q.len()),(7,5));
        for a in -3..=3 {for b in -3..=3 {for d in -3..=3 {
            assert_eq!(execute(&p,&[a,b,d],7),execute(&q,&[a,b,d],7));
        }}}
        c.transformed=Expr::Const(0);assert!(!verify(&c));
    }
    #[test] fn overflow_semantics_differ(){
        let e=Expr::Add(Box::new(m(Expr::Var(0),Expr::Const(2))),Box::new(m(Expr::Var(0),Expr::Const(-2))));
        let c=propose(&e,7).unwrap().unwrap();
        assert_eq!(execute(&compile(&e,7).unwrap(),&[i64::MAX],7),Err(Error::Overflow));
        assert_eq!(execute(&compile(&c.transformed,7).unwrap(),&[i64::MAX],7),Ok(0));
    }
}
