"""Minimum causal position count for a batch with a single rewindable KV cache.

A prefix is a reusable subexpression only for the same deterministic model
starting at zero. Lexicographic order keeps each prefix's descendants together.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class PrefixPlan:
    steps: tuple
    positions: int
    original: int


def schedule(prompts, *, share=True):
    """Emit (original row, rewind position), retaining duplicate occurrences."""
    if (type(prompts) not in (tuple, list) or not 1 <= len(prompts) <= 4096
            or type(share) is not bool
            or any(type(x) is not bytes or not 1 <= len(x) <= 4096 for x in prompts)
            or sum(map(len, prompts)) > 1_048_576):
        raise ValueError("invalid batch")
    steps = []
    cost = original = 0
    last = b""
    order = range(len(prompts))
    if share:
        order = sorted(order, key=prompts.__getitem__)
    for i in order:
        x = prompts[i]
        common = 0
        if share:
            for a, b in zip(last, x):
                if a != b:
                    break
                common += 1
        steps.append((i, common))
        cost += len(x)-common
        original += len(x)
        last = x
    return PrefixPlan(tuple(steps), cost, original)


def check_minimum(prompts, plan):
    """Independent byte trie lower bound and legal single-cache replay."""
    schedule(prompts, share=False)
    if type(plan) is not PrefixPlan or len(plan.steps) != len(prompts):
        raise ValueError("invalid schedule")
    root = {}
    seen = set()
    bound = actual = 0
    previous = b""
    for idx, rewind in plan.steps:
        if (type(idx) is not int or not 0 <= idx < len(prompts) or idx in seen
                or type(rewind) is not int or not 0 <= rewind <= len(prompts[idx])
                or prompts[idx][:rewind] != previous[:rewind]):
            raise ValueError("invalid rewind")
        seen.add(idx)
        previous = prompts[idx]
        actual += len(previous)-rewind
        node = root
        for token in previous:
            if token not in node:
                bound += 1
                node[token] = {}
            node = node[token]
    if actual != bound or actual != plan.positions or plan.original != sum(map(len, prompts)):
        raise ValueError("nonminimal or misreported plan")
    return bound
