"""ENG-01: deterministic static inventory of tracked Python source, no imports executed."""
import argparse
import ast
import json
from pathlib import Path, PurePosixPath
import subprocess
import tokenize
import tomllib


def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args])


def category(path):
    p = PurePosixPath(path)
    if p.name.startswith('test_') or p.name.endswith('_test.py') or 'tests' in p.parts:
        return 'test'
    if p.parts[0] == 'scripts' or p.name.startswith('run') or p.name.startswith('study'):
        return 'study_candidate'
    return 'library_candidate'


def module_name(path):
    p = PurePosixPath(path).with_suffix('')
    parts = p.parts[1:] if p.parts[0] == 'src' else p.parts
    if parts[-1] == '__init__':
        parts = parts[:-1]
    return '.'.join(parts)


class Decisions(ast.NodeVisitor):
    """Local decision count; excludes nested definitions and lambda bodies."""
    def __init__(self):
        self.count = 0

    def visit_FunctionDef(self, node): pass
    visit_AsyncFunctionDef = visit_FunctionDef
    visit_ClassDef = visit_FunctionDef
    visit_Lambda = visit_FunctionDef

    def generic_visit(self, node):
        if isinstance(node, (ast.If, ast.IfExp, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.Assert)):
            self.count += 1
        elif isinstance(node, ast.BoolOp):
            self.count += len(node.values) - 1
        elif isinstance(node, ast.comprehension):
            self.count += 1 + len(node.ifs)
        elif isinstance(node, ast.Match):
            self.count += max(0, len(node.cases) - 1) + sum(c.guard is not None for c in node.cases)
        super().generic_visit(node)


def inspect_file(path, source):
    tree = ast.parse(source, filename=path)
    functions, imports = [], []
    package = module_name(path).split('.')
    if not path.endswith('/__init__.py'):
        package = package[:-1]

    class Visitor(ast.NodeVisitor):
        def __init__(self):
            self.scope = []

        def visit_ClassDef(self, node):
            self.scope.append(node.name)
            self.generic_visit(node)
            self.scope.pop()

        def visit_FunctionDef(self, node):
            d = Decisions()
            for stmt in node.body:
                d.visit(stmt)
            a = node.args
            args = a.posonlyargs + a.args + a.kwonlyargs + [x for x in (a.vararg, a.kwarg) if x is not None]
            # Count declared parameters literally; no heuristic self/cls exclusion.
            functions.append(dict(name='.'.join(self.scope+[node.name]), line=node.lineno,
                                  lines=node.end_lineno-node.lineno+1, decisions=d.count,
                                  parameters=len(args), annotated_parameters=sum(x.annotation is not None for x in args),
                                  return_annotated=node.returns is not None,
                                  public_candidate=not any(s.startswith('_') for s in self.scope+[node.name])))
            self.scope.append(node.name)
            self.generic_visit(node)
            self.scope.pop()

        visit_AsyncFunctionDef = visit_FunctionDef

        def visit_Import(self, node):
            imports.extend(dict(line=node.lineno, target=a.name, scope='.'.join(self.scope)) for a in node.names)

        def visit_ImportFrom(self, node):
            if node.level and node.level > len(package):
                imports.append(dict(line=node.lineno, target=None, scope='.'.join(self.scope)))
                return
            base = package[:len(package)-node.level+1] if node.level else []
            if node.module:
                base += node.module.split('.')
            for a in node.names:
                imports.append(dict(line=node.lineno, target='.'.join(base+[a.name]), scope='.'.join(self.scope)))

    Visitor().visit(tree)
    return dict(path=path, category=category(path), physical_lines=len(source.splitlines()), functions=functions, imports=imports)


def inventory(root):
    root = Path(root).resolve()
    revision = git(root, 'rev-parse', 'HEAD').decode().strip()
    dirty = bool(git(root, 'status', '--porcelain', '--untracked-files=no'))
    paths = sorted(p for p in git(root, 'ls-files', '-z').decode().split('\0') if p)
    files, errors = [], []
    for path in paths:
        if not path.endswith('.py') or not path.startswith(('src/', 'scripts/', 'tests/')):
            continue
        try:
            with tokenize.open(root/path) as f:
                files.append(inspect_file(path, f.read()))
        except (OSError, SyntaxError, UnicodeError) as exc:
            errors.append(dict(path=path, error=type(exc).__name__, detail=str(exc)))
    modules = {}
    for f in files:
        modules.setdefault(module_name(f['path']), []).append(f['path'])
    by_path = {f['path']: f for f in files}
    edges, suspicious = set(), []
    for f in files:
        for imp in f['imports']:
            parts = (imp['target'] or '').split('.')
            while parts and '.'.join(parts) not in modules:
                parts.pop()
            for target in modules.get('.'.join(parts), []):
                if target != f['path']:
                    edges.add((f['path'], target))
                    if f['category']=='library_candidate' and by_path[target]['category']!='library_candidate':
                        suspicious.append(dict(source=f['path'], target=target, line=imp['line']))
    funcs = [(f['path'], g) for f in files for g in f['functions']]
    public = [g for f,g in funcs if by_path[f]['category']=='library_candidate' and g['public_candidate']]
    config = tomllib.loads((root/'pyproject.toml').read_text()) if 'pyproject.toml' in paths else {}
    packaging = config.get('tool', {}).get('setuptools', {})
    return dict(schema=1, revision=revision, tracked_dirty=dirty,
                definitions=dict(decisions='AST local if/loop/except/assert/boolean/comprehension/match branches; not McCabe',
                                 categories='filename/path heuristics; not verified production API classification',
                                 imports='static longest module-prefix match; dynamic/conditional imports and symbol resolution not resolved',
                                 function_span='def to end inclusive; excludes decorators',
                                 annotations='literal parameters and return annotation; not type correctness'),
                counts=dict(files=len(files), parse_errors=len(errors), functions=len(funcs),
                            over_100_lines=sum(g['lines']>100 for _,g in funcs),
                            decisions_over_20=sum(g['decisions']>20 for _,g in funcs),
                            public_candidates=len(public),
                            public_fully_annotated=sum(g['return_annotated'] and g['parameters']==g['annotated_parameters'] for g in public),
                            categories={c:sum(f['category']==c for f in files) for c in ('test','study_candidate','library_candidate')}),
                module_collisions={m:p for m,p in modules.items() if len(p)>1},
                local_edges=sorted(edges), suspicious_edges=sorted(suspicious,key=lambda e:(e['source'],e['line'],e['target'])),
                top_complex=[dict(path=p,**g) for p,g in sorted(funcs,key=lambda x:(-x[1]['decisions'],-x[1]['lines'],x[0],x[1]['line']))[:20]],
                packaging=packaging, native_sources=[p for p in paths if p.startswith('src/') and p.endswith(('.c','.h','.rs'))],
                files=files, errors=errors)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=Path('.'))
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    report = inventory(args.root)
    args.output.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    print(json.dumps({k:report[k] for k in ('revision','tracked_dirty','counts')},sort_keys=True))
    return int(report['tracked_dirty'] or bool(report['errors']))


if __name__ == '__main__':
    raise SystemExit(main())
