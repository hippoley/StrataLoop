"""Compare mature VF2++ with a cheap certificate proposal and bounded matching.

A proposal need not prove isomorphism: a valid target coloring is sufficient.
The proposal is restricted to equal invariant buckets. This is a conventional
heuristic, not a claim of learning or graph-isomorphism innovation.
"""
from collections import defaultdict
from statistics import median
from time import perf_counter_ns
import json
from .structural_match import adjacency, labels, signature
from .structural_reuse import StructuralStore, workload
from .component_composition import compose, run
from .witness_transfer import Graph, transfer
from .sat_probe import digest

MODES=("native","incremental","bounded","vf2pp","proposal")


def propose(source,target,witness):
    if source.n!=target.n or not source.accepts(witness):
        return None
    a,b=labels(adjacency(source)),labels(adjacency(target))
    groups=defaultdict(list)
    for v,label in enumerate(b):
        groups[label].append(v)
    mapping=[]
    for label in a:
        if not groups[label]:
            return None
        mapping.append(groups[label].pop())
    return transfer(source,target,witness,mapping)


class ComparisonStore(StructuralStore):
    def __init__(self,method):
        super().__init__()
        if method not in ("vf2pp","proposal"):
            raise ValueError("method")
        self.method=method

    def get(self,graph):
        from .component_composition import ComponentStore
        direct=ComponentStore.get(self,graph)
        if direct is not None or graph.n>64:
            return direct
        for key in self.index.get(signature(graph),[])[:8]:
            source=Graph(*key)
            self.attempts+=1
            if self.method=="proposal":
                colors=propose(source,graph,self.entries[key])
            else:
                import networkx as nx
                a=nx.Graph()
                b=nx.Graph()
                a.add_nodes_from(range(source.n))
                b.add_nodes_from(range(graph.n))
                a.add_edges_from(source.edges)
                b.add_edges_from(graph.edges)
                mapping=nx.vf2pp_isomorphism(a,b)
                colors=None if mapping is None else transfer(source,graph,self.entries[key],
                                                             tuple(mapping[u] for u in range(source.n)))
            if colors is not None:
                self.structural_hits+=1
                self.entries.move_to_end(key)
                return colors
        return None


def arm(tasks,mode):
    if mode in ("native","incremental"):
        return run(tasks,mode)
    if mode not in MODES:
        raise ValueError("mode")
    start=perf_counter_ns()
    store=StructuralStore() if mode=="bounded" else ComparisonStore(mode)
    rows=[]
    for task in tasks:
        graph=Graph(task["n"],tuple(tuple(e) for e in task["edges"]))
        rows.append(dict(compose(graph,store),id=task["id"]))
    return {"elapsed_ns":perf_counter_ns()-start,"rows":rows,
            "completed":sum(r["coloring"] is not None for r in rows),
            "hits":sum(r["hits"] for r in rows),"calls":sum(r["calls"] for r in rows),
            "attempts":store.attempts}


def experiment():
    # Import outside timing; same library availability for every arm.
    import networkx
    groups={}
    for regime in ("related","independent","connected"):
        for seed in (9113,9127,9133):
            tasks=workload(seed,regime)
            trials=[{m:arm(tasks,m) for m in MODES[i:]+MODES[:i]} for i in range(len(MODES))]
            summary={m:{"median_ns":median(t[m]["elapsed_ns"] for t in trials),
                        "completed":[t[m]["completed"] for t in trials],
                        "hits":[t[m]["hits"] for t in trials],
                        "calls":[t[m]["calls"] for t in trials]}
                     for m in MODES}
            groups[f"{regime}:{seed}"]={"tasks":tasks,"cohort_sha256":digest(tasks),
                                      "trials":trials,"summary":summary}
    return {"schema":"strataloop.structural-comparison.v1","groups":groups,
            "networkx_version":networkx.__version__,"rsi_verified":False}


if __name__=="__main__":
    print(json.dumps(experiment(),sort_keys=True,allow_nan=False))
