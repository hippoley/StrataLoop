"""Connect observed runtime probes to bounded perception research.

A learned rule may only skip a probe, never assert satisfiability. Research
runs on explicit calibration batches; no automatic promotion from accuracy
alone. All audit costs, including research, are retained.
"""
from time import perf_counter_ns
from copy import deepcopy
from statistics import median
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
        self.pending=None
        self.last_review=None
        self.last_certificates=None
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

    def investigate(self,validation,audit,deployment,budget=4,conflicts=20000,repeats=3,horizon=32):
        """Explicit research boundary; paired fresh kernels, no holdout reuse.

        One study is bounded to 16 deployment inputs. Promotion requires
        full verified coverage and pays for research plus candidate audit.
        Not a wall-clock guarantee or an RSI proof.
        """
        if type(horizon) is not int or not 1<=horizon<=128:
            raise ValueError("prospective horizon")
        if self.pending is not None:
            return {"status":"PROSPECTIVE_PENDING","promoted":False,"rsi_verified":False}
        if type(repeats) is not int or not 3<=repeats<=5:
            raise ValueError("comparison repeats")
        if not 1<=len(deployment)<=16:
            raise ValueError("deployment size")
        if not ambiguity(self.rows,[("n",),("m",)]):
            return {"status":"NO_RUNTIME_CONFLICT","promoted":False,"rsi_verified":False}
        start=perf_counter_ns()
        inputs=[parse(raw,sha) for raw,sha in deployment]
        reserved={identity(x["task"]) for x in self.rows+validation+audit}
        ids=[identity(t) for t in inputs]
        if len(set(ids))!=len(ids) or reserved.intersection(ids):
            raise ValueError("deployment overlap")
        study=self._study_key()
        if study==self.last_study:
            return {"status":"NO_NEW_EVIDENCE","promoted":False,"rsi_verified":False}
        evidence=evolve(deepcopy(self.rows),validation,audit,rounds=2,budget=8,extra_excluded=ids)
        candidate=evidence["frozen_rule"]
        research_ns=perf_counter_ns()-start
        self.research_attempts+=1
        self.last_study=study
        trials=[]
        for repeat in range(repeats):
            # Match full runtime state, including monitoring cadence and
            # rollback behavior. Do not reuse trial state across repeats.
            arms={}
            for name,rule in (("baseline",self.rule),("candidate",candidate)):
                k=PerceptionRuntime(self.solver,self.shadow_interval)
                k.kernel=self._fork()
                k.rows=deepcopy(self.rows)
                k.rule=deepcopy(rule)
                k.tasks=self.tasks
                k.last_study=self.last_study
                arms[name]=k
            totals={"baseline":0,"candidate":0}
            counts={"baseline":0,"candidate":0}
            for i,(raw,sha) in enumerate(deployment):
                order=("baseline","candidate") if (i+repeat)%2==0 else ("candidate","baseline")
                for name in order:
                    tick=perf_counter_ns()
                    result=arms[name].run(raw,sha,budget,conflicts)
                    if result["status"]=="SAT_VERIFIED":
                        if not verify(inputs[i],result["witness"]):
                            raise ValueError("deployment certificate")
                        counts[name]+=1
                    totals[name]+=perf_counter_ns()-tick
            complete=all(v==len(deployment) for v in counts.values())
            trials.append({"deployment_ns":totals,"verified":counts,"complete":complete,
                           "candidate_rollbacks":arms["candidate"].rollbacks,
                           "baseline_rollbacks":arms["baseline"].rollbacks,
                           "shadow_ns":{name:k.shadow_total_ns for name,k in arms.items()},
                           "saving_ns":totals["baseline"]-totals["candidate"]})
        complete=all(t["complete"] for t in trials)
        study_ns=perf_counter_ns()-start
        net=min(t["saving_ns"] for t in trials)-study_ns if complete else None
        totals={name:median(t["deployment_ns"][name] for t in trials) for name in ("baseline","candidate")}
        counts={name:min(t["verified"][name] for t in trials) for name in ("baseline","candidate")}
        eligible=complete and evidence["final_errors"]==0 and all(t["candidate_rollbacks"]==0 and t["saving_ns"]>0 for t in trials)
        # The study buys evidence, not deployment savings. Do not count any
        # comparison cohort toward the prospective ledger.
        if eligible:
            blocked=reserved|set(ids)
            for h in evidence["history"]:
                blocked.update(identity(p["observation"]["task"]) for p in h["search"]["probes"])
            challenger=PerceptionRuntime(self.solver,self.shadow_interval)
            challenger.kernel=self._fork()
            challenger.rows=deepcopy(self.rows)
            challenger.tasks=self.tasks
            challenger.rule=deepcopy(candidate)
            self.pending={"challenger":challenger,"incumbent":deepcopy(self.rule),
                          "blocked":blocked,"remaining":horizon,"horizon":horizon,
                          "net_ns":-study_ns,"study_ns":study_ns,"evidence_key":study,
                          "ledger":[],"budget":budget,"conflicts":conflicts}
        promoted=False
        return {"schema":"strataloop.perception-runtime.v1","status":"PROSPECTIVE_PENDING" if eligible else "REJECTED",
                "promoted":promoted,"evidence":evidence,"verified":counts,
                "deployment_ns":totals,"research_ns":research_ns,"net_ns":net if complete else None,
                "study_total_ns":study_ns,"prior_shadow_ns":self.shadow_total_ns,
                "trials":trials,"comparison_repeats":repeats,"prospective_horizon":horizon,
                "comparison_scope":"paired screening only; no screening savings credited toward prospective ledger",
                "execution_authorized":False,"rsi_verified":False}


    def bind_consumer_policy(self,policy_raw):
        """Bind a separately supplied ordered manifest before the first step.

        This checks consistency, not the identity or independence of its owner.
        """
        from .bound_evidence import decode
        from .prospective_review import fields,digest,integer
        p=self.pending
        if p is None or p["remaining"]!=p["horizon"] or "policy" in p:
            raise ValueError("policy binding requires a fresh study")
        policy=decode(policy_raw)
        fields(policy,"schema study_key horizon input_sha256 study_ns candidate_rule incumbent_rule")
        if policy["schema"]!="strataloop.prospective-policy.v1":
            raise ValueError("policy schema")
        digest(policy["study_key"])
        integer(policy["horizon"],1,128)
        integer(policy["study_ns"],1,10**15)
        expected={"study_key":p["evidence_key"],"horizon":p["horizon"],
                  "study_ns":p["study_ns"],"candidate_rule":p["challenger"].rule,
                  "incumbent_rule":p["incumbent"]}
        for k,v in expected.items():
            if json.dumps(policy[k],sort_keys=True)!=json.dumps(v,sort_keys=True):
                raise ValueError("policy binding: "+k)
        ids=policy["input_sha256"]
        if type(ids) is not list or len(ids)!=p["horizon"] or len(set(digest(x) for x in ids))!=len(ids):
            raise ValueError("policy inputs")
        p["policy"]=tuple(ids)
        return hashlib.sha256(policy_raw).hexdigest()

    def prospective_step(self,raw,sha,budget=4,conflicts=20000):
        """One previously unseen input; incumbent remains the live result.

        Paired counterfactual timings estimate deployment economics; the extra
        shadow execution is separately reported as actual evaluation overhead.
        No production savings or recursive improvement are asserted.
        """
        p=self.pending
        if p is None:
            raise ValueError("no prospective study")
        if self.rule!=p["incumbent"]:
            self.pending=None
            return {"status":"INCUMBENT_CHANGED","promoted":False,"rsi_verified":False}
        if ("budget" in p and budget!=p["budget"]) or ("conflicts" in p and conflicts!=p["conflicts"]):
            raise ValueError("prospective budget changed")
        if "policy" in p and sha!=p["policy"][p["horizon"]-p["remaining"]]:
            raise ValueError("unexpected consumer input")
        task=parse(raw,sha)
        key=identity(task)
        if key in p["blocked"]:
            raise ValueError("reused prospective input")
        p["blocked"].add(key)
        candidate=p["challenger"]
        frozen_rule=deepcopy(candidate.rule)
        results={}
        costs={}
        order=(("baseline",self),("candidate",candidate))
        if p["remaining"]%2:
            order=order[::-1]
        for name,arm in order:
            tick=perf_counter_ns()
            result=arm.run(raw,sha,budget,conflicts)
            if result["status"]=="SAT_VERIFIED" and not verify(task,result["witness"]):
                self.pending=None
                raise ValueError("invalid prospective certificate")
            results[name]=result
            costs[name]=perf_counter_ns()-tick
        p["remaining"]-=1
        complete=all(x["status"]=="SAT_VERIFIED" for x in results.values())
        stable=not any(x["rolled_back"] for x in results.values())
        if complete and stable:
            p["net_ns"]+=costs["baseline"]-costs["candidate"]
        # This ledger estimates alternative-path savings. Actual parallel
        # evaluation overhead is not concealed as realized savings.
        final=p["remaining"]==0
        eligible=complete and stable and final and p["net_ns"]>0
        ledger=p.setdefault("ledger",[])
        ledger.append({"input_sha256":sha,"baseline_ns":costs["baseline"],
                       "candidate_ns":costs["candidate"],"complete":complete,"stable":stable})
        pairs=p.setdefault("certificate_pairs",[])
        pairs.append({"input_sha256":sha,
                      "baseline_witness":deepcopy(results["baseline"]["witness"]),
                      "candidate_witness":deepcopy(results["candidate"]["witness"])})
        status="PROSPECTIVE_PENDING"
        if not complete or not stable or final:
            self.pending=None
            status="ELIGIBLE_FOR_REVIEW" if eligible else "REJECTED"
            # Retain a review artifact even after clearing the live trial.
            # Reported timings are not authenticated; this is not a portable
            # proof or permission to install the rule.
            self.last_review={"schema":"strataloop.prospective-review.v1",
                              "study_key":p["evidence_key"],"candidate_rule":frozen_rule,
                              "incumbent_rule":deepcopy(p["incumbent"]),
                              "horizon":p["horizon"],"study_ns":p["study_ns"],
                              "estimated_net_ns":p["net_ns"],"observations":deepcopy(ledger),
                              "status":status,"timing_authenticated":False,
                              "execution_authorized":False,"rsi_verified":False}
            self.last_certificates={"schema":"strataloop.prospective-sat-certificates.v1",
                                    "study_key":p["evidence_key"],"pairs":deepcopy(pairs)}
        return {"status":status,"promoted":False,"eligible_for_review":eligible,
                "remaining":p["remaining"],"estimated_net_ns":p["net_ns"],
                "review":deepcopy(self.last_review) if self.pending is None else None,
                "certificates":deepcopy(self.last_certificates) if self.pending is None else None,
                "paired_cost_ns":costs,"actual_pair_cost_ns":sum(costs.values()),
                "incumbent_result":results["baseline"],"candidate_result":results["candidate"],
                "execution_authorized":False,"rsi_verified":False}
