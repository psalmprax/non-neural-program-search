//! Canonical bounded rationals; intermediate overflow is an explicit failure.
use crate::{Error, Op};
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Rational { n: i64, d: i64 }
fn gcd(mut a: u128, mut b: u128) -> u128 {
    while b != 0 { let r = a % b; a = b; b = r; } a
}
impl Rational {
    pub fn new(n: i64, d: i64) -> Result<Self, Error> { Self::wide(n as i128,d as i128) }
    fn wide(mut n: i128, mut d: i128) -> Result<Self, Error> {
        if d == 0 { return Err(Error::ZeroDenominator); }
        let g = gcd(n.unsigned_abs(),d.unsigned_abs()) as i128;
        n /= g; d /= g;
        if d < 0 { n = n.checked_neg().ok_or(Error::Overflow)?; d = d.checked_neg().ok_or(Error::Overflow)?; }
        Ok(Self { n: i64::try_from(n).map_err(|_| Error::Overflow)?, d: i64::try_from(d).map_err(|_| Error::Overflow)? })
    }
    pub fn parts(self) -> (i64,i64) { (self.n,self.d) }
    pub fn add(self, b: Self) -> Result<Self,Error> {
        let n = (self.n as i128 * b.d as i128).checked_add(b.n as i128 * self.d as i128).ok_or(Error::Overflow)?;
        Self::wide(n,self.d as i128 * b.d as i128)
    }
    pub fn mul(self,b:Self) -> Result<Self,Error> { Self::wide(self.n as i128 * b.n as i128,self.d as i128 * b.d as i128) }
    pub fn neg(self) -> Result<Self,Error> { Self::wide(-(self.n as i128),self.d as i128) }
}
pub fn execute(code:&[Op], vars:&[Rational], fuel:usize) -> Result<Rational,Error> {
    if code.len()>fuel { return Err(Error::Budget); }
    let mut s=Vec::new();
    for op in code {
        match *op {
            Op::Const(n)=>s.push(Rational::new(n,1)?),
            Op::Load(i)=>s.push(*vars.get(i).ok_or(Error::MissingVariable)?),
            Op::Neg=>{let a=s.pop().ok_or(Error::InvalidProgram)?;s.push(a.neg()?);}
            Op::Add|Op::Mul=>{let b=s.pop().ok_or(Error::InvalidProgram)?;let a=s.pop().ok_or(Error::InvalidProgram)?;s.push(if *op==Op::Add {a.add(b)?} else {a.mul(b)?});}
        }
    }
    if s.len()!=1 {return Err(Error::InvalidProgram);}
    Ok(s[0])
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test] fn canonical() {
        assert_eq!(Rational::new(2,-4).unwrap().parts(),(-1,2));
        assert_eq!(Rational::new(0,i64::MIN).unwrap().parts(),(0,1));
        assert_eq!(Rational::new(1,0),Err(Error::ZeroDenominator));
        assert_eq!(Rational::new(i64::MIN,-1),Err(Error::Overflow));
    }
    #[test] fn exact_vm() {
        let a=Rational::new(1,3).unwrap();let b=Rational::new(1,6).unwrap();
        assert_eq!(execute(&[Op::Load(0),Op::Load(1),Op::Add],&[a,b],3).unwrap().parts(),(1,2));
        assert_eq!(a.mul(b).unwrap().parts(),(1,18));
    }
}
