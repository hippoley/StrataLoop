"""Fresh hidden colorings and knowledge lifetime ablation.

A generation is a fixed consecutive batch. Snapshot mode discards the store
object and loads verified bytes before the next batch. This simulates a
restart boundary within one process; no process isolation claim.
"""
import json
import random
from statistics import median
from time import perf_counter_ns
from .component_composition import ComponentStore, compose, run
from .component_snapshot import dump, load
from .witness_transfer import Graph
from .sat_probe import digest

MODES=("native","incremental","reset","snapshot","retained")


def workload(seed,regime,turns=32,width=12,count=5):
    rng=random.Random(seed)
    def part():
        hidden=[rng.randrange(3) for _ in range(width)]
        # Connect all vertices by a randomly selected spanning tree of
        # the complete multipartite graph, then add compatible edges.
        while len(set(hidden))<2:
            hidden=[rng.randrange(3) for _ in range(width)]
        visited={0}
        edges=set()
        while len(visited)<width:
            frontier=[(u,v) for u in sorted(visited) for v in range(width)
                      if v not in visited and hidden[u]!=hidden[v]]
            u,v=rng.choice(frontier)
            edges.add(tuple(sorted((u,v))))
            visited.add(v)
        pool=[(u,v) for u in range(width) for v in range(u+1,width)
              if hidden[u]!=hidden[v] and (u,v) not in edges]
        return edges|set(rng.sample(pool,min(12,len(pool))))
    blocks=[part() for _ in range(count)]
    tasks=[]
    for t in range(turns):
        if t:
            if regime=="independent":
                blocks=[part() for _ in blocks]
            else:
                blocks[t%count]=part()
        order=list(range(count))
        rng.shuffle(order)
        edges=[(u+i*width,v+i*width) for i,b in enumerate(order) for u,v in blocks[b]]
        if regime=="connected":
            edges.extend((i*width+1,(i+1)*width) for i in range(count-1))
        tasks.append({"id":f"{seed}:{regime}:{t}","n":width*count,
                      "edges":[list(e) for e in sorted(edges)]})
    return tasks


def lifetime(tasks,mode,batch=8):
    if mode not in MODES or type(batch) is not int or batch<=0:
        raise ValueError("mode or batch")
    if mode in ("native","incremental"):
        return run(tasks,mode)
    start=perf_counter_ns()
    store=ComponentStore()
    rows=[]
    sizes=[]
    persistence_ns=0
    for i,task in enumerate(tasks):
        if i and i%batch==0:
            before=perf_counter_ns()
            if mode=="snapshot":
                payload=dump(store)
                sizes.append(len(payload))
                store=load(payload)
            elif mode=="reset":
                store=ComponentStore()
            persistence_ns+=perf_counter_ns()-before
        graph=Graph(task["n"],tuple(tuple(e) for e in task["edges"]))
        result=compose(graph,store)
        rows.append(dict(result,id=task["id"]))
    return {"elapsed_ns":perf_counter_ns()-start,"rows":rows,
            "completed":sum(r["coloring"] is not None for r in rows),
            "hits":sum(r["hits"] for r in rows),"calls":sum(r["calls"] for r in rows),
            "snapshot_bytes":sizes,"persistence_ns":persistence_ns}


def experiment():
    groups={}
    for regime in ("related","independent","connected"):
        for seed in (8911,8923,8933):
            tasks=workload(seed,regime)
            trials=[{m:lifetime(tasks,m) for m in MODES[i:]+MODES[:i]} for i in range(len(MODES))]
            summary={m:{"median_ns":median(t[m]["elapsed_ns"] for t in trials),
                        "completed":[t[m]["completed"] for t in trials],
                        "hits":[t[m]["hits"] for t in trials],
                        "calls":[t[m]["calls"] for t in trials],
                        "persistence_ns":[t[m].get("persistence_ns",0) for t in trials]}
                     for m in MODES}
            groups[f"{regime}:{seed}"]={"tasks":tasks,"cohort_sha256":digest(tasks),
                                      "trials":trials,"summary":summary}
    return {"schema":"strataloop.component-lifetime.v1","groups":groups,
            "rsi_verified":False,"scope":"synthetic; in-process snapshot roundtrip"}


if __name__=="__main__":
    print(json.dumps(experiment(),sort_keys=True,allow_nan=False))
