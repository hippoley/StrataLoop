"""Bounded multi-round SAT controller. Fixed probe/solver registry, no code mutation.

A unit is one certificate probe or solver invocation, not a wall-time guarantee.
Only verified SAT results contribute to the next task's bounded witness memory.
"""
from time import perf_counter_ns
from .external_dimacs import parse,verify,solve

class MultiRoundKernel:
    def __init__(self,solver=solve,capacity=8):
        if type(capacity) is not int or not 1<=capacity<=64:
            raise ValueError("capacity")
        self.solver=solver
        self.capacity=capacity
        self.memory=[]
        self.solver_order=("g3","m22","g4")
        self.generation=0

    def export_state(self):
        """Return a JSON-safe snapshot; imported witnesses remain untrusted candidates."""
        return {
            "schema": "strataloop.multiround-state.v1",
            "capacity": self.capacity,
            "generation": self.generation,
            "solver_order": list(self.solver_order),
            "memory": [list(witness) for witness in self.memory],
        }

    def import_state(self, state):
        """Restore a snapshot after structural validation.

        A restored witness is never accepted on provenance alone: run() checks
        every candidate against the complete target CNF before it can be reused.
        """
        expected = {"schema", "capacity", "generation", "solver_order", "memory"}
        if not isinstance(state, dict) or set(state) != expected:
            raise ValueError("invalid kernel state envelope")
        if state["schema"] != "strataloop.multiround-state.v1":
            raise ValueError("unsupported kernel state schema")
        if type(state["capacity"]) is not int or state["capacity"] != self.capacity:
            raise ValueError("kernel state capacity mismatch")
        generation = state["generation"]
        memory = state["memory"]
        if type(generation) is not int or generation < 0:
            raise ValueError("invalid kernel state generation")
        if not isinstance(memory, list) or len(memory) > self.capacity:
            raise ValueError("invalid kernel state memory")
        if generation < len(memory):
            raise ValueError("kernel state generation precedes retained memory")
        if state["solver_order"] != list(self.solver_order):
            raise ValueError("kernel solver order mismatch")
        restored = []
        seen = set()
        for witness in memory:
            if (not isinstance(witness, list) or not witness
                    or len(witness) > 100000
                    or any(type(value) is not int or value not in (0, 1)
                           for value in witness)):
                raise ValueError("invalid witness in kernel state")
            key = tuple(witness)
            if key in seen:
                raise ValueError("duplicate witness in kernel state")
            seen.add(key)
            restored.append(list(witness))
        self.memory = restored
        self.generation = generation
        return {"loaded": len(restored), "generation": generation}

    def run(self,raw,sha,budget=4,conflicts=20000):
        if type(budget) is not int or not 0<=budget<=64:
            raise ValueError("budget")
        if type(conflicts) is not int or not 1<=conflicts<=1000000:
            raise ValueError("conflicts")
        start=perf_counter_ns()
        task=parse(raw,sha)
        n=task["n"]
        events=[]
        remaining=budget
        witness=None
        status="UNRESOLVED"
        # Initial perception: dimensions and known candidates. Every later
        # observation is from a real attempt, not invented confidence.
        # Revalidate the most recent compatible memory first. A hit avoids
        # spending probe units on generic candidates; a miss still falls back.
        candidates=[("memory",list(w)) for w in reversed(self.memory) if len(w)==n]
        candidates.extend((("constant_one",[1]*n),("constant_zero",[0]*n)))
        seen=set()
        for kind,w in candidates:
            key=tuple(w)
            if key in seen:
                continue
            seen.add(key)
            if not remaining:
                break
            # Reserve a solver attempt if a budget exists beyond this probe.
            if remaining==1:
                break
            remaining-=1
            tick=perf_counter_ns()
            valid=verify(task,w)
            events.append({"phase":"probe","action":kind,"verified":valid,
                           "cost_ns":perf_counter_ns()-tick,"remaining":remaining})
            if valid:
                witness=w
                status="SAT_VERIFIED"
                break
        if witness is None:
            for name in self.solver_order:
                if not remaining:
                    break
                remaining-=1
                tick=perf_counter_ns()
                r=self.solver(task,conflicts=conflicts,solver_name=name)
                value=r["status"]
                w=r["witness"]
                if value=="SAT_VERIFIED":
                    if not verify(task,w):
                        raise ValueError("invalid solver certificate")
                    witness=list(w)
                    status=value
                elif value not in ("UNRESOLVED","UNSAT_UNVERIFIED") or w is not None:
                    raise ValueError("invalid solver response")
                events.append({"phase":"execute","action":name,"observed_status":value,
                               "cost_ns":perf_counter_ns()-tick,"remaining":remaining})
                if witness is not None:
                    break
        # Feedback changes the next task's candidate set; no unverified
        # knowledge or persistent authorization is produced.
        changed=False
        if witness is not None:
            if not verify(task,witness):
                raise ValueError("invalid final certificate")
            if witness not in self.memory:
                self.memory.append(list(witness))
                self.memory=self.memory[-self.capacity:]
                self.generation+=1
                changed=True
        return {"schema":"strataloop.multiround.v1","sha256":sha,
                "perception":{"variables":n,"clauses":len(task["clauses"])},
                "events":events,"budget":budget,"remaining":remaining,
                "status":status,"witness":witness,"memory_changed":changed,
                "generation":self.generation,"elapsed_ns":perf_counter_ns()-start,
                "execution_authorized":False,"rsi_verified":False}
