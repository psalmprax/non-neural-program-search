"""Isolate the historical process-global benchmark switch in child interpreters."""
from pathlib import Path
import subprocess
import sys

SRC = Path(__file__).resolve().parent


def check(code):
    subprocess.run([sys.executable, '-c', code], cwd=SRC, check=True, timeout=60)


def test_isolated_vocabulary_import():
    check('''import sys
import deepcoder as dc
import deepcoder_benchmark as b
assert not b.BENCH
original = (dc.FUNCS[dc.NAMES.index('TAKE')], dc.FUNCS[dc.NAMES.index('DROP')], dc.CAP)
import voc_dc as v
assert not {'run24', 'run20', 'run23', 'engine3'}.intersection(sys.modules)
assert b.BENCH and v.DOM_SETUP == (50, 1)
assert v.FUNCS is dc.FUNCS and v.NAMES is dc.NAMES
for name, args, expected in (
    ('TAKE', [-1, [1, 2, 3]], [1, 2]),
    ('DROP', [-2, [1, 2, 3]], [2, 3]),
    ('ACCESS', [-1, [1, 2]], None),
    ('MAP(*4)', [[12]], [48]),
    ('MAP(*4)', [[13]], None),
):
    assert v.apply(v.NAMES.index(name), args) == expected
b.bench()
b.unbench()
assert not b.BENCH
assert (dc.FUNCS[dc.NAMES.index('TAKE')], dc.FUNCS[dc.NAMES.index('DROP')], dc.CAP) == original
b.unbench()
assert dc.CAP == original[2]
''')


def test_seeded_sampling_and_state():
    check('''import random
import deepcoder as dc
import deepcoder_benchmark as b
import voc_dc as v
# Independent expression of the documented historical draw order.
def reference(rng, sig, spec):
    result = []
    for t in sig:
        if t != dc.L_:
            result.append(rng.randint(*spec['ival']))
            continue
        if spec.get('ranges'):
            r = rng.choice(spec['ranges'])
            bounds = (-r, r)
        else:
            bounds = spec['val']
        size = rng.randint(*spec['llen'])
        result.append([rng.randint(*bounds) for _ in range(size)])
    return result
for spec in b.SPECS.values():
    a, z = random.Random(17024), random.Random(17024)
    for i in range(500):
        sig = dc.SIGS[i % len(dc.SIGS)][0]
        assert b.sample_inputs(a, sig, spec) == reference(z, sig, spec)
    assert a.getstate() == z.getstate()
a, z = random.Random(9), random.Random(9)
for i in range(500):
    sig = dc.SIGS[i % len(dc.SIGS)][0]
    assert v.sample_inputs(a, sig) == reference(z, sig, b.SPECS['bench'])
assert a.getstate() == z.getstate()
''')


def test_study_compatibility_both_import_orders():
    for first in ('run24', 'voc_dc'):
        check(f'''import importlib
import deepcoder as dc
original = (dc.FUNCS[dc.NAMES.index('TAKE')], dc.FUNCS[dc.NAMES.index('DROP')], dc.CAP)
importlib.import_module({first!r})
import run24 as study
import deepcoder_benchmark as b
import voc_dc
assert study.BENCH is b.BENCH is True
assert study.SPECS is b.SPECS and study.RANGES is b.RANGES
assert study.sample_inputs is b.sample_inputs
assert study._ORIG is b._ORIG
study.unbench()
assert study.BENCH is b.BENCH is False
assert (dc.FUNCS[dc.NAMES.index('TAKE')], dc.FUNCS[dc.NAMES.index('DROP')], dc.CAP) == original
study.bench()
assert study.BENCH is b.BENCH is True and dc.CAP == 50
b.unbench()
assert study.BENCH is False and dc.CAP == original[2]
''')
