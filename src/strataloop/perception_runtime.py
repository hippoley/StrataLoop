"""Connect observed runtime probes to bounded perception research.

A learned rule may only skip a probe, never assert satisfiability. Research
runs on explicit calibration batches; no automatic promotion from accuracy
alone. All audit costs, including research, are retained.
"""
from time import perf_counter_ns
from copy import deepcopy
from .external_dimacs import parse,verify,solve
from .multiround_kernel import MultiRoundKernel
from .perception_frontier import ambiguity,predict
from .perception_counterexample import evolve,identity

class PerceptionRuntime:
    def __init__(self,solver=solve):
        self.kernel=MultiRoundKernel(solver,adaptive=True)
        self.rows=[]
        self.rule=None
        self.solver=solver
        self.research_attempts=0

    def run(self,raw,sha,budget=4,conflicts=20000):
        task=parse(raw,sha)
        result=self.kernel.run(raw,sha,budget,conflicts,probe_rule=self.rule)
        for e in result["events"]:
            if e["phase"]=="probe" and e["action"]=="constant_one":
                label=verify(task,[1]*task["n"])
                if label!=e["verified"]:
                    raise ValueError("runtime probe mismatch")
                key=identity(task)
                if not any(identity(r["task"])==key for r in self.rows):
                    self.rows=(self.rows+[{"task":task,"label":label}])[-32:]
        result["perception_ambiguity"]=ambiguity(self.rows,[("n",),("m",)])
        result["research_needed"]=result["perception_ambiguity"]>0
        result["rule_active"]=self.rule is not None
        return result

    def investigate(self,validation,audit,deployment,budget=4,conflicts=20000):
        """Explicit research boundary; paired fresh kernels, no holdout reuse.

        One study is bounded to 16 deployment inputs. Promotion requires
        full verified coverage and pays for research plus candidate audit.
        Not a wall-clock guarantee or an RSI proof.
        """
        if not 1<=len(deployment)<=16:
            raise ValueError("deployment size")
        if not ambiguity(self.rows,[("n",),("m",)]):
            return {"status":"NO_RUNTIME_CONFLICT","promoted":False,"rsi_verified":False}
        inputs=[parse(raw,sha) for raw,sha in deployment]
        reserved={identity(x["task"]) for x in self.rows+validation+audit}
        ids=[identity(t) for t in inputs]
        if len(set(ids))!=len(ids) or reserved.intersection(ids):
            raise ValueError("deployment overlap")
        start=perf_counter_ns()
        evidence=evolve(deepcopy(self.rows),validation,audit,rounds=2,budget=8)
        candidate=evidence["frozen_rule"]
        research_ns=perf_counter_ns()-start
        self.research_attempts+=1
        baseline=MultiRoundKernel(self.solver,adaptive=True)
        challenger=MultiRoundKernel(self.solver,adaptive=True)
        totals={"baseline":0,"candidate":0}
        counts={"baseline":0,"candidate":0}
        for i,(raw,sha) in enumerate(deployment):
            arms=[("baseline",baseline,self.rule),("candidate",challenger,candidate)]
            if i%2:
                arms.reverse()
            for name,k,rule in arms:
                tick=perf_counter_ns()
                result=k.run(raw,sha,budget,conflicts,probe_rule=rule)
                if result["status"]=="SAT_VERIFIED":
                    if not verify(inputs[i],result["witness"]):
                        raise ValueError("deployment certificate")
                    counts[name]+=1
                totals[name]+=perf_counter_ns()-tick
        complete=all(v==len(deployment) for v in counts.values())
        net=totals["baseline"]-totals["candidate"]-research_ns
        promoted=complete and evidence["final_errors"]==0 and net>0
        if promoted:
            self.rule=deepcopy(candidate)
        return {"schema":"strataloop.perception-runtime.v1","status":"PROMOTED_IN_SCOPE" if promoted else "REJECTED",
                "promoted":promoted,"evidence":evidence,"verified":counts,
                "deployment_ns":totals,"research_ns":research_ns,"net_ns":net if complete else None,
                "execution_authorized":False,"rsi_verified":False}
