"""Schema-independent memory of polynomial evaluation maps for the witness grammar."""
from collections import OrderedDict
import hashlib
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


def _simplex_grid(d):
    """Exact degree-<=3 multivariate Newton interpolation lattice Delta_{d,3}."""
    pts = [[0] * d]
    for deg in (1, 2, 3):
        for comb in combinations_with_replacement(range(d), deg):
            row = [0] * d
            for idx in comb:
                row[idx] += 1
            pts.append(row)
    return np.array(pts, dtype=np.int64)


def _eval_packed_row(words, row):
    a, b, c = (row[(words >> shift) & 15] for shift in (0, 4, 8))
    op1 = (words >> 12) & 7
    ab = np.choose(op1, (a, a + b, a - b, a * b, b - a))
    op2 = (words >> 15) & 7
    return np.choose(op2, (ab, ab + c, ab - c, ab * c, c - ab))


def _verify_compiled(space, perm, basis, idx, coef, group, d, const_cols):
    """Certify bit-for-bit identity of compiled polynomials vs packed ASTs on Delta_{d,3}."""
    grid = _simplex_grid(d)
    padded = np.zeros((len(grid), 16), dtype=np.int64)
    # Assign canonical sorted columns into original variable positions via perm.
    padded[:, perm] = grid
    padded[:, d:] = const_cols
    factors = np.column_stack((grid, np.ones(len(grid), dtype=np.int64)))
    for row_f, row_pad in zip(factors, padded):
        mon = row_f[basis[:, 0]] * row_f[basis[:, 1]] * row_f[basis[:, 2]]
        poly_vals = (mon[idx] * coef).sum(axis=0)[group]
        ast_vals = _eval_packed_row(space.words, row_pad)
        if not np.array_equal(poly_vals, ast_vals):
            raise ArithmeticError('compiled polynomial and packed AST differ on Delta_{d,3}')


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
    idx_dtype = np.uint8 if len(basis) <= 255 else np.int16
    indices = np.zeros((width,len(classes)), dtype=idx_dtype)
    coefs = np.zeros((width,len(classes)), dtype=np.int8)
    for form,i in classes.items():
        for j,(index,c) in enumerate(form):
            if abs(c) > 8:
                raise ArithmeticError('integer bound exceeded')
            indices[j,i], coefs[j,i] = index,c
    if np.abs(coefs.astype(np.int16)).sum(axis=0).max()>8:
        raise ArithmeticError('integer bound exceeded')
    monomials = np.array([m+(len(names),)*(3-len(m)) for m in basis], dtype=np.uint8)
    arrays = monomials, indices, coefs, np.array(group,dtype=np.int32)
    for a in arrays:
        a.flags.writeable = False
    return arrays


class TransferMemory:
    """Reuse only grammar structure. Every example and target is evaluated afresh."""
    def __init__(self, limit=2**20, *, verify_each=True):
        if type(limit) is not int or not 1<=limit<=2**30:
            raise ValueError('invalid byte budget')
        if type(verify_each) is not bool:
            raise ValueError('invalid verify_each flag')
        self.limit=limit
        self.verify_each=verify_each
        self.bytes=0
        self._data=OrderedDict()

    def solve(self,problem,*,plan='numpy'):
        if len(set(problem.variable_names)) != len(problem.variable_names):
            raise ValueError('duplicate variable names')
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
        key_digest=hashlib.sha256(key_words.tobytes()).digest()
        key=(VERSION,d,key_digest)
        hit=key in self._data
        if not hit:
            basis,idx,coef,group=_compile(space,sorted(problem.variable_names))
            group=group.copy()
            group[:d]=group[perm]
            group.flags.writeable=False
            # Certify bit-for-bit identity on exact degree-<=3 lattice once at compile time.
            verify_group = group.copy()
            verify_group[:d] = verify_group[rank]
            _verify_compiled(space, perm, basis, idx, coef, verify_group, d, x[0, d:])
            arrays=basis,idx,coef,group
            size=sum(a.nbytes for a in arrays)+len(key_digest)
            if size>self.limit:
                receipt=search(problem,plan=plan,fuse=True).receipt
                return receipt,verify(problem,receipt),dict(route='cold')
            while self.bytes+size>self.limit:
                self.bytes-=self._data.popitem(last=False)[1][0]
            self._data[key]=size,arrays
            self.bytes+=size
        self._data.move_to_end(key)
        basis,idx,coef,classes=self._data[key][1]
        b0,b1,b2=basis[:,0],basis[:,1],basis[:,2]
        x_ord=x[:,perm]
        ones=np.ones((len(x),1),dtype=np.int64)
        factors=np.hstack((x_ord,ones))
        failed=np.zeros(coef.shape[1],dtype=np.uint16)
        active=np.arange(len(failed))
        # Lazy per-row monomial evaluation stops immediately when active empties.
        for step,(frow,goal) in enumerate(zip(factors,y),1):
            if not len(active):
                break
            row=frow[b0]*frow[b1]*frow[b2]
            result=(row[idx[:,active]]*coef[:,active]).sum(axis=0)
            bad=result!=goal
            failed[active[bad]]=step
            active=active[~bad]
        expected=failed[classes]
        expected[:d]=expected[rank]
        if self.verify_each:
            actual=first_failure(space.words,x,y,plan)
            if not np.array_equal(expected,actual):
                raise ArithmeticError('polynomial and packed AST results differ')
        counts=np.where(expected==0,len(y),expected).astype(np.int64)
        receipt=Receipt(digest,tuple(range(int(counts.max()))),
                        tuple((expected.astype(np.int64)-1).tolist()),int(counts.sum()),True)
        survivors=tuple(space.trees[i] for i in np.flatnonzero(expected==0))
        return receipt,survivors,dict(route='transfer' if hit else 'compile',
                                      classes=len(failed),trees=len(classes))
