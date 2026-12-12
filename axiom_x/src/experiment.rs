//! Uniform-weight deterministic experiment selection for a completed finite grammar.
use crate::{Error,cell::Cell,counterexample::Observation,synthesis::{self,Outcome}};
use std::collections::{BTreeMap,BTreeSet};
#[derive(Clone,Debug,PartialEq,Eq)]
pub struct Experiment {pub x:i64,pub partitions:BTreeMap<i64,usize>,pub separated_pairs:u64}
#[derive(Clone,Debug,PartialEq,Eq)]
pub enum Plan { Selected(Experiment), IncompleteSearch, InconsistentEvidence, UnresolvedCandidates, NoDistinction, InsufficientCandidates, Budget }
pub fn plan(observations:&[Observation],bound:i64,candidate_limit:usize,evaluation_limit:usize,inputs:&[i64],prediction_limit:usize)->Result<Plan,Error>{
    if inputs.len()>4096||prediction_limit>1000000{return Err(Error::Budget);}
    let report=synthesis::search(observations,bound,candidate_limit,evaluation_limit)?;
    if report.inconsistent_evidence{return Ok(Plan::InconsistentEvidence);}
    if !report.complete{return Ok(Plan::IncompleteSearch);}
    if report.trials.iter().any(|t|t.outcome==Outcome::Unresolved){return Ok(Plan::UnresolvedCandidates);}
    let cells:Vec<Cell>=report.trials.iter().filter(|t|t.outcome==Outcome::Consistent)
        .map(|t|Cell::new(&t.polynomial.expression(),1,9)).collect::<Result<_,_>>()?;
    if cells.len()<2{return Ok(Plan::InsufficientCandidates);}
    let observed:BTreeSet<_>=observations.iter().map(|o|o.x).collect();
    let options:BTreeSet<_>=inputs.iter().copied().filter(|x|!observed.contains(x)).collect();
    if options.len().checked_mul(cells.len()).ok_or(Error::Budget)?>prediction_limit{return Ok(Plan::Budget);}
    let mut best:Option<Experiment>=None;
    for x in options{
        let mut partitions=BTreeMap::new();
        for cell in &cells{
            let Ok(y)=cell.integer(&[x],9) else{return Ok(Plan::UnresolvedCandidates)};
            *partitions.entry(y).or_insert(0usize)+=1;
        }
        let n=cells.len() as u64;
        let same:u64=partitions.values().map(|&k|{let k=k as u64;k*(k-1)/2}).sum();
        let separated_pairs=n*(n-1)/2-same;
        if separated_pairs>0&&best.as_ref().map_or(true,|b|separated_pairs>b.separated_pairs){
            best=Some(Experiment{x,partitions,separated_pairs});
        }
    }
    Ok(best.map_or(Plan::NoDistinction,Plan::Selected))
}
#[cfg(test)]
mod tests{
    use super::*;
    #[test] fn distinguish_and_update(){
        let mut obs=vec![Observation{x:0,y:0},Observation{x:1,y:2}];
        let p=plan(&obs,2,125,1000,&[3,2,1,0,2],100).unwrap();
        let Plan::Selected(e)=p else{panic!("expected experiment")};
        assert_eq!(e.x,2);
        assert_eq!(e.partitions,BTreeMap::from([(4,1),(6,1),(8,1)]));
        assert_eq!(e.separated_pairs,3);
        obs.push(Observation{x:e.x,y:6});
        assert_eq!(plan(&obs,2,125,1000,&[3],100),Ok(Plan::InsufficientCandidates));
    }
    #[test] fn abstention(){
        let obs=[Observation{x:0,y:0},Observation{x:1,y:2}];
        assert_eq!(plan(&obs,2,1,1000,&[2],100),Ok(Plan::IncompleteSearch));
        assert_eq!(plan(&obs,2,125,1000,&[0,1],100),Ok(Plan::NoDistinction));
        assert_eq!(plan(&obs,2,125,1000,&[2],0),Ok(Plan::Budget));
        assert_eq!(plan(&obs,2,125,1000,&[i64::MAX],100),Ok(Plan::UnresolvedCandidates));
        assert_eq!(plan(&[Observation{x:0,y:0},Observation{x:0,y:1}],2,125,1000,&[2],100),Ok(Plan::InconsistentEvidence));
    }
}
