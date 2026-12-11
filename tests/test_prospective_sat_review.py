import hashlib
import json
import unittest
from copy import deepcopy
from strataloop.prospective_sat_review import audit

def fixture():
    raw=[b"p cnf 2 1\n1 0\n",b"p cnf 2 1\n2 0\n"]
    ids=[hashlib.sha256(x).hexdigest() for x in raw]
    p={"schema":"strataloop.prospective-policy.v1","study_key":"a"*64,
       "horizon":2,"input_sha256":ids,"study_ns":10,
       "candidate_rule":{"constant":True},"incumbent_rule":None}
    r={k:v for k,v in p.items() if k!="input_sha256"}
    r.update(schema="strataloop.prospective-review.v1",estimated_net_ns=10,
             status="ELIGIBLE_FOR_REVIEW",timing_authenticated=False,
             execution_authorized=False,rsi_verified=False,
             observations=[{"input_sha256":x,"baseline_ns":20,"candidate_ns":10,
                            "complete":True,"stable":True} for x in ids])
    c={"schema":"strataloop.prospective-sat-certificates.v1","study_key":p["study_key"],
       "pairs":[{"input_sha256":x,"baseline_witness":[1,1],"candidate_witness":[1,1]} for x in ids]}
    return p,r,c,dict(zip(ids,raw))

def run(p,r,c,raw):
    return audit(*(json.dumps(x).encode() for x in (p,r,c)),raw)

class SatReviewTests(unittest.TestCase):
    def test_positive_control(self):
        z=run(*fixture())
        self.assertEqual(z["decision"],"review_eligible")
        self.assertEqual(z["verified_witnesses"],4)
        self.assertFalse(z["timing_authenticated"])
        self.assertFalse(z["execution_authorized"])

    def test_false_completion_and_wrong_certificate(self):
        for w in (None,[0,1],[True,1],[1]):
            p,r,c,raw=fixture()
            c["pairs"][0]["candidate_witness"]=w
            self.assertEqual(run(p,r,c,raw)["decision"],"invalid")

    def test_substitution_and_missing_pair(self):
        p,r,c,raw=fixture()
        raw[p["input_sha256"][0]]=b"p cnf 2 1\n-1 0\n"
        self.assertEqual(run(p,r,c,raw)["decision"],"invalid")
        p,r,c,raw=fixture()
        c["pairs"].pop()
        self.assertEqual(run(p,r,c,raw)["decision"],"invalid")

    def test_byte_variant_duplicate(self):
        p,r,c,raw=fixture()
        data=b"c changed comment\np cnf 2 1\n1 0\n"
        sha=hashlib.sha256(data).hexdigest()
        del raw[p["input_sha256"][1]]
        raw[sha]=data
        p["input_sha256"][1]=sha
        r["observations"][1]["input_sha256"]=sha
        c["pairs"][1]["input_sha256"]=sha
        self.assertEqual(run(p,r,c,raw)["decision"],"invalid")

    def test_real_incomplete_claim_is_rejected(self):
        p,r,c,raw=fixture()
        r["observations"]=r["observations"][:1]
        r["observations"][0]["complete"]=False
        r["estimated_net_ns"]=-10
        r["status"]="REJECTED"
        c["pairs"]=c["pairs"][:1]
        c["pairs"][0]["candidate_witness"]=None
        z=run(p,r,c,raw)
        self.assertEqual(z["decision"],"rejected")
        self.assertEqual(z["verified_witnesses"],1)
