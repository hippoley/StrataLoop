"""Connect observed runtime probes to bounded perception research.

A learned rule may only skip a probe, never assert satisfiability. Research
runs on explicit calibration batches; no automatic promotion from accuracy
alone. All audit costs, including research, are retained.
"""
from time import perf_counter_ns
from copy import deepcopy
import hashlib
import json
from .external_dimacs import parse,verify,solve
from .multiround_kernel import MultiRoundKernel
from .perception_frontier import ambiguity,predict
from .perception_counterexample import evolve,identity

class PerceptionRuntime:
    def __init__(self,solver=solve,shadow_interval=8):
        if type(shadow_interval) is not int or not 1<=shadow_interval<=64:
            raise ValueError('shadow interval')
        self.shadow_interval=shadow_interval
        self.tasks=0
        self.rollbacks=0
        self.last_study=None
        self.shadow_total_ns=0
        self.kernel=MultiRoundKernel(solver,adaptive=True)
        self.rows=[]
        self.rule=None
        self.solver=solver
        self.research_attempts=0

    def run(self,raw,sha,budget=4,conflicts=20000):
        start=perf_counter_ns()
        task=parse(raw,sha)
        self.tasks+=1
        active=self.rule
        result=self.kernel.run(raw,sha,budget,conflicts,probe_rule=active)
        observed=next((e for e in result["events"] if e["phase"]=="probe" and e["action"]=="constant_one"),None)
        shadow_ns=0
        # Reserve a separately accounted monitoring probe only on the
        # declared cadence and only when a rule is active.
        shadow=active is not None and observed is None and self.tasks%self.shadow_interval==0
        label=None
        if observed is not None or shadow:
            tick=perf_counter_ns()
            label=verify(task,[1]*task["n"])
            if shadow:
                shadow_ns=perf_counter_ns()-tick
                self.shadow_total_ns+=shadow_ns
            if observed is not None and label!=observed["verified"]:
                raise ValueError("runtime probe mismatch")
            key=identity(task)
            if not any(identity(r["task"])==key for r in self.rows):
                self.rows=(self.rows+[{"task":task,"label":label}])[-32:]
        rolled_back=active is not None and label is not None and predict(active,task)!=label
        if rolled_back:
            self.rule=None
            self.rollbacks+=1
            self.last_study=None
        result["perception_ambiguity"]=ambiguity(self.rows,[("n",),("m",)])
        result["research_needed"]=result["perception_ambiguity"]>0 and self._study_key()!=self.last_study
        result["rule_active"]=self.rule is not None
        result["shadow_probe"]=shadow
        result["shadow_ns"]=shadow_ns
        result["shadow_total_ns"]=self.shadow_total_ns
        result["rolled_back"]=rolled_back
        result["runtime_total_ns"]=perf_counter_ns()-start
        return result

    def _study_key(self):
        # Canonical evidence set plus incumbent; no dependence on byte
        # ordering, timings or external holdout selection.
        data={"rows":sorted((identity(r["task"]),r["label"]) for r in self.rows),
              "incumbent":self.rule}
        return hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()

    def _fork(self):
        k=MultiRoundKernel(self.solver,capacity=self.kernel.capacity,adaptive=True)
        for name in ("memory","statistics","policy_updates","generation","solver_order"):
            setattr(k,name,deepcopy(getattr(self.kernel,name)))
        return k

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
        study=self._study_key()
        if study==self.last_study:
            return {"status":"NO_NEW_EVIDENCE","promoted":False,"rsi_verified":False}
        start=perf_counter_ns()
        evidence=evolve(deepcopy(self.rows),validation,audit,rounds=2,budget=8,extra_excluded=ids)
        candidate=evidence["frozen_rule"]
        research_ns=perf_counter_ns()-start
        self.research_attempts+=1
        self.last_study=study
        baseline=self._fork()
        challenger=self._fork()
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
            self.last_study=self._study_key()
        return {"schema":"strataloop.perception-runtime.v1","status":"PROMOTED_IN_SCOPE" if promoted else "REJECTED",
                "promoted":promoted,"evidence":evidence,"verified":counts,
                "deployment_ns":totals,"research_ns":research_ns,"net_ns":net if complete else None,
                "study_total_ns":perf_counter_ns()-start,"prior_shadow_ns":self.shadow_total_ns,
                "comparison_scope":"paired inherited kernel state; study costs reported separately from estimated deployment savings",
                "execution_authorized":False,"rsi_verified":False}
