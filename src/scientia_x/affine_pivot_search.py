"""Maximum common independent column sets over GF(2), up to a caller cap.
Uses augmenting paths for the intersection of two linear matroids.
"""
def reduce(v,b):
 while v:
  k=v.bit_length()-1
  if k not in b:break
  v^=b[k]
 return v
def rank(vals):
 b={}
 for v in vals:
  v=reduce(v,b)
  if v:b[v.bit_length()-1]=v
 return len(b)
def common_basis(A,B,limit=60):
 """Return a maximum common independent set, capped at limit."""
 if limit<0 or set(A)!=set(B) or any(v<0 for v in A.values()) or any(v<0 for v in B.values()):raise ValueError("invalid common-pivot problem")
 # Exact augmenting-path matroid intersection; exchange graph convention:
 # source A-independent, sink B-independent, outside->inside B exchange,
 # inside->outside A exchange.
 U=sorted(q for q in A if A[q] and B[q]);I=set()
 while len(I)<limit:
  S=set(q for q in U if q not in I and rank([A[x] for x in I]+[A[q]])==len(I)+1)
  T=set(q for q in U if q not in I and rank([B[x] for x in I]+[B[q]])==len(I)+1)
  parent={q:None for q in S};queue=sorted(S);end=None
  for x in queue:
   if x in T:end=x;break
   if x in I:
    N=[q for q in U if q not in I and rank([A[z] for z in I-{x}]+[A[q]])==len(I)]
   else:
    N=[q for q in I if rank([B[z] for z in I-{q}]+[B[x]])==len(I)]
   for q in N:
    if q not in parent:parent[q]=x;queue.append(q)
  if end is None:break
  while end is not None:I.symmetric_difference_update({end});end=parent[end]
  assert rank([A[x] for x in I])==rank([B[x] for x in I])==len(I)
 return sorted(I)
