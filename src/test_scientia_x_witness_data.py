from hashlib import md5, sha256
import json
from pathlib import Path
from zipfile import ZipFile

import pytest

from scientia_x import witness_data as data


SOURCE = Path(__file__).resolve().parents[1] / "data" / "rdte_iv"


def test_original_archives_have_five_disjoint_series_with_preserved_units():
    rows = data.load(SOURCE)
    metadata = data.provenance()
    assert json.loads(json.dumps(metadata)) == metadata
    assert metadata["record"] == 15114443 and "scaled" in metadata["normalization"]
    assert {k: len(v) for k, v in rows.items()} == {
        "sample1": 53, "sample3_scaled": 53, "power1": 20, "power2": 19, "power3": 17,
    }
    assert rows["sample1"][0] == (19.974934801762114, 13.097399053300398, 0.0038366503752181287)
    assert rows["sample3_scaled"][0][1] == 13.422955843952769
    assert rows["power1"][0] == (140.0, 0.9265072431114921, 0.004969835442260533)
    assert rows["power2"][-1][1] == 0.5956883671326701
    assert rows["power3"][-1][1] == 0.41520855716743615
    for key, series in rows.items():
        assert metadata["series"][key]["rows"] == len(series)
        assert isinstance(series, tuple) and all(isinstance(row, tuple) for row in series)
        assert all(type(v) is float for row in series for v in row)
        assert all(a[0] < b[0] for a, b in zip(series, series[1:]))
    metadata["archives"].clear()
    assert len(data.provenance()["archives"]) == 2


def test_reject_missing_symlink_changed_and_oversized_archives(tmp_path):
    path = tmp_path / data._MAIN
    with pytest.raises(ValueError, match="regular"):
        data.load(tmp_path)
    path.symlink_to(SOURCE / data._MAIN)
    with pytest.raises(ValueError, match="regular"):
        data.load(tmp_path)
    path.unlink()
    raw = (SOURCE / data._MAIN).read_bytes()
    for changed in (raw[:-1], raw + bytes(1), bytes(1) + raw[1:]):
        path.write_bytes(changed)
        with pytest.raises(ValueError, match="checksum"):
            data.load(tmp_path)


@pytest.mark.parametrize("index", [1, 2])
def test_both_pins_required(index, monkeypatch):
    metadata = list(data._ARCHIVES[data._ED])
    metadata[index] = "0"*len(metadata[index])
    monkeypatch.setitem(data._ARCHIVES, data._ED, tuple(metadata))
    with pytest.raises(ValueError, match="checksum"):
        data.load(SOURCE)


@pytest.mark.parametrize("attack,reason", [
    ("path", "archive contents"), ("extra", "archive contents"), ("duplicate", "archive contents"),
    ("sample1", "duplicate Sample 1 susceptibility"), ("power1", "duplicate Sample 1 power"),
])
def test_inner_checks_survive_repinning(tmp_path, monkeypatch, attack, reason):
    # Re-pin only the fixture so semantic and member checks run independently.
    (tmp_path / data._MAIN).write_bytes((SOURCE / data._MAIN).read_bytes())
    changed = tmp_path / data._ED
    with ZipFile(SOURCE / data._ED) as source, ZipFile(changed, "w") as out:
        for name in source.namelist():
            content = source.read(name)
            if name == "ED_Fig3c_Sample1.csv" and attack == "sample1":
                content = content.replace(b"13.097", b"13.098")
            if name == "ED_Fig3a_Sample1.csv" and attack == "power1":
                content = content.replace(b"0.926", b"0.927")
            if attack == "path" and name == "ED_Fig3b_empty_coil.csv":
                name = "../" + name
            out.writestr(name, content)
        if attack == "extra":
            out.writestr("extra.csv", b"unused")
        if attack == "duplicate":
            with pytest.warns(UserWarning, match="Duplicate"):
                out.writestr("ED_Fig3a_Sample1.csv", b"ambiguous")
    raw = changed.read_bytes()
    monkeypatch.setitem(data._ARCHIVES, data._ED,
                        (len(raw), md5(raw, usedforsecurity=False).hexdigest(), sha256(raw).hexdigest()))
    with pytest.raises(ValueError, match=reason):
        data.load(tmp_path)


@pytest.mark.parametrize("bad_row", [
    "1,3,0.1", "0.5,3,0.1", "2,3,0", "2,3,-1", "2,NaN,0.1",
    "2,3,1e309", "2,0,1e-2", "inf,3,1", "2,3", "2,3,1,2", "2,,0.1", "",
])
def test_order_finite_values_and_positive_uncertainty(bad_row):
    raw = (",".join(data._POWER) + "\n1,2,0.1\n" + bad_row + "\n").encode()
    with pytest.raises(ValueError):
        data._parse(raw, data._POWER, 2)


def test_reject_different_units_and_truncation():
    raw = (",".join(data._CHI) + "\n1,2,0.1\n").encode()
    with pytest.raises(ValueError, match="units"):
        data._parse(raw.replace(b"mK", b"K"), data._CHI, 1)
    with pytest.raises(ValueError, match="count"):
        data._parse(raw, data._CHI, 2)
