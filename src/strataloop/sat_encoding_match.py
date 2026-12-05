"""Bounded color-refinement proposals for SAT variable permutations.

No isomorphism claim from matching fingerprints alone. The existing exact
encoding verifier is the final gate. Ambiguity is a miss, not inequivalence.
Only unsigned variable permutations are considered.
"""
from collections import Counter
from .scoped_sat import validate_formula, encoding_equivalence, digest

MAX_VARIABLES=10000
MAX_CLAUSES=100000
MAX_LITERALS=200000
MAX_WIDTH=128

def structural_fingerprint(n,clauses):
    """Necessary invariant under unsigned variable and clause permutations.
    A match is only a retrieval hint, never an equivalence certificate.
    """
    validate_formula(n,clauses)
    positive=Counter()
    negative=Counter()
    shapes=Counter()
    for clause in clauses:
        p=sum(lit>0 for lit in clause)
        shapes[(p,len(clause)-p)]+=1
        for lit in clause:
            (positive if lit>0 else negative)[abs(lit)]+=1
    degrees=Counter((positive[i],negative[i]) for i in range(1,n+1))
    return digest({"version":1,"n":n,
                   "shapes":sorted((p,q,k) for (p,q),k in shapes.items()),
                   "degrees":sorted((p,q,k) for (p,q),k in degrees.items())})


def component_sizes(n,clauses):
    validate_formula(n,clauses)
    parent=list(range(n))
    size=[1]*n
    def root(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]]
            i=parent[i]
        return i
    for clause in clauses:
        if not clause:
            continue
        a=root(abs(clause[0])-1)
        for lit in clause[1:]:
            b=root(abs(lit)-1)
            if a==b:
                continue
            if size[a]<size[b]:
                a,b=b,a
            parent[b]=a
            size[a]+=size[b]
    return tuple(sorted(Counter(root(i) for i in range(n)).values()))


def _colors(signatures):
    ids={sig:i for i,sig in enumerate(sorted(set(signatures)))}
    return [ids[sig] for sig in signatures]

def discover_mapping(n,source,target,rounds=4):
    if type(rounds) is not int or not 0<=rounds<=8:
        raise ValueError("rounds")
    if type(n) is not int or not 1<=n<=100000:
        raise ValueError("variable count")
    def miss(reason,steps=0):
        return {"status":"NOT_PROVEN","reason":reason,"mapping":None,
                "rounds":steps,"performance_transfer_authorized":False,
                "execution_authorized":False,"research_deferral_authorized":False,
                "rsi_verified":False}
    if not isinstance(source,list) or not isinstance(target,list):
        raise ValueError("formula")
    if n>MAX_VARIABLES or max(len(source),len(target))>MAX_CLAUSES:
        return miss("scope_limit")
    for formula in (source,target):
        if not all(isinstance(c,list) for c in formula):
            raise ValueError("clause")
        if sum(map(len,formula))>MAX_LITERALS or any(len(c)>MAX_WIDTH for c in formula):
            return miss("scope_limit")
        validate_formula(n,formula)
    if len(source)!=len(target):
        return miss("clause_count")
    # Joint interning is essential: independently assigned color numbers
    # could make different signatures look identical across formulas.
    formulas=(source,target)
    colors=[0]*(2*n)
    steps=0
    for _ in range(rounds+1):
        signatures=[]
        for side,formula in enumerate(formulas):
            incidence=[[] for _ in range(n)]
            offset=side*n
            for clause in formula:
                sig=tuple(sorted((int(lit>0),colors[offset+abs(lit)-1]) for lit in clause))
                for lit in clause:
                    incidence[abs(lit)-1].append((int(lit>0),sig))
            signatures.extend((colors[offset+i],tuple(sorted(v))) for i,v in enumerate(incidence))
        new=_colors(signatures)
        steps+=1
        a,b=new[:n],new[n:]
        if Counter(a)!=Counter(b):
            return miss("fingerprint_mismatch",steps)
        if len(set(a))==n:
            index={color:i+1 for i,color in enumerate(b)}
            mapping=[index[color] for color in a]
            evidence=encoding_equivalence(n,source,target,mapping)
            if evidence["status"]!="EQUIVALENT_ENCODING":
                return miss("exact_check_failed",steps)
            return {**evidence,"mapping":mapping,"rounds":steps,"reason":"unique_verified"}
        if len(set(new))==len(set(colors)):
            break
        colors=new
    return miss("ambiguous",steps)
