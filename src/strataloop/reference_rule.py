"""Separately implemented reference for the finite graph-rule grammar.

No calls to producer feature extraction, fitting or prediction.
This is implementation diversity, not independent authorship.
"""
from fractions import Fraction


def vector(tasks):
    sets=[{tuple(edge) for edge in task["edges"]} for task in tasks]
    pairs=list(zip(sets[:-1],sets[1:]))
    a=Fraction(sum(left!=right for left,right in pairs),max(1,len(pairs)))
    b=Fraction(sum(len(left-right)+len(right-left) for left,right in pairs),
               max(1,sum(len(left|right) for left,right in pairs)))
    return {"change_rate":a,"clause_distance":b,"joint_drift":a*b,"combined_drift":a+b}


def decide(rule,tasks):
    if "constant" in rule:
        return rule["constant"]
    value=vector(tasks)[rule["feature"]]
    threshold=Fraction(rule["threshold"][0],rule["threshold"][1])
    return value>=threshold if rule["increasing"] else value<threshold


def reference_fit(rows,names):
    if not rows:
        raise ValueError("empty calibration")
    values=[vector(row["tasks"]) for row in rows]
    labels=[row["beneficial"] for row in rows]
    scored=[]
    def add(rule,predictions):
        errors=sum(int(a!=b) for a,b in zip(predictions,labels))
        scored.append((errors,len(rule),str(rule),rule))
    for constant in (False,True):
        add({"constant":constant},[constant]*len(rows))
    for name in names:
        distinct=sorted(set(v[name] for v in values))
        for cut in distinct[1:]:
            for increasing in (False,True):
                rule={"feature":name,"threshold":[cut.numerator,cut.denominator],
                      "increasing":increasing}
                add(rule,[v[name]>=cut if increasing else v[name]<cut for v in values])
    winner=min(scored,key=lambda x:x[:3])
    return {"rule":winner[3],"errors":winner[0],"candidate_count":len(scored)}
