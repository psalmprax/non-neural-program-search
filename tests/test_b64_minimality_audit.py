"""Independent checks of the exhaustive audit's finite search coverage."""
from pathlib import Path
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from audit_b64_minimality import (artifacts, ROOT, unique_pairs, programs,
                                  signature, witnesses, check_pair)


def test_frozen_occurrence_and_pair_accounting():
    groups, accounting=unique_pairs(artifacts(ROOT)[0])
    assert accounting == {'accepted_occurrences':280,'identical_occurrences':66,
                          'nonidentical_occurrences':214,
                          'distinct_ordered_nonidentical_pairs':148,
                          'distinct_unordered_nonidentical_pairs':148,
                          'repeated_nonidentical_occurrences':66}
    assert sum(map(len,groups.values())) == 214
    assert sum(n<=2 and len(b)<=3 for n,a,b in groups) == 92


@pytest.mark.parametrize('nin',[1,2])
def test_all_short_programs_counted_and_no_duplicate_syntax(nin):
    # Full ordered operand choices, including repeated operands and dead lines.
    a=21*nin+13*nin*nin
    b=21*(nin+1)+13*(nin+1)**2
    for length,expected in [(0,1),(1,a),(2,a*b)]:
        rows=list(programs(nin,length))
        assert len(rows)==len(set(rows))==expected
    assert ((26,(0,0)),) in programs(nin,1)
    assert ((0,(0,)),(1,(nin,))) in programs(nin,2)


def test_signature_controls():
    v=witnesses(1)
    assert signature((),v)==signature(((2,(0,)),(3,(1,))),v)
    assert signature((),v)!=signature(((0,(0,)),),v)
    for module in ('bitwuzla','cvc5'):
        pytest.importorskip(module)
    assert set(check_pair((),((2,(0,)),(3,(1,))),1,3000).values())=={'unsat'}
    assert set(check_pair((),((0,(0,)),),1,3000).values())=={'sat'}
