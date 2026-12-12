//! Versioned, bounded training-evidence snapshots. Relearn on load.
//! Not cryptographic authentication or an append-only evidence ledger.
use crate::{Expr,Error,Op,compile,abstraction::{self,Abstraction}};
use std::io::{Read,Write};
use std::collections::BTreeMap;
const MAX_BYTES:usize=1024*1024;
#[derive(Clone,Debug,PartialEq,Eq)]
struct Entry { examples:Vec<Expr>, active:bool }
#[derive(Clone,Debug,Default,PartialEq,Eq)]
pub struct Library { entries:BTreeMap<String,Entry> }
fn encode(e:&Expr)->Result<String,Error>{
    let p=compile(e,128)?;
    Ok(p.iter().map(|o|match o{
        Op::Const(n)=>format!("c{}",n),Op::Load(i)=>format!("v{}",i),
        Op::Add=>"a".into(),Op::Mul=>"m".into(),Op::Neg=>"n".into(),
    }).collect::<Vec<_>>().join(","))
}
fn decode(s:&str)->Result<Expr,Error>{
    let mut stack=Vec::new();
    for (i,t) in s.split(',').enumerate(){
        if i>=128{return Err(Error::Budget);}
        let e=match t{
            "a"|"m"=>{let b=Box::new(stack.pop().ok_or(Error::InvalidProgram)?);let a=Box::new(stack.pop().ok_or(Error::InvalidProgram)?);if t=="a"{Expr::Add(a,b)}else{Expr::Mul(a,b)}},
            "n"=>Expr::Neg(Box::new(stack.pop().ok_or(Error::InvalidProgram)?)),
            _=>if let Some(n)=t.strip_prefix('c'){Expr::Const(n.parse().map_err(|_|Error::InvalidProgram)?)}
                else if let Some(n)=t.strip_prefix('v'){Expr::Var(n.parse().map_err(|_|Error::InvalidProgram)?)}
                else{return Err(Error::InvalidProgram)},
        };stack.push(e);
    }
    if stack.len()!=1{return Err(Error::InvalidProgram);}
    let e=stack.pop().unwrap();
    if encode(&e)?!=s{return Err(Error::InvalidProgram);}
    Ok(e)
}
fn key(es:&[Expr])->Result<String,Error>{
    if es.len()>256{return Err(Error::Budget);}
    Ok(es.iter().map(encode).collect::<Result<Vec<_>,_>>()?.join(";"))
}
impl Library{
    pub fn insert(&mut self,examples:&[Expr])->Result<String,Error>{
        let id=key(examples)?;
        if abstraction::learn(examples,128,256)?.is_none(){return Err(Error::InvalidProgram);}
        if !self.entries.contains_key(&id)&&self.entries.len()>=256{return Err(Error::Budget);}
        self.entries.entry(id.clone()).or_insert_with(||Entry{examples:examples.to_vec(),active:true});
        Ok(id)
    }
    pub fn invalidate(&mut self,id:&str)->bool{
        if let Some(e)=self.entries.get_mut(id){e.active=false;true}else{false}
    }
    pub fn retrieve(&self,id:&str)->Result<Option<Abstraction>,Error>{
        match self.entries.get(id){
            Some(e) if e.active=>abstraction::learn(&e.examples,128,256),
            _=>Ok(None),
        }
    }
    pub fn save(&self,mut w:impl Write)->std::io::Result<()>{
        let mut s=String::from("AXIOM-KNOWLEDGE-1\n");
        for (id,e) in &self.entries{
            s.push(if e.active{'1'}else{'0'});s.push('\t');s.push_str(id);s.push('\n');
            if s.len()>MAX_BYTES{return Err(std::io::Error::new(std::io::ErrorKind::InvalidData,"snapshot budget"));}
        }
        w.write_all(s.as_bytes())
    }
    pub fn load(r:impl Read)->Result<Self,Error>{
        let mut s=String::new();
        r.take((MAX_BYTES+1) as u64).read_to_string(&mut s).map_err(|_|Error::InvalidProgram)?;
        if s.len()>MAX_BYTES{return Err(Error::Budget);}
        if !s.ends_with('\n'){return Err(Error::InvalidProgram);}
        let mut lines=s.lines();
        if lines.next()!=Some("AXIOM-KNOWLEDGE-1"){return Err(Error::InvalidProgram);}
        let mut lib=Self::default();
        for line in lines{
            let (flag,id)=line.split_once('\t').ok_or(Error::InvalidProgram)?;
            if !matches!(flag,"0"|"1")||lib.entries.contains_key(id){return Err(Error::InvalidProgram);}
            let mut es=Vec::new();
            for e in id.split(';'){
                if es.len()>=256{return Err(Error::Budget);}
                es.push(decode(e)?);
            }
            if lib.insert(&es)?!=id{return Err(Error::InvalidProgram);}
            if flag=="0"{lib.invalidate(id);}
        }
        Ok(lib)
    }
}
#[cfg(test)]
mod tests{
    use super::*;
    use crate::inheritance::Reusable;
    #[test] fn roundtrip_and_revocation(){
        let es=[Expr::Const(3),Expr::Const(5)];
        let mut lib=Library::default();let id=lib.insert(&es).unwrap();
        let mut bytes=Vec::new();lib.save(&mut bytes).unwrap();
        let mut loaded=Library::load(&bytes[..]).unwrap();
        assert_eq!(lib,loaded);
        let a=loaded.retrieve(&id).unwrap().unwrap();
        assert_eq!(Reusable::new(&a,0,1).unwrap().run(&[],&[11],1),Ok(11));
        assert!(loaded.invalidate(&id));
        assert_eq!(loaded.insert(&es).unwrap(),id);
        assert_eq!(loaded.retrieve(&id),Ok(None));
        bytes.clear();loaded.save(&mut bytes).unwrap();
        assert_eq!(Library::load(&bytes[..]).unwrap().retrieve(&id),Ok(None));
    }
    #[test] fn malformed(){
        for s in ["bad\n","AXIOM-KNOWLEDGE-1\n1\ta\n","AXIOM-KNOWLEDGE-1\n1\tc03;c5\n","AXIOM-KNOWLEDGE-1\n1\tc3;c5","AXIOM-KNOWLEDGE-1\n1\tc3;c5\n1\tc3;c5\n"]{
            assert!(Library::load(s.as_bytes()).is_err());
        }
    }
}
