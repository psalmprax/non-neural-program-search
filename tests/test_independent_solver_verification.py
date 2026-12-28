"""Research verification regression; solvers are optional outside audit runs."""
import random
import pytest
from scientia_x.independent_bv_verify import (OP_NAMES,validate,parse_text,integer_eval,check_equivalence)
from scientia_x.independent_phase_verify import exact_table,check,validate as phase_validate


@pytest.mark.parametrize('bad',[[[True,[0]]],[[34,[0]]],[[2,[1]]],[[2,[False]]],[[2,[0,0]]],[[25,[0]]],[[25,[0,-1]]],[[2,0]]])
def test_bad_b64_rejected(bad):
    with pytest.raises(ValueError):validate(bad,1)


@pytest.mark.parametrize('bad',['t0 = INC(x1)','t0 = INC(t0)','t1 = INC(x0)','t0 = INC(x00)','t0 = eval(x0)','t0 = INC(x0); t0 = DEC(t0)'])
def test_noncanonical_text_rejected(bad):
    with pytest.raises(ValueError):parse_text(bad,1)


def test_machine_semantics_boundary():
    mask=(1<<64)-1
    assert integer_eval([(2,[0])],[mask])==0
    assert integer_eval([(6,[0])],[1<<63])==(3<<62)
    assert integer_eval([(5,[0])],[1<<63])==1<<62
    assert integer_eval([(28,[0,1])],[1,65])==2
    assert integer_eval([(29,[0,1])],[mask,64])==mask
    assert integer_eval([(30,[0,1])],[1<<63,127])==mask
    assert integer_eval([(31,[0,1])],[1<<63,0])==0
    assert integer_eval([(32,[0,1])],[1<<63,0])==1


@pytest.mark.parametrize('backend',['bitwuzla','cvc5'])
def test_separate_solver_encoding(backend):
    pytest.importorskip(backend)
    # A nontrivial equality in the declared word ABI, not sampled agreement.
    a=parse_text('t0 = NEG(x0); t1 = ADD(t0, x1)',2)
    b=parse_text('t0 = SUB(x1, x0)',2)
    assert check_equivalence(a,b,2,backend)['status']=='unsat'
    # x&1 agrees with x on 0,1, but not every 64-bit input.
    r=check_equivalence([],[(15,[0])],1,backend)
    assert r['status']=='sat' and integer_eval([],r['counterexample'])!=integer_eval([(15,[0])],r['counterexample'])


@pytest.mark.parametrize('backend',['bitwuzla','cvc5'])
def test_diagonal_circuit_keeps_global_and_basis(backend):
    pytest.importorskip(backend)
    table=[(3+(x.bit_count()&1))%8 for x in range(4)]
    gates=[('CX',0,1),('P8',1,1),('CX',0,1)]
    assert exact_table(2,table,gates,3)['status']=='equal'
    assert check(2,table,gates,3,backend)['status']=='unsat'
    assert check(2,table,gates,4,backend)['status']=='sat'
    assert check(2,table,gates[:-1],3,backend)['status']=='sat'


@pytest.mark.parametrize('bad',[[('H',0)], [('CX',0,0)], [('CCZ',0,1,2)], [('P8',0,8)], [('P8',True,1)]])
def test_phase_refuses_unsupported_gates(bad):
    with pytest.raises(ValueError):phase_validate(2,[0]*4,bad,0)


def test_independent_integer_matches_native_abi():
    import xe
    import voc_b64 as declared
    rng=random.Random(741862)
    native=xe.Engine(declared)
    values=[0,1,2,63,64,65,127,128,(1<<63)-1,1<<63,(1<<63)+1,(1<<64)-1,(1<<64)-2,0x5555555555555555,0xAAAAAAAAAAAAAAAA]
    values += [rng.getrandbits(64) for _ in range(17)]
    mask=(1<<64)-1
    for opcode in range(34):
        n=1 if opcode<=20 else 2
        program=((opcode,tuple(range(n))),)
        for i,x in enumerate(values):
            args=[x] if n==1 else [x,values[(i*7+3)%len(values)]]
            native_args=[a-(1<<64) if a>>63 else a for a in args]
            assert integer_eval(program,args)==(native.apply(opcode,native_args)&mask)


def test_common_subexpression_abstraction_substitution_roundtrip(monkeypatch):
    from pathlib import Path
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]/'scripts'))
    from replay_independent_bv_cutpoints import abstract_pair
    # Correlated MUL01/SHR16 subexpressions become independent free words.
    a=parse_text('t0 = SHR16(x0); t1 = MUL01(x1); t2 = SUB(t0, t1); t3 = DEC(t2); t4 = SUB(t3, x0); t5 = DEC(t4)',2)
    b=parse_text('t0 = SHR16(x0); t1 = MUL01(x1); t2 = INC(t1); t3 = SUB(t0, x0); t4 = NOT(t2); t5 = ADD(t4, t3)',2)
    count,l,r,cut=abstract_pair(a,b,2)
    assert count==4 and len(cut)==2
    def eval_tree(e,xs):
        if e[0]=='input':return xs[e[1]]
        values=[eval_tree(t,xs) for t in e[2]]
        return integer_eval(((e[1],tuple(range(len(values)))),),values)
    rng=random.Random(137)
    for _ in range(64):
        xs=[rng.getrandbits(64),rng.getrandbits(64)]
        lifted=xs+[eval_tree(c,xs) for c in cut]
        assert integer_eval(a,xs)==integer_eval(l,lifted)
        assert integer_eval(b,xs)==integer_eval(r,lifted)
    pytest.importorskip('bitwuzla')
    assert check_equivalence(l,r,count,'bitwuzla')['status']=='unsat'
