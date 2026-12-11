"""Validated, bounded witness transfer for graph coloring.

A successful transfer establishes target feasibility only, not optimality,
graph isomorphism, measured savings or RSI. No external dependencies.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Graph:
    n: int
    edges: tuple

    def __post_init__(self):
        if type(self.n) is not int or not 1 <= self.n <= 100000:
            raise ValueError("invalid vertex count")
        if not isinstance(self.edges, tuple):
            raise ValueError("edges must be immutable")
        for edge in self.edges:
            if (not isinstance(edge, tuple) or len(edge) != 2
                or any(type(v) is not int or not 0 <= v < self.n for v in edge)
                or edge[0] >= edge[1]):
                raise ValueError("invalid canonical edge")
        if len(set(self.edges)) != len(self.edges):
            raise ValueError("duplicate edge")

    def accepts(self, witness):
        return (isinstance(witness, (tuple, list)) and len(witness) == self.n
                and all(type(c) is int and 0 <= c < 3 for c in witness)
                and all(witness[u] != witness[v] for u, v in self.edges))


def transfer(source, target, witness, mapping):
    """Return a verified target witness or None. Mapping is source -> target.

    No claim that an unavailable or rejected mapping implies UNSAT.
    """
    if source.n != target.n or not source.accepts(witness):
        return None
    if (not isinstance(mapping, (tuple, list)) or len(mapping) != source.n
        or any(type(v) is not int or not 0 <= v < target.n for v in mapping)
        or len(set(mapping)) != target.n):
        return None
    candidate = [None] * target.n
    for u, v in enumerate(mapping):
        candidate[v] = witness[u]
    return tuple(candidate) if target.accepts(candidate) else None
