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
        candidates=[("constant_one",[1]*n),("constant_zero",[0]*n)]
        candidates.extend(("memory",list(w)) for w in reversed(self.memory) if len(w)==n)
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
