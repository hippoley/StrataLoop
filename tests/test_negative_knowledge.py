import unittest
from strataloop.negative_knowledge import Finding,choose,train,deploy,SCOPE,REVISION


def finding(action="bounded",costs=(80,80,80),scope=SCOPE,revision=REVISION,complete=True):
    return Finding(scope,revision,action,(100,100,100),costs,complete)


class NegativeKnowledgeTests(unittest.TestCase):
    def test_rejected_defaults_to_baseline(self):
        self.assertEqual(finding(costs=(120,110,100)).verdict(),"reject")
        self.assertEqual(choose([finding(costs=(120,110,100))],SCOPE,REVISION),"incremental")

    def test_eligible_and_unknown(self):
        self.assertEqual(choose([finding()],SCOPE,REVISION),"bounded")
        self.assertEqual(finding(costs=(80,110,80)).verdict(),"unknown")

    def test_scope_revision_isolation(self):
        self.assertEqual(choose([finding(scope="other"),finding(revision="other")],SCOPE,REVISION),"incremental")

    def test_conflict_and_incomplete(self):
        self.assertEqual(choose([finding(),finding(complete=False)],SCOPE,REVISION),"incremental")
        self.assertEqual(finding(complete=False).verdict(),"reject")

    def test_invalid_cost(self):
        with self.assertRaises(ValueError):
            finding(costs=(80,0,80))

    def test_train_then_deploy_no_reexploration(self):
        calls=[]
        def runner(tasks,mode):
            calls.append(mode)
            return {"elapsed_ns":100 if mode=="incremental" else 200,"completed":len(tasks)}
        evidence,_=train([[1],[2],[3]],runner)
        self.assertEqual(len(calls),9)
        calls.clear()
        result=deploy([[4],[5]],"inherited",evidence,runner)
        self.assertEqual(calls,["incremental","incremental"])
        self.assertEqual(result["completed"],2)
