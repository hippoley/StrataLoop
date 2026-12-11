"""Exact connected-component decomposition and verified witness composition.

Component keys preserve local vertex order; they are not graph-isomorphism
canonical labels. No negative result is cached. This is a conventional
component-cache baseline, not an RSI claim.
"""
from collections import OrderedDict
from statistics import median
from time import perf_counter_ns
import json
import random
from .witness_transfer import Graph
from .related_graph import sat, dsatur
from .graph_composition import solve_stream
from .sat_probe import digest

MODES = ("native", "incremental", "decompose", "cached")


def components(graph):
    adjacency = [[] for _ in range(graph.n)]
    for u,v in graph.edges:
        adjacency[u].append(v)
        adjacency[v].append(u)
    owner = [-1]*graph.n
    groups = []
    for root in range(graph.n):
        if owner[root] != -1:
            continue
        idx = len(groups)
        owner[root] = idx
        stack = [root]
        vertices = []
        while stack:
            u = stack.pop()
            vertices.append(u)
            for v in adjacency[u]:
                if owner[v] == -1:
                    owner[v] = idx
                    stack.append(v)
        groups.append(sorted(vertices))
    local = {u:i for vs in groups for i,u in enumerate(vs)}
    edges = [[] for _ in groups]
    for u,v in graph.edges:
        edges[owner[u]].append((local[u],local[v]))
    return [(vs,Graph(len(vs),tuple(sorted(es)))) for vs,es in zip(groups,edges)]


class ComponentStore:
    def __init__(self, capacity=256):
        if type(capacity) is not int or capacity < 0:
            raise ValueError("capacity")
        self.capacity = capacity
        self.entries = OrderedDict()

    def get(self, graph):
        key = (graph.n,tuple(sorted(graph.edges)))
        value = self.entries.get(key)
        if value is not None:
            if not graph.accepts(value):
                del self.entries[key]
                raise RuntimeError("invalid cached witness")
            self.entries.move_to_end(key)
        return value

    def put(self, graph, colors):
        if not graph.accepts(colors):
            raise ValueError("invalid witness")
        if self.capacity == 0:
            return
        key = (graph.n,tuple(sorted(graph.edges)))
        self.entries[key] = tuple(colors)
        self.entries.move_to_end(key)
        while len(self.entries) > self.capacity:
            self.entries.popitem(last=False)


def compose(graph, store, solver=sat):
    colors = [-1]*graph.n
    hits = calls = 0
    parts = components(graph)
    for vertices,part in parts:
        result = store.get(part)
        if result is None:
            calls += 1
            task = {"n":part.n,"edges":part.edges}
            result = solver(task)
            if result is None:
                return {"coloring":None,"hits":hits,"calls":calls,"parts":len(parts)}
            store.put(part,result)
        else:
            hits += 1
        for u,c in zip(vertices,result):
            colors[u] = c
    if not graph.accepts(colors):
        raise RuntimeError("invalid composition")
    return {"coloring":colors,"hits":hits,"calls":calls,"parts":len(parts)}


def run(tasks, mode, solver=sat):
    if mode not in MODES:
        raise ValueError("mode")
    if mode == "incremental":
        result = solve_stream(tasks,"witness")
        return {"elapsed_ns":result["elapsed_ns"],"completed":result["completed"],
                "rows":result["rows"],"hits":sum(r["hit"] for r in result["rows"]),
                "calls":sum(r["solved"] for r in result["rows"])}
    start = perf_counter_ns()
    store = ComponentStore(256 if mode=="cached" else 0)
    rows = []
    for task in tasks:
        graph = Graph(task["n"],tuple(tuple(e) for e in task["edges"]))
        if mode == "native":
            result = {"coloring":solver(task),"hits":0,"calls":1,"parts":1}
        else:
            result = compose(graph,store,solver)
        if result["coloring"] is not None and not graph.accepts(result["coloring"]):
            raise RuntimeError("invalid witness")
        rows.append(dict(result,id=task["id"]))
    return {"elapsed_ns":perf_counter_ns()-start,"rows":rows,
            "completed":sum(r["coloring"] is not None for r in rows),
            "hits":sum(r["hits"] for r in rows),"calls":sum(r["calls"] for r in rows)}


def workload(seed, regime, turns=32, width=12, count=5):
    rng = random.Random(seed)
    def part():
        hidden = [i%3 for i in range(width)]
        edges = {(i,i+1) for i in range(width-1)}
        pool = [(u,v) for u in range(width) for v in range(u+1,width)
                if hidden[u]!=hidden[v] and (u,v) not in edges]
        return edges | set(rng.sample(pool,min(12,len(pool))))
    blocks = [part() for _ in range(count)]
    tasks = []
    for t in range(turns):
        if t:
            if regime == "independent":
                blocks = [part() for _ in blocks]
            else:
                blocks[t%count] = part()
        # Permute block placement without supplying mapping to the learner.
        order = list(range(count))
        rng.shuffle(order)
        edges = [(u+i*width,v+i*width) for i,b in enumerate(order) for u,v in blocks[b]]
        if regime == "connected":
            edges.extend((i*width+1,(i+1)*width) for i in range(count-1))
        tasks.append({"id":f"{seed}:{regime}:{t}","n":width*count,
                      "edges":[list(e) for e in sorted(edges)]})
    return tasks


def experiment():
    groups = {}
    for regime in ("related","independent","connected"):
        for seed in (8819,8831,8849):
            tasks = workload(seed,regime)
            trials = [{m:run(tasks,m) for m in MODES[i:]+MODES[:i]} for i in range(4)]
            summary = {m:{"median_ns":median(t[m]["elapsed_ns"] for t in trials),
                          "completed":[t[m]["completed"] for t in trials],
                          "hits":[t[m]["hits"] for t in trials],
                          "calls":[t[m]["calls"] for t in trials]} for m in MODES}
            groups[f"{regime}:{seed}"] = {"tasks":tasks,"cohort_sha256":digest(tasks),
                                         "trials":trials,"summary":summary}
    return {"schema":"strataloop.component-composition.v0.1","groups":groups,
            "rsi_verified":False,"scope":"synthetic disconnected graph component cache"}


if __name__ == "__main__":
    print(json.dumps(experiment(),sort_keys=True,allow_nan=False))
