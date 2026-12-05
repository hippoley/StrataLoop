"""Versioned bounded component knowledge snapshots.

Snapshots are data, never executable. Validate all entries before returning a
store. Exact ordered component identity only; no general isomorphism claim.
"""
import json
from .component_composition import ComponentStore
from .witness_transfer import Graph

SCHEMA = "strataloop.component-store.v1"
MAX_BYTES = 4*1024*1024
MAX_ENTRIES = 256


def dump(store):
    rows = [{"n":n,"edges":edges,"colors":colors}
            for (n,edges),colors in store.entries.items()]
    if len(rows)>MAX_ENTRIES:
        raise ValueError("too many entries")
    payload = json.dumps({"schema":SCHEMA,"entries":rows},
                         separators=(",",":"),sort_keys=True).encode("utf-8")
    if len(payload)>MAX_BYTES:
        raise ValueError("snapshot too large")
    return payload


def load(payload, capacity=MAX_ENTRIES):
    if type(payload) is not bytes or len(payload)>MAX_BYTES:
        raise ValueError("snapshot size/type")
    if type(capacity) is not int or not 0<=capacity<=MAX_ENTRIES:
        raise ValueError("capacity")
    def unique(pairs):
        obj={}
        for key,value in pairs:
            if key in obj:
                raise ValueError("duplicate field")
            obj[key]=value
        return obj
    doc=json.loads(payload,object_pairs_hook=unique)
    if (not isinstance(doc,dict) or set(doc)!={"schema","entries"}
        or doc["schema"]!=SCHEMA or not isinstance(doc["entries"],list)
        or len(doc["entries"])>MAX_ENTRIES):
        raise ValueError("invalid snapshot")
    store=ComponentStore(capacity)
    seen=set()
    for row in doc["entries"]:
        if (not isinstance(row,dict) or set(row)!={"n","edges","colors"}
            or not isinstance(row["edges"],list)
            or any(not isinstance(e,list) for e in row["edges"])):
            raise ValueError("invalid entry")
        graph=Graph(row["n"],tuple(tuple(e) for e in row["edges"]))
        key=(graph.n,tuple(sorted(graph.edges)))
        if key in seen:
            raise ValueError("duplicate component")
        seen.add(key)
        store.put(graph,row["colors"])
    return store
