"""Exercise historical evidence discrimination without SAT search."""
import argparse
import copy
import json
import zipfile
from pathlib import Path
from strataloop.clause_evidence import consume,audit_report,CNF_SHA
from strataloop.external_dimacs import parse
from strataloop.evidence_compiler import unique

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("cnf",type=Path)
    a=p.parse_args()
    with a.archive.open("rb") as f:
        raw=f.read(8*1024*1024+1)
    with a.cnf.open("rb") as f:
        cnf=f.read(8*1024*1024+1)
    receipt=consume(raw,cnf)
    task=parse(cnf,CNF_SHA)
    with zipfile.ZipFile(a.archive) as z:
        doc=json.loads(z.read("clause-replay.json"),object_pairs_hook=unique)
    def invalid_witness(d):
        d["rows"]["witness"][0]["target"]["witness"][0]=1
    def missing_repeat(d):
        d["rows"]["fresh"].pop()
    def wrong_target(d):
        d["target_formula_sha256"]="0"*64
    def wrong_cost(d):
        d["median_ns"]["portable"]+=1
    def wrong_rup(d):
        d["rows"]["portable"][0]["transfer"]["rows"][0]["inspections"]+=1
    def missing_clause(d):
        d["rows"]["portable"][0]["transfer"]["accepted"].pop()
    def promotion(d):
        d["rsi_verified"]=True
    mutations=(invalid_witness,missing_repeat,wrong_target,wrong_cost,wrong_rup,missing_clause,promotion)
    rejected=[]
    for mutate in mutations:
        altered=copy.deepcopy(doc)
        mutate(altered)
        try:
            audit_report(altered,task)
        except ValueError:
            rejected.append(mutate.__name__)
        else:
            raise AssertionError("undetected mutation: "+mutate.__name__)
    for label,archive,formula in (("archive_bytes",raw+b"x",cnf),("cnf_bytes",raw,cnf+b"x")):
        try:
            consume(archive,formula)
        except ValueError:
            rejected.append(label)
        else:
            raise AssertionError("undetected mutation: "+label)
    print(json.dumps({"positive_control":receipt["verified_certificates"],
                      "rejected":rejected,"total":len(mutations)+2,
                      "timing_authenticated":False,"execution_authorized":False},sort_keys=True))

if __name__=="__main__":
    main()
