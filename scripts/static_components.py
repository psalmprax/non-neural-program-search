"""Iterative Kosaraju SCCs for static source dependency audits."""


def components(vertices, edges):
    """Return sorted nontrivial SCCs; traversal is O(V+E), excluding sorting."""
    forward = {v: set() for v in vertices}
    reverse = {v: set() for v in forward}
    for a, b in edges:
        if a in forward and b in forward:
            forward[a].add(b)
            reverse[b].add(a)
    seen, order = set(), []
    for start in forward:
        if start in seen:
            continue
        seen.add(start)
        stack = [(start, iter(forward[start]))]
        while stack:
            v, adjacent = stack[-1]
            for w in adjacent:
                if w not in seen:
                    seen.add(w)
                    stack.append((w, iter(forward[w])))
                    break
            else:
                order.append(v)
                stack.pop()
    seen.clear()
    groups = []
    for start in reversed(order):
        if start in seen:
            continue
        seen.add(start)
        group, stack = [], [start]
        while stack:
            v = stack.pop()
            group.append(v)
            for w in reverse[v]:
                if w not in seen:
                    seen.add(w)
                    stack.append(w)
        if len(group) > 1:
            groups.append(sorted(group))
    return sorted(groups)
