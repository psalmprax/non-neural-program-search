"""Bounded structural retrieval pilot, not proof, access control or pruning.

Input is an already authorized snapshot. Matching declared signatures and
shared tags only prioritizes optional candidates. Dependencies are mandatory
regardless of signature or score; omitted candidates remain unexamined.
"""
from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
import json
from types import MappingProxyType

MAX_NODES = 4096
MAX_LINKS = 32
MAX_WORK = 1_000_000


class WorkLimit(ArithmeticError):
    """Exhausted counted budget; used excludes the refused charge."""
    def __init__(self, used, limit):
        super().__init__('structural retrieval work limit')
        self.used, self.limit = used, limit


class _Budget:
    def __init__(self, limit):
        if type(limit) is not int or not 1 <= limit <= MAX_WORK:
            raise ValueError('invalid work limit')
        self.limit, self.used = limit, 0

    def charge(self, n=1):
        if self.used + n > self.limit:
            raise WorkLimit(self.used, self.limit)
        self.used += n


def _text(value):
    if type(value) is not str or not 1 <= len(value) <= 64 or not value.isascii() or not value.strip():
        raise ValueError('expected bounded ASCII identifier')
    return value


def _names(values):
    if type(values) is not tuple or len(values) > MAX_LINKS:
        raise ValueError('expected bounded tuple')
    result = tuple(sorted(_text(x) for x in values))
    if len(set(result)) != len(result):
        raise ValueError('duplicate identifier')
    return result


@dataclass(frozen=True)
class Object:
    identifier: str
    signature: str
    tags: tuple = ()
    requires: tuple = ()

    def __post_init__(self):
        _text(self.identifier)
        _text(self.signature)
        object.__setattr__(self, 'tags', _names(self.tags))
        object.__setattr__(self, 'requires', _names(self.requires))


class StructuralIndex:
    """Read-only node and posting maps: build once; select without all-pairs scoring."""
    def __init__(self, objects, *, max_work=MAX_WORK):
        if type(objects) not in (tuple, list) or not 1 <= len(objects) <= MAX_NODES:
            raise ValueError('invalid snapshot size')
        budget = _Budget(max_work)
        nodes, postings = {}, defaultdict(list)
        for item in objects:
            if type(item) is not Object or item.identifier in nodes:
                raise ValueError('invalid or duplicate object')
            budget.charge(1 + len(item.tags) + len(item.requires))
            nodes[item.identifier] = item
            for tag in item.tags:
                postings[item.signature, tag].append(item.identifier)
        # Reject missing references and dependency cycles using Kahn's algorithm.
        dependents, indegree = defaultdict(list), {}
        for item in nodes.values():
            indegree[item.identifier] = len(item.requires)
            for dep in item.requires:
                budget.charge()
                if dep not in nodes:
                    raise ValueError('missing mandatory dependency')
                dependents[dep].append(item.identifier)
        ready = [key for key, n in indegree.items() if not n]
        visited = 0
        while ready:
            key = ready.pop()
            budget.charge()
            visited += 1
            for user in dependents[key]:
                budget.charge()
                indegree[user] -= 1
                if not indegree[user]:
                    ready.append(user)
        if visited != len(nodes):
            raise ValueError('cyclic mandatory dependency')
        self._nodes = MappingProxyType(nodes)
        self._postings = MappingProxyType({k: tuple(sorted(v)) for k, v in postings.items()})
        self.build_work = budget.used
        record = [[x.identifier, x.signature, list(x.tags), list(x.requires)]
                  for x in sorted(nodes.values(), key=lambda o: o.identifier)]
        self.snapshot_pin = sha256(json.dumps(record, separators=(',', ':'), ensure_ascii=True).encode()).hexdigest()

    def select(self, root, *, k=8, max_work=MAX_WORK):
        _text(root)
        if type(k) is not int or not 0 <= k <= 64 or root not in self._nodes:
            raise ValueError('invalid root or optional cap')
        budget = _Budget(max_work)
        mandatory = set()
        selected = set()
        ranked = []
        result = dict(status='UNRESOLVED', snapshot_pin=self.snapshot_pin,
                      root=root, scope='heuristic_structural_retrieval_no_pruning',
                      work=0)

        def closure(keys, into):
            todo = list(keys)
            while todo:
                key = todo.pop()
                budget.charge()
                if key not in into:
                    into.add(key)
                    deps = self._nodes[key].requires
                    budget.charge(len(deps))
                    todo.extend(deps)

        try:
            closure([root], mandatory)
            anchor = self._nodes[root]
            scores = defaultdict(int)
            for tag in anchor.tags:
                budget.charge()
                for key in self._postings.get((anchor.signature, tag), ()):
                    budget.charge()
                    if key not in mandatory:
                        scores[key] += 1
            # Charge a conservative sort estimate. This is a declared work
            # model, not an instruction count or OS resource bound.
            budget.charge(len(scores) * max(1, len(scores).bit_length()))
            ranked = sorted(scores, key=lambda x: (-scores[x], x))[:k]
            selected.update(mandatory)
            closure(ranked, selected)
            result.update(status='SELECTED', mandatory=sorted(mandatory),
                          optional=[{'id': key, 'shared_tags': scores[key]} for key in ranked],
                          closure=sorted(selected), matched_candidates=len(scores),
                          deferred_matches=len(scores)-len(ranked),
                          not_selected_objects=len(self._nodes)-len(selected))
        except WorkLimit:
            # Never emit incomplete dependency closure or a proof-like result.
            pass
        finally:
            result['work'] = budget.used
        return result
