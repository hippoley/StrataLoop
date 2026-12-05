"""Bounded structural matching baseline, not a novel isomorphism algorithm.

Degree/neighborhood invariants only filter candidates. Exact adjacency
consistency establishes the mapping; target certificate is checked separately.
A budget miss is not evidence of non-isomorphism.
"""
from collections import Counter
from .witness_transfer import transfer


def adjacency(graph):
    a=[set() for _ in range(graph.n)]
    for u,v in graph.edges:
        a[u].add(v)
        a[v].add(u)
    return a


def labels(a):
    return [(len(vs),tuple(sorted(len(a[v]) for v in vs))) for vs in a]


def signature(graph):
    return (graph.n,len(graph.edges),tuple(sorted(labels(adjacency(graph)))))


def match(source,target,budget=256):
    if type(budget) is not int or budget<0:
        raise ValueError("budget")
    if source.n!=target.n or source.n>64 or len(source.edges)!=len(target.edges):
        return None,0
    a,b=adjacency(source),adjacency(target)
    la,lb=labels(a),labels(b)
    if Counter(la)!=Counter(lb):
        return None,0
    choices=[[v for v in range(target.n) if lb[v]==la[u]] for u in range(source.n)]
    order=sorted(range(source.n),key=lambda u:(len(choices[u]),-len(a[u]),u))
    mapping={}
    used=set()
    steps=0
    def visit(i):
        nonlocal steps
        if i==len(order):
            return tuple(mapping[u] for u in range(source.n))
        u=order[i]
        for v in choices[u]:
            if steps>=budget:
                return None
            steps+=1
            if v in used or any((w in a[u])!=(x in b[v]) for w,x in mapping.items()):
                continue
            mapping[u]=v
            used.add(v)
            result=visit(i+1)
            if result is not None:
                return result
            used.remove(v)
            del mapping[u]
        return None
    return visit(0),steps


def reuse(source,target,witness,budget=256):
    mapping,steps=match(source,target,budget)
    return (None if mapping is None else transfer(source,target,witness,mapping)),steps
