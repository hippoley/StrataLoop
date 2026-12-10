"""Bounded multi-round SAT controller. Fixed probe/solver registry, no code mutation.

A unit is one certificate probe or solver invocation, not a wall-time guarantee.
Only verified SAT results contribute to the next task's bounded witness memory.
"""
from time import perf_counter_ns
from fractions import Fraction
from .external_dimacs import parse,verify,solve

class MultiRoundKernel:
    def __init__(self,solver=solve,capacity=8,adaptive=False):
        if type(adaptive) is not bool:
            raise ValueError('adaptive')
        self.adaptive=adaptive
        self.statistics={}
        self.policy_updates=0
        if type(capacity) is not int or not 1<=capacity<=64:
            raise ValueError("capacity")
        self.solver=solver
        self.capacity=capacity
        self.memory=[]
        self.solver_order=("g3","m22","g4")
        self.generation=0

    @staticmethod
    def _scope(task):
        # Bounded coarse context, not a claim of semantic equivalence.
        return (min(16,task["n"].bit_length()),min(20,len(task["clauses"]).bit_length()))

    def _score(self,scope,action):
        attempts,hits,total=self.statistics.get((scope,action),(0,0,0))
        # Use the SAME pseudo-observation count for success and cost:
        # ((hits+1)/(attempts+2)) / ((total+20000)/(attempts+2)).
        # A failure increases cost without adding a success, so it cannot
        # improve the score within a non-decaying observation interval.
        # Aging at 64 observations deliberately relaxes that property.
        return Fraction(hits+1,total+20000)

    def _observe(self,scope,action,success,cost):
        if not self.adaptive:
            return
        key=(scope,action)
        a,h,t=self.statistics.get(key,(0,0,0))
        if a>=64:
            a,h,t=a//2,h//2,t//2
        self.statistics[key]=(a+1,h+int(success),t+max(1,min(cost,10**12)))
        self.policy_updates+=1

    def run(self,raw,sha,budget=4,conflicts=20000,probe_rule=None):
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
        if probe_rule is not None:
            from .perception_frontier import predict
            if not predict(probe_rule,task):
                candidates=candidates[1:]
        candidates.extend(("memory",list(w)) for w in reversed(self.memory) if len(w)==n)
        scope=self._scope(task)
        seen=set()
        while candidates:
            if self.adaptive:
                candidates.sort(key=lambda x:self._score(scope,x[0]),reverse=True)
            kind,w=candidates.pop(0)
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
            cost=perf_counter_ns()-tick
            self._observe(scope,kind,valid,cost)
            events.append({"phase":"probe","action":kind,"verified":valid,
                           "cost_ns":cost,"remaining":remaining})
            if valid:
                witness=w
                status="SAT_VERIFIED"
                break
        if witness is None:
            solvers=list(self.solver_order)
            while solvers:
                if self.adaptive:
                    solvers.sort(key=lambda x:self._score(scope,x),reverse=True)
                name=solvers.pop(0)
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
                cost=perf_counter_ns()-tick
                self._observe(scope,name,value=="SAT_VERIFIED",cost)
                events.append({"phase":"execute","action":name,"observed_status":value,
                               "cost_ns":cost,"remaining":remaining})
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
                "generation":self.generation,"knowledge_generation":self.generation,
                "adaptive":self.adaptive,"policy_updates":self.policy_updates,"elapsed_ns":perf_counter_ns()-start,
                "execution_authorized":False,"rsi_verified":False}
