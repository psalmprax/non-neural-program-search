"""Schema-independent memory of polynomial evaluation maps for the witness grammar."""
from collections import OrderedDict
from itertools import combinations_with_replacement
import numpy as np
from .witness_kernel import first_failure
from .witness_search import VERSION, Receipt, _inputs, search, verify


def _expand(expr, slots):
    """Integer coefficients over sorted tuples of variable positions."""
    kind = expr[0]
    if kind == 'var':
        return {(slots[expr[1]],): 1}
    if kind == 'const':
        return {(): int(expr[1])}
    a, b = (_expand(x, slots) for x in expr[1:])
    if kind == 'mul':
        z = {}
        for u, s in a.items():
            for v, t in b.items():
                key = tuple(sorted(u+v))
                z[key] = z.get(key, 0) + s*t
    elif kind in ('add', 'sub'):
        z = a.copy()
        for v, t in b.items():
            z[v] = z.get(v, 0) + (t if kind == 'add' else -t)
    else:
        raise ValueError('unsupported grammar')
    return {k:v for k,v in z.items() if v}


def _compile(space, names):
    # Unique polynomial classes share an evaluation. Preserve every AST witness.
    slots = {name:i for i,name in enumerate(names)}
    basis = [m for n in range(4) for m in combinations_with_replacement(range(len(names)), n)]
    positions = {m:i for i,m in enumerate(basis)}
    classes, group = {}, []
    for tree in space.trees:
        form = tuple(sorted((positions[key], coef) for key,coef in _expand(tree,slots).items()))
        group.append(classes.setdefault(form, len(classes)))
    width = max(map(len,classes))
    indices = np.zeros((width,len(classes)), dtype=np.int16)
    coefs = np.zeros((width,len(classes)), dtype=np.int64)
    for form,i in classes.items():
        for j,(index,c) in enumerate(form):
            indices[j,i], coefs[j,i] = index,c
    if np.abs(coefs).sum(axis=0).max()>8:
        raise ArithmeticError('integer bound exceeded')
    monomials = np.array([m+(len(names),)*(3-len(m)) for m in basis], dtype=np.int16)
    arrays = monomials, indices, coefs, np.array(group,dtype=np.int32)
    for a in arrays:
        a.flags.writeable = False
    return arrays


class TransferMemory:
    """Reuse only grammar structure. Every example and target is evaluated afresh."""
    def __init__(self, limit=2**20):
        if type(limit) is not int or not 1<=limit<=2**30:
            raise ValueError('invalid byte budget')
        self.limit=limit
        self.bytes=0
        self._data=OrderedDict()

    def solve(self,problem,*,plan='numpy'):
        space,x,y,digest=_inputs(problem)
        d=len(problem.variable_names)
        # Non-leaf expressions in the witness grammar are lexically sorted.
        # Canonicalize operand slots and the first d variable leaves.
        perm=np.argsort(problem.variable_names)
        rank=np.argsort(perm)
        slots=np.arange(16,dtype=np.uint32)
        slots[:d]=rank
        words=space.words
        key_words=(words>>12)<<12
        for shift in (0,4,8):
            used=(words>>12)&7 if shift==4 else (words>>15 if shift==8 else 1)
            key_words |= np.where(used!=0,slots[(words>>shift)&15],np.uint32(0))<<shift
        key_words[:d]=key_words[perm]
        key=(VERSION,d,key_words.tobytes())
        hit=key in self._data
        if not hit:
            basis,idx,coef,group=_compile(space,sorted(problem.variable_names))
            group=group.copy()
            group[:d]=group[perm]
            group.flags.writeable=False
            arrays=basis,idx,coef,group
            size=sum(a.nbytes for a in arrays)+len(key[2])
            if size>self.limit:
                receipt=search(problem,plan=plan,fuse=True).receipt
                return receipt,verify(problem,receipt),dict(route='cold')
            while self.bytes+size>self.limit:
                self.bytes-=self._data.popitem(last=False)[1][0]
            self._data[key]=size,arrays
            self.bytes+=size
        self._data.move_to_end(key)
        basis,idx,coef,classes=self._data[key][1]
        factors=np.column_stack((x[:,perm],np.ones(len(x),dtype=np.int64)))
        values=np.prod(factors[:,basis],axis=-1,dtype=np.int64)
        failed=np.zeros(coef.shape[1],dtype=np.uint16)
        active=np.arange(len(failed))
        for step,(row,goal) in enumerate(zip(values,y),1):
            # For 3 leaves and |x|<=1024, each term and the sum fit in int64.
            if not len(active):
                break
            result=(row[idx[:,active]]*coef[:,active]).sum(axis=0)
            bad=result!=goal
            failed[active[bad]]=step
            active=active[~bad]
        expected=failed[classes]
        expected[:d]=expected[rank]
        actual=first_failure(space.words,x,y,plan)
        if not np.array_equal(expected,actual):
            raise ArithmeticError('polynomial and packed AST results differ')
        counts=np.where(expected==0,len(y),expected).astype(np.int64)
        receipt=Receipt(digest,tuple(range(int(counts.max()))),
                        tuple((expected.astype(np.int64)-1).tolist()),int(counts.sum()),True)
        survivors=tuple(space.trees[i] for i in np.flatnonzero(expected==0))
        return receipt,survivors,dict(route='transfer' if hit else 'compile',
                                      classes=len(failed),trees=len(classes))
