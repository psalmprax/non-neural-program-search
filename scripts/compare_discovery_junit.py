"""Compare exact testcase identities across disjoint JUnit reports.

Durations are recorded testcase wall times, not controlled causal estimates.
"""
import argparse
from collections import defaultdict
import json
from math import isfinite
from pathlib import Path
import xml.etree.ElementTree as ET


def load(paths):
    cases = {}
    for path in paths:
        root = ET.parse(path).getroot()
        rows = root.findall('.//testcase')
        if root.tag not in ('testsuite', 'testsuites') or not rows:
            raise ValueError(f'empty or invalid JUnit report: {path}')
        if any(int(s.get(k, 0)) for s in root.iter()
               if s.tag in ('testsuite', 'testsuites') for k in ('failures', 'errors')):
            raise ValueError(f'failed JUnit report: {path}')
        for row in rows:
            key = row.get('classname'), row.get('name')
            duration = float(row.get('time', 'nan'))
            if (not all(key) or key in cases or not isfinite(duration) or duration < 0
                    or row.find('failure') is not None or row.find('error') is not None):
                raise ValueError(f'invalid, duplicate or failed testcase: {key}')
            cases[key] = (duration, row.find('skipped') is not None)
    if not cases:
        raise ValueError('no testcases')
    return cases


def compare(before, after):
    a, b = load(before), load(after)
    common = sorted(a.keys() & b.keys())
    changed = [key for key in common if a[key][1] != b[key][1]]
    if changed:
        raise ValueError(f'changed skip status: {changed}')
    if not common:
        raise ValueError('no matching testcases')
    grouped = defaultdict(lambda: [0.0, 0.0, 0])
    for key in common:
        g = grouped[key[0]]
        g[0] += a[key][0]
        g[1] += b[key][0]
        g[2] += 1
    modules = [dict(module=k, before_s=v[0], after_s=v[1], count=v[2],
                    delta_s=v[1]-v[0]) for k, v in grouped.items()]
    modules.sort(key=lambda r: (-r['delta_s'], r['module']))
    old = sum(a[k][0] for k in common)
    new = sum(b[k][0] for k in common)
    return dict(schema=1, matched=len(common), before_s=old, after_s=new,
                delta_s=new-old, before_only=sorted(a.keys()-b.keys()),
                after_only=sorted(b.keys()-a.keys()), modules=modules,
                limitations='Historical testcase wall times; not a controlled worker benchmark.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--before', required=True, action='append', type=Path)
    parser.add_argument('--after', required=True, action='append', type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(args.before, args.after), indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
