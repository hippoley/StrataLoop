"""Pinned acquisition manifest for the historical structural comparison.

Trust anchor: GitHub artifact metadata retrieved for run 47061512669.
The archive is supplied explicitly; no implicit network or solver execution.
"""
import argparse
import json
from pathlib import Path
from .evidence_compiler import compile_archive, research_decision

ARCHIVE_SHA="0414f4c10e82e9239b6a439d6ee856f40817ec561ba5e37d2bd6787fc9d35c20"
REVISION="e049e80c2cc0db1ad46ff21d7cd194d77e9cb56c"
BLOBS={
"src/strataloop/structural_comparison.py":"a7c75069d1fdb96a87aa7cb984d5ad512acf9726",
"src/strataloop/structural_reuse.py":"bb4303d9668feb3a92401d23357060c29caca867",
"src/strataloop/structural_match.py":"e0ff2d00886e5ccc841b54e96e4e3b80da0f8cea",
"src/strataloop/component_composition.py":"61b5b8f3af27e85bcd5a2d6157c7d666dc8d2ef6",
"src/strataloop/component_lifetime.py":"0feb58effea4f945ae758aa421495be7410f85f8",
"src/strataloop/graph_composition.py":"11c5bdbefd0ef32643133dd3cc95ef066379eeaf",
"src/strataloop/related_graph.py":"b338b98108cbf9cf89bf12195497c4c626776a75",
"src/strataloop/witness_transfer.py":"03548ab08a34bdcf2be641176e7aecf9e4353d5d",
"src/strataloop/sat_probe.py":"8537cf1f428035a64db27a22bef73a1d23ef0f87",
}


def consume(path,root):
    with open(path,"rb") as f:
        raw=f.read(8*1024*1024+1)
    receipt=compile_archive(raw,ARCHIVE_SHA,REVISION,BLOBS)
    return {"run_id":47061512669,"artifact_id":15696053942,
            "receipt":receipt,"decision":research_decision(receipt,root)}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("--root",type=Path,default=Path("."))
    args=p.parse_args()
    print(json.dumps(consume(args.archive,args.root),sort_keys=True,allow_nan=False))
