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
