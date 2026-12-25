import itertools,random,unittest
from scientia_x.omega_chart_frontier import plan

def record(i,a,b,w,extra=0):
    return {'frame':i,'start':a,'end':b,'width':w,'source_costed':10,'candidate_costed':10+extra,'decoder_costed':0,
            'proof':{'status':'EXACT_ON_ENTRY_CHART','complete':True,'width':w,'source_costed':10,'emitted_costed':10+extra,'entry_decode_costed':0},
            'decoder_proof':{'status':'EXACT_ZERO_TARGET_RECONSTRUCTION','costed':0}}
class FrontierTests(unittest.TestCase):
    def test_exact_budget(self):
        r=random.Random(652911)
        for _ in range(20):
            rows=[record(i,a:=r.randrange(15),a+r.randrange(1,6),900-r.randrange(1,9),r.randrange(3)) for i in range(8)]
            d=plan(rows,[(0,25)],budget=3)
            best=(0,0,0)
            for mask in range(1<<len(rows)):
                ss=sorted((x for i,x in enumerate(rows) if mask>>i&1),key=lambda z:z['start'])
                extra=sum(x['candidate_costed']-x['source_costed'] for x in ss)
                if extra>3 or any(x['end']>y['start'] for x,y in zip(ss,ss[1:])):continue
                best=max(best,(sum(x['end']-x['start'] for x in ss),sum((x['end']-x['start'])*(900-x['width']) for x in ss),-extra))
            self.assertEqual((d['projected_peak_steps'],d['width_step_credit'],-d['additional_costed']),best)
    def test_reject_unverified(self):
        z=record(0,0,20,899);z['proof']['complete']=False
        self.assertFalse(plan([z],[(0,20)])['selected'])
if __name__=='__main__':unittest.main()
