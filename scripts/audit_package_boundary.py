"""ENG-01/02: compare static source dependencies with both actual wheel inventories."""
import argparse
import json
from pathlib import Path
from static_components import components


# Exact source/target pair, not a module-wide exception. The archive preflight
# and installed refusal are separately exercised by test_archive_boundary.
ARCHIVE_ONLY = {('src/nnps/regress.py', 'src/run18.py')}


def wheel_sources(members):
    """Map wheel-root and wheel-spread Python files to install-relative paths."""
    paths = set()
    for member in members:
        if not member.endswith('.py'):
            continue
        parts = member.split('/')
        if any(p in ('', '.', '..') for p in parts) or '\\' in member:
            raise ValueError(f'noncanonical Python wheel member: {member!r}')
        if len(parts) > 1 and parts[0].endswith('.dist-info'):
            continue
        if len(parts) > 1 and parts[0].endswith('.data'):
            if parts[1] not in ('purelib', 'platlib'):
                continue
            if len(parts) < 3:
                raise ValueError(f'missing spread Python member path: {member!r}')
            parts = parts[2:]
        path = 'src/' + '/'.join(parts)
        if path in paths:
            raise ValueError(f'duplicate installed Python path: {path}')
        paths.add(path)
    return paths


def audit(inventory, direct, derived):
    revision = inventory['revision']
    if not revision or any(p.get('revision') != revision for p in (direct, derived)):
        raise ValueError('inventory and both probe revisions must match')
    if inventory.get('tracked_dirty') or inventory.get('errors'):
        raise ValueError('clean and parseable source inventory required')
    if direct.get('wheel_source') != 'checkout' or derived.get('wheel_source') != 'sdist':
        raise ValueError('checkout and source-derived probes required')
    if any(p.get('builds', {}).get(k, {}).get('status') != 'PASS'
           for p in (direct, derived) for k in ('wheel', 'sdist')):
        raise ValueError('successful distribution builds required')
    if any(p.get('install', {}).get('status') != 'PASS' for p in (direct, derived)):
        raise ValueError('successful installations required')
    if derived.get('sdist_roundtrip', {}).get('status') != 'PASS':
        raise ValueError('successful sdist round trip required')
    wheels = [v for k, v in direct['artifacts'].items() if k.endswith('.whl')]
    if len(wheels) != 1 or not derived.get('sdist_wheel_members'):
        raise ValueError('exactly one checkout wheel and derived wheel inventory required')
    direct_paths = wheel_sources(wheels[0])
    derived_paths = wheel_sources(derived['sdist_wheel_members'])
    if not direct_paths or not derived_paths:
        raise ValueError('nonempty Python source inventories required')
    tracked = {f['path'] for f in inventory['files']}
    source = {p for p in tracked if p.startswith('src/')}
    config = inventory.get('packaging', {})
    if (config.get('package-dir') != {'': 'src'} or
            not isinstance(config.get('packages'), list) or
            not isinstance(config.get('py-modules'), list)):
        raise ValueError('unsupported packaging layout: explicit src packages/modules required')
    declared = {'src/' + m.replace('.', '/') + '.py' for m in config['py-modules']}
    package_dirs = {'src/' + p.replace('.', '/') for p in config['packages']}
    declared |= {p for p in source if p.rsplit('/', 1)[0] in package_dirs}
    edges = {tuple(e) for e in inventory['local_edges']}
    packaged = direct_paths & derived_paths & source
    omitted = {(a, b) for a, b in edges if a in packaged and b in tracked - packaged}
    # Keep reviewed omissions visible, and do not infer runtime reachability.
    return dict(schema=1, revision=revision, packaged_python_sources=len(packaged),
                checkout_only=sorted(direct_paths - derived_paths),
                derived_only=sorted(derived_paths - direct_paths),
                unmapped_wheel_sources=sorted((direct_paths | derived_paths) - source),
                declared_missing=sorted(declared - packaged),
                archive_only_edges=sorted(omitted & ARCHIVE_ONLY),
                unreviewed_omitted_edges=sorted(omitted - ARCHIVE_ONLY),
                packaged_static_cycles=components(packaged, edges),
                source_static_cycles=components(source, edges),
                limitations='Static prefix-resolved imports; not dynamic reachability or proof of runtime closure.')


def gate(report, *, require_acyclic=False):
    return (not require_acyclic or not report['packaged_static_cycles']) and not any(report[k] for k in ('checkout_only', 'derived_only',
                                       'unmapped_wheel_sources', 'declared_missing', 'unreviewed_omitted_edges'))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('inventory', 'direct', 'derived', 'output'):
        p.add_argument('--' + name, type=Path, required=True)
    p.add_argument('--require-reviewed', action='store_true')
    p.add_argument('--require-acyclic', action='store_true',
                   help='reject nontrivial packaged static cycles')
    args = p.parse_args()
    report = audit(*(json.loads(path.read_text()) for path in (args.inventory, args.direct, args.derived)))
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
    print(json.dumps(report, sort_keys=True))
    return int((args.require_reviewed and not gate(report)) or
               (args.require_acyclic and bool(report['packaged_static_cycles'])))


if __name__ == '__main__':
    raise SystemExit(main())
