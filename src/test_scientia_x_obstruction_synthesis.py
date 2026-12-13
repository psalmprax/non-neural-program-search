from itertools import product
import pytest
from scientia_x.obstruction_synthesis import assess, extract, predict


def rows(axes, fn):
    return [(*x, fn(*x)) for x in product(*axes)]


@pytest.mark.parametrize("fn", [
    lambda x,y: 2*x*y+3*x-5*y+7,
    lambda x,y: x*x*y*y+2*x*y-4,
    lambda x,y: (x-3)*(y+2)**3,
])
def test_exact_interaction(fn):
    training = rows([range(3,7),range(-2,2)],fn)
    held = rows([range(7,9),range(2,4)],fn)
    result = assess(training,held)
    assert result["status"] == "VALIDATED_INTERACTION"
    assert result["exact_error"] == "0"
    assert result["holdout_evaluations"] == 1
    assert predict(result["model"],(9,-3)) == fn(9,-3)


def test_three_way_interaction():
    fn = lambda x,y,z: x*y*z+2*x*x*z
    training = rows([range(3)]*3,fn)
    held = rows([range(3,5),range(3,5),range(3,4)],fn)
    result = assess(training,held)
    assert result["status"] == "VALIDATED_INTERACTION"
    assert any(all(i) for i,c in result["model"]["obstructions"])


def test_additive_and_shift_controls():
    fn = lambda x,y: x*x+2*y
    train = rows([range(3)]*2,fn)
    held = rows([range(3,5)]*2,fn)
    assert assess(train,held)["status"] == "UNRESOLVED"
    fn = lambda x,y: x*y
    train = rows([range(3)]*2,fn)
    held = rows([range(3,5)]*2,fn)
    good = assess(train,held)
    bad = assess(train,[(*r[:-1],r[-1]+1) for r in held])
    assert good["model"] == bad["model"]
    assert good["status"] == "VALIDATED_INTERACTION"
    assert bad["status"] == "UNRESOLVED"


def test_invalid_grids_and_holdouts():
    train = rows([range(3)]*2,lambda x,y:x*y)
    for invalid in (train[:-1],train+[train[0]],[(0,0,1),(2,0,2),(0,1,3),(2,1,4)]):
        with pytest.raises(ValueError):
            extract(invalid)
    with pytest.raises(ValueError):
        assess(train,train)
    with pytest.raises(ValueError):
        predict(extract(train),(129,0))
    assert extract(train) == extract(train[::-1])
