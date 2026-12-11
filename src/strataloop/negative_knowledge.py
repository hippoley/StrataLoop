"""Scope-bound negative research knowledge, with no timing oracle at dispatch.

A report is evidence about a finite workload, not a universal theorem.
Unknown scope or changed implementation defaults to incremental SAT.
Training and evaluation costs are reported separately and together.
"""
from dataclasses import dataclass
from statistics import median
from time import perf_counter_ns
import json
from .structural_comparison import arm
from .structural_reuse import workload
from .sat_probe import digest

CANDIDATES=("bounded","proposal")
BASELINE="incremental"
SCOPE="permuted-planted-3color:n60:32:v1"
REVISION="structural-comparison-v1"


@dataclass(frozen=True)
class Finding:
    scope: str
    revision: str
    action: str
    baseline_ns: tuple
    candidate_ns: tuple
    complete: bool

    def __post_init__(self):
        if self.action not in CANDIDATES or type(self.complete) is not bool:
            raise ValueError("action or completion")
        if (type(self.baseline_ns) is not tuple or type(self.candidate_ns) is not tuple
                or len(self.baseline_ns)!=len(self.candidate_ns)
                or any(type(n) is not int or n<=0 for n in self.baseline_ns+self.candidate_ns)):
            raise ValueError("invalid paired costs")

    def verdict(self):
        if not self.complete:
            return "reject"
        if len(self.baseline_ns)<3:
            return "unknown"
        if all(c>=b for b,c in zip(self.baseline_ns,self.candidate_ns)):
            return "reject"
        if all(100*c<=95*b for b,c in zip(self.baseline_ns,self.candidate_ns)):
            return "eligible"
        return "unknown"


def choose(findings,scope,revision):
    applicable=[f for f in findings if f.scope==scope and f.revision==revision]
    eligible=[]
    for action in CANDIDATES:
        rows=[f for f in applicable if f.action==action]
        # Conflicting or missing evidence cannot authorize extra search.
        if rows and all(f.verdict()=="eligible" for f in rows):
            eligible.append(action)
    return eligible[0] if eligible else BASELINE


def train(cohorts,runner=arm):
    start=perf_counter_ns()
    observations={m:[] for m in (BASELINE,)+CANDIDATES}
    for i,tasks in enumerate(cohorts):
        order=(BASELINE,)+CANDIDATES
        order=order[i%len(order):]+order[:i%len(order)]
        for m in order:
            r=runner(tasks,m)
            observations[m].append({"ns":r["elapsed_ns"],"complete":r["completed"]==len(tasks)})
    findings=tuple(Finding(SCOPE,REVISION,m,
                           tuple(x["ns"] for x in observations[BASELINE]),
                           tuple(x["ns"] for x in observations[m]),
                           all(x["complete"] for x in observations[BASELINE]+observations[m]))
                   for m in CANDIDATES)
    return findings,perf_counter_ns()-start


def deploy(cohorts,mode,findings,runner=arm):
    start=perf_counter_ns()
    records=[]
    for tasks in cohorts:
        action=choose(findings,SCOPE,REVISION) if mode=="inherited" else mode
        result=runner(tasks,action)
        records.append({"action":action,"result":result})
    return {"elapsed_ns":perf_counter_ns()-start,"records":records,
            "completed":sum(r["result"]["completed"] for r in records)}


def experiment():
    from dataclasses import asdict
    groups={}
    regimes=("related","independent","connected")
    modes=(BASELINE,"bounded","proposal","inherited")
    for seed in (9211,9227,9241):
        training=[workload(seed*10+i,r) for i,r in enumerate(regimes)]
        evaluation=[workload(seed*10+100+i,r) for i,r in enumerate(regimes)]
        findings,training_ns=train(training)
        trials=[{m:deploy(evaluation,m,findings) for m in modes[i:]+modes[:i]}
                for i in range(len(modes))]
        summary={m:{"median_deployment_ns":median(t[m]["elapsed_ns"] for t in trials),
                    "training_ns":training_ns if m=="inherited" else 0,
                    "median_total_ns":median(t[m]["elapsed_ns"] for t in trials)+(training_ns if m=="inherited" else 0),
                    "completed":[t[m]["completed"] for t in trials]}
                 for m in modes}
        groups[str(seed)]={"training":training,"evaluation":evaluation,
                           "training_sha256":digest(training),"evaluation_sha256":digest(evaluation),
                           "findings":[dict(asdict(f),verdict=f.verdict()) for f in findings],
                           "selected":choose(findings,SCOPE,REVISION),"trials":trials,"summary":summary}
    return {"schema":"strataloop.negative-knowledge.v1","groups":groups,
            "rsi_verified":False,"scope":"finite strategy rejection; no generalization guarantee"}


if __name__=="__main__":
    print(json.dumps(experiment(),sort_keys=True,allow_nan=False))
