import json
import unittest
from copy import deepcopy
from strataloop.prospective_review import check

def fixture():
    p={"schema":"strataloop.prospective-policy.v1","study_key":"a"*64,
       "horizon":2,"input_sha256":["b"*64,"c"*64],"study_ns":10,
       "candidate_rule":{"constant":True},"incumbent_rule":None}
    r={k:v for k,v in p.items() if k!="input_sha256"}
    r.update(schema="strataloop.prospective-review.v1",
             estimated_net_ns=10,status="ELIGIBLE_FOR_REVIEW",
             timing_authenticated=False,execution_authorized=False,rsi_verified=False,
             observations=[{"input_sha256":x,"baseline_ns":20,"candidate_ns":10,
                            "complete":True,"stable":True} for x in p["input_sha256"]])
    return p,r

def assess(p,r):
    return check(json.dumps(p).encode(),json.dumps(r).encode())

class ReviewTests(unittest.TestCase):
    def test_positive_arithmetic_control_not_authority(self):
        p,r=fixture()
        z=assess(p,r)
        self.assertEqual(z["decision"],"review_eligible")
        self.assertEqual(z["recomputed_net_ns"],10)
        self.assertFalse(z["execution_authorized"])
        self.assertFalse(z["timing_authenticated"])

    def test_negative_control(self):
        p,r=fixture()
        p["study_ns"]=r["study_ns"]=30
        r["estimated_net_ns"]=-10
        r["status"]="REJECTED"
        self.assertEqual(assess(p,r)["decision"],"rejected")

    def test_mutations(self):
        p,r=fixture()
        for field,value in (("estimated_net_ns",100),("study_ns",1),("horizon",1),
                            ("candidate_rule",{"constant":False}),("rsi_verified",True),
                            ("timing_authenticated",True),("execution_authorized",True)):
            q=deepcopy(r)
            q[field]=value
            self.assertEqual(assess(p,q)["decision"],"invalid",field)
        for field,value in (("baseline_ns",True),("candidate_ns",-1),
                            ("input_sha256","c"*64),("complete",1),("stable",False)):
            q=deepcopy(r)
            q["observations"][0][field]=value
            self.assertEqual(assess(p,q)["decision"],"invalid",field)
        q=deepcopy(r)
        q["observations"].pop()
        self.assertEqual(assess(p,q)["decision"],"invalid")

    def test_early_failure_is_terminal_rejection(self):
        p,r=fixture()
        r["observations"]=r["observations"][:1]
        r["observations"][0]["stable"]=False
        r["estimated_net_ns"]=-10
        r["status"]="REJECTED"
        self.assertEqual(assess(p,r)["decision"],"rejected")
