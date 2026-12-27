"""Experimental symbolic Pauli transformations; no acceptance decisions."""
def commute(a,b):return sum(x!='I' and y!='I' and x!=y for x,y in zip(a,b))%2==0

def combine(rotations):
    out=[]
    for p,k in rotations:
        if not k or set(p)=={'I'}:continue
        for i in range(len(out)-1,-1,-1):
            q,l=out[i]
            if q==p:
                v=(k+l)%8
                if v:out[i]=(p,v)
                else:out.pop(i)
                break
            if not commute(p,q):out.append((p,k));break
        else:out.append((p,k))
    return out

def compatible_blocks(rotations):
    block=[];frame=None
    for p,k in rotations:
        if not k or set(p)=={'I'}:continue
        if frame is None:frame=['I']*len(p)
        if any(a!='I' and b!='I' and a!=b for a,b in zip(frame,p)):
            yield ''.join(frame),block;block=[];frame=['I']*len(p)
        frame=[b if a=='I' else a for a,b in zip(frame,p)];block.append((p,k))
    if block:yield ''.join(frame),block

def clifford_frame(width,native_gates):
    """Pull T rotations through a Clifford prefix as signed Pauli eigenphases.
    Sign is retained as a global eighth-root phase, not discarded.
    Bound the symbolic search independently of the exact verifier.
    """
    frame=[];rot=[];global_phase=0
    for op,*q in native_gates:
        if op in ('T','TDG'):
            if len(frame)>256 or len(rot)>=128:raise ValueError('Clifford frame budget')
            x=[0]*width;z=[0]*width;z[q[0]]=1;sign=0
            for c,*r in reversed(frame):
                if c.startswith('G'):continue
                a=r[0];xx=x[a];zz=z[a]
                if c=='H':sign^=xx&zz;x[a],z[a]=zz,xx
                elif c=='S':sign^=xx&(zz^1);z[a]^=xx
                elif c=='SDG':sign^=xx&zz;z[a]^=xx
                elif c=='X':sign^=zz
                elif c=='Z':sign^=xx
                elif c=='CX':
                    b=r[1];sign^=xx&z[b]&(x[b]^zz^1);x[b]^=xx;z[a]^=z[b]
                else:raise ValueError('unsupported Clifford gate')
            k=1 if op=='T' else 7
            if sign:global_phase=(global_phase+k)%8;k=(-k)%8
            rot.append((''.join('IZXY'[2*a+b] for a,b in zip(x,z)),k))
        elif op in ('H','S','SDG','X','Z','CX') or op.startswith('G'):frame.append((op,*q))
        else:raise ValueError('not a native Clifford+T circuit')
    return rot,tuple(frame),global_phase
