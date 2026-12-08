import hashlib
import unittest
from strataloop.multiround_kernel import MultiRoundKernel

def cnf(text):
    raw=text.encode()
    return raw,hashlib.sha256(raw).hexdigest()

class MultiRoundTests(unittest.TestCase):
    def test_feedback_inherited_across_tasks(self):
        calls=[]
        def native(task,conflicts,solver_name):
            calls.append(solver_name)
            return {"status":"SAT_VERIFIED","witness":[1,0]}
        k=MultiRoundKernel(native)
        a=cnf("p cnf 2 2\n1 0\n-2 0\n")
        b=cnf("p cnf 2 2\n-2 0\n1 0\n")
        first=k.run(*a,budget=4)
        second=k.run(*b,budget=4)
        self.assertEqual(first["generation"],1)
        self.assertEqual(second["events"][0]["action"],"memory")
        self.assertEqual(second["events"][-1]["action"],"memory")
        self.assertEqual(second["status"],"SAT_VERIFIED")
        self.assertEqual(calls,["g3"])
        self.assertFalse(second["rsi_verified"])

    def test_budget_and_unverified_unsat(self):
        calls=[]
        def native(task,conflicts,solver_name):
            calls.append(solver_name)
            return {"status":"UNSAT_UNVERIFIED","witness":None}
        k=MultiRoundKernel(native)
        a=cnf("p cnf 1 2\n1 0\n-1 0\n")
        self.assertEqual(k.run(*a,budget=0)["events"],[])
        r=k.run(*a,budget=3)
        self.assertEqual(r["remaining"],0)
        self.assertEqual(r["status"],"UNRESOLVED")
        self.assertEqual(r["generation"],0)
        self.assertEqual(calls,["g3"])

    def test_reject_invalid_solver_certificate(self):
        k=MultiRoundKernel(lambda **kwargs: None)
        def native(task,conflicts,solver_name):
            return {"status":"SAT_VERIFIED","witness":[0]}
        k.solver=native
        with self.assertRaises(ValueError):
            k.run(*cnf("p cnf 1 1\n1 0\n"),budget=1)

    def test_multiple_solver_rounds(self):
        def native(task,conflicts,solver_name):
            return {"status":"SAT_VERIFIED","witness":[1,0]} if solver_name=="m22" else {"status":"UNRESOLVED","witness":None}
        k=MultiRoundKernel(native)
        r=k.run(*cnf("p cnf 2 2\n1 0\n-2 0\n"),budget=4)
        self.assertEqual([e["action"] for e in r["events"]],["constant_one","constant_zero","g3","m22"])
        self.assertEqual(r["remaining"],0)

    def test_export_import_state_revalidates_candidates_on_target(self):
        source = cnf("p cnf 2 2\n1 0\n-2 0\n")
        target = cnf("p cnf 2 3\n-2 0\n1 0\n1 -2 0\n")

        def native(task, conflicts, solver_name):
            return {"status": "SAT_VERIFIED", "witness": [1, 0]}

        first = MultiRoundKernel(native, capacity=4)
        source_result = first.run(*source, budget=3)
        self.assertEqual(source_result["status"], "SAT_VERIFIED")
        snapshot = first.export_state()
        self.assertEqual(snapshot["generation"], 1)
        self.assertEqual(snapshot["memory"], [[1, 0]])

        second = MultiRoundKernel(
            lambda **kwargs: self.fail("restored witness should avoid solver"),
            capacity=4,
        )
        restored = second.import_state(snapshot)
        self.assertEqual(restored, {"loaded": 1, "generation": 1})
        target_result = second.run(*target, budget=4)
        self.assertEqual(target_result["status"], "SAT_VERIFIED")
        self.assertEqual(target_result["events"][-1]["action"], "memory")
        self.assertEqual(target_result["generation"], 1)

    def test_import_state_rejects_malformed_or_untrusted_shapes(self):
        kernel = MultiRoundKernel(capacity=2)
        valid = {
            "schema": "strataloop.multiround-state.v1",
            "capacity": 2,
            "generation": 1,
            "solver_order": ["g3", "m22", "g4"],
            "memory": [[1, 0]],
        }
        for mutation in (
            {"schema": "unknown"},
            {"capacity": 3},
            {"generation": 0},
            {"memory": [[1, True]]},
            {"memory": [[1, 0], [1, 0]]},
            {"solver_order": ["m22", "g3", "g4"]},
        ):
            candidate = dict(valid)
            candidate.update(mutation)
            with self.subTest(mutation=mutation):
                with self.assertRaises(ValueError):
                    kernel.import_state(candidate)

    def test_imported_invalid_candidate_is_checked_before_reuse(self):
        raw, sha = cnf("p cnf 2 2\n1 0\n-2 0\n")
        state = {
            "schema": "strataloop.multiround-state.v1",
            "capacity": 2,
            "generation": 1,
            "solver_order": ["g3", "m22", "g4"],
            "memory": [[0, 1]],
        }

        def native(task, conflicts, solver_name):
            return {"status": "SAT_VERIFIED", "witness": [1, 0]}

        kernel = MultiRoundKernel(native, capacity=2)
        kernel.import_state(state)
        result = kernel.run(raw, sha, budget=4)
        memory_event = next(e for e in result["events"] if e["action"] == "memory")
        self.assertFalse(memory_event["verified"])
        self.assertEqual(result["status"], "SAT_VERIFIED")
        self.assertEqual(result["witness"], [1, 0])
