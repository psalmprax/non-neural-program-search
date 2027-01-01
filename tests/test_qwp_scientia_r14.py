import random
import pytest
from scientia_x.qwp_linear_processor import compile_rows,run,columns

def test_compiled_processor():
    rng=random.Random(44)
    for n in (1,5,50):
        rows=[rng.getrandbits(n) for _ in range(12)]
        p=compile_rows(n,rows,100);assert len(p["ops"])<=p["naive"]
        for _ in range(64):
            w=rng.getrandbits(n);assert run(p,w)==sum(((w&r).bit_count()%2)<<j for j,r in enumerate(rows))
        assert list(columns(rows,n))==[run(p,1<<i) for i in range(n)]
    with pytest.raises(ValueError):compile_rows(2,[4])


def test_shared_and_total_temporary_budgets_are_distinct():
    # Legacy zero shared budget permits output folds and remains replayable.
    p=compile_rows(8,[255],max_temporaries=0)
    assert len(p["ops"])==7
    assert run(p,255)==0 and run(p,127)==1
    with pytest.raises(ValueError,match="total temporary budget exceeded"):
        compile_rows(8,[255],max_temporaries=0,max_total_temporaries=6)
    assert compile_rows(8,[255],max_temporaries=0,max_total_temporaries=7)==p
    # Shared reuse fits two identical outputs in seven registers rather than
    # fourteen; folds, shared expressions and output aliases all count exactly.
    q=compile_rows(8,[255,255],max_total_temporaries=7)
    assert len(q["ops"])==7 and q["naive"]==14
    for w in range(256):
        assert run(q,w)==3*(w.bit_count()%2)
    with pytest.raises(ValueError,match="total temporary budget exceeded"):
        compile_rows(8,[255,255],max_total_temporaries=6)
    trivial=compile_rows(8,[0,1,128],max_total_temporaries=0)
    assert trivial["ops"]==[] and run(trivial,129)==6
    for bad in (-1,True,1.5):
        with pytest.raises(ValueError,match="total temporary budget"):
            compile_rows(8,[1],max_total_temporaries=bad)
