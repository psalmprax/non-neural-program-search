"""Read the pinned, unmodified Zenodo figure archives in memory, without extraction."""

import csv
from hashlib import md5, sha256
from io import BytesIO, StringIO
from math import isfinite
from pathlib import Path
import re
from stat import S_ISLNK
from zipfile import BadZipFile, ZipFile


_MAIN = "SourceData_Fig3.zip"
_ED = "SourceData_ED_Fig3.zip"
# Exact lengths, published MD5 values and SHA-256 of the original ZIP bytes.
_ARCHIVES = {
    _MAIN: (54306, "a43da44625d37df89c1b8d7f4df493bb",
            "0400967ea15b517b6cd250de44280940e18acd705a1e8bbb0c5e60df91b6c35e"),
    _ED: (58337, "827380a2a9b886fae6ad204c9d9f8d31",
          "fb9a3c5099c95948a441e7e623b81a584c3a9f7fbdc9284fe4e6dbe27f0a6722"),
}
_MEMBERS = {
    _MAIN: {"Fig3a.csv", "Fig3b.csv", "Fig3c.csv", "Fig3c_inset.csv", "Fig3d.csv",
            *(f"Fig3d_inset_{t}mK.csv" for t in range(150, 351, 50))},
    _ED: {"ED_Fig3b_empty_coil.csv", "ED_Fig3c_Sample1.csv", "ED_Fig3c_Sample3_scaled.csv",
          *(f"ED_Fig3{panel}_Sample{i}.csv" for panel in "ab" for i in range(1, 4)),
          *(f"ED_Fig3d_{t}mK.csv" for t in range(150, 351, 50))},
}
_CHI = ("Temperature (mK)", "DC susceptibility (10^-3)", "DC susceptibility error bar (10^-3)")
_POWER = ("Temperature (mK)", "Power-index", "Power-index error bar")
_SERIES = {
    "sample1": (_MAIN, "Fig3c.csv", _CHI, 53),
    "sample3_scaled": (_ED, "ED_Fig3c_Sample3_scaled.csv", _CHI, 53),
    **{f"power{i}": (_ED, f"ED_Fig3a_Sample{i}.csv", _POWER, n)
       for i, n in enumerate((20, 19, 17), 1)},
}


def provenance() -> dict:
    """Describe the pinned source and the interpretation of returned triples."""
    return {
        "publication": {"authors": "Takahashi et al.", "journal": "Nature Physics", "year": 2026,
                        "title": "Spinon mediation of witness spin dynamics in herbertsmithite",
                        "doi": "10.1038/s41567-026-03303-6"},
        "record": 15114443, "version": "v1", "dataset_doi": "10.5281/zenodo.15114443",
        "archives": {name: dict(bytes=size, md5=m, sha256=s,
                               url=f"https://zenodo.org/records/15114443/files/{name}")
                     for name, (size, m, s) in _ARCHIVES.items()},
        "series": {key: dict(archive=name, member=path, columns=list(header), rows=n)
                   for key, (name, path, header, n) in _SERIES.items()},
        "units": {"temperature": "mK", "susceptibility": "10^-3", "power_index": "dimensionless"},
        "uncertainty": "Reported error bars in the same units as each observable.",
        "normalization": "The authors scaled Sample 3 susceptibility for comparison to Sample 1. "
                         "Its absolute normalization is not independent.",
        "overlap": "Main and Extended Data 3c Sample 1 are identical. Power 1 uses only the "
                   "20 Extended Data 3a rows also present in main 3a. Each row is counted once.",
    }


def _read(directory, name):
    size, published, pinned = _ARCHIVES[name]
    path = directory / name
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"expected regular file {name}")
    with path.open("rb") as stream:
        raw = stream.read(size + 1)
    if (len(raw) != size or sha256(raw).hexdigest() != pinned
            or md5(raw, usedforsecurity=False).hexdigest() != published):
        raise ValueError(f"archive checksum mismatch for {name}")

    wanted = {member for archive, member, _, _ in _SERIES.values() if archive == name}
    wanted.add("Fig3a.csv" if name == _MAIN else "ED_Fig3c_Sample1.csv")
    try:
        with ZipFile(BytesIO(raw)) as archive:
            entries = archive.infolist()
            if (len(entries) != len(_MEMBERS[name])
                    or {e.filename for e in entries} != _MEMBERS[name]
                    or any(e.orig_filename != e.filename or S_ISLNK(e.external_attr >> 16)
                           or e.flag_bits & 1 or not 0 < e.file_size <= 32768 for e in entries)):
                raise ValueError(f"unexpected archive contents in {name}")
            return {member: archive.read(member) for member in wanted}
    except BadZipFile as exc:
        raise ValueError(f"invalid ZIP file {name}") from exc


def _parse(raw, header, count):
    try:
        reader = csv.reader(StringIO(raw.decode("ascii")), strict=True)
        if tuple(next(reader, ())) != header:
            raise ValueError("unexpected CSV columns or units")
        data = []
        for row in reader:
            if len(row) != 3 or any(not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?", v)
                                    for v in row):
                raise ValueError("invalid numeric observation")
            point = tuple(map(float, row))
            if not all(isfinite(x) and x > 0 for x in point):
                raise ValueError("expected finite positive temperature, value and error bar")
            if data and point[0] <= data[-1][0]:
                raise ValueError("temperatures must be strictly increasing")
            data.append(point)
    except csv.Error as exc:
        raise ValueError("invalid witness CSV") from exc
    if len(data) != count:
        raise ValueError("unexpected observation count")
    return tuple(data)


def load(directory) -> dict:
    """Return original temperature, observable and uncertainty triples in source order."""
    files = {name: _read(Path(directory), name) for name in (_MAIN, _ED)}
    if files[_MAIN]["Fig3c.csv"] != files[_ED]["ED_Fig3c_Sample1.csv"]:
        raise ValueError("inconsistent duplicate Sample 1 susceptibility")
    rows = {key: _parse(files[name][member], header, count)
            for key, (name, member, header, count) in _SERIES.items()}
    main_power = _parse(files[_MAIN]["Fig3a.csv"], _POWER, 26)
    if main_power[-len(rows["power1"]):] != rows["power1"]:
        raise ValueError("inconsistent duplicate Sample 1 power indices")
    return rows
