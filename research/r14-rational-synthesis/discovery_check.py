from fractions import Fraction as Q
import random,json
from discover import hypotheses,reduced_model_status
from verify import equivalent,vfield
r=random.Random(2861926)
M=[(0,0),(1,0),(0,1),(2,0),(1,1),(0,2),(2,1),(1,2)]
def val(st,c,p):
 a,b,d=st;x,y=p
 def m(i):u,v=M[i];return x**u*y**v
 den=1+c[2]*m(d)
 return (c[0]*m(a)+c[1]*m(b))/den if den else None
positive=0;challenge=0;negative=0
for i in range(12):
 a,b=sorted(r.sample(range(8),2));st=(a,b,r.randrange(1,6))
 c=[Q(r.choice([-1,1])*r.randrange(20,1000),r.randrange(11,97)) for _ in range(3)]
 if i==0:c=[Q(0),Q(0),c[2]]
 if i==1:c[2]=Q(0)
 pts=[]
 while len(pts)<8:
  p=(Q(r.randrange(-15,16),r.randrange(3,19)),Q(r.randrange(-15,16),r.randrange(3,19)))
  if p not in [p for p,t in pts] and val(st,c,p) is not None:pts.append((p,val(st,c,p)))
 status,h=reduced_model_status(hypotheses(pts))
 assert status=='unique' and equivalent(st,c,h['st'],h['base']), (i,status)
 positive+=1
 for j in range(8):
  p=(Q(r.randrange(-20,21),23),Q(r.randrange(-20,21),29));t=val(st,c,p)
  if t is not None:assert vfield(h['st'],h['base'],p)==t;challenge+=1
 # Contradict a recorded value at the identical input. All supports must be inconsistent.
 status,_=reduced_model_status(hypotheses(pts+[(pts[0][0],pts[0][1]+Q(1,13))]));assert status=='none';negative+=1
print(json.dumps({'arbitrary_rational_coefficients_cases':positive,'including_zero_and_polynomial_controls':2,'unseen_exact_predictions':challenge,'contradictory_repeated_measurements_rejected':negative},indent=2))
