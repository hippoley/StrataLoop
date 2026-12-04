"""Reproduce and summarize discovery experiments without hiding negative results."""
import json
from strataloop.law_refinement import experiment as refinement
from strataloop.feature_discovery import experiment as features
from strataloop.cross_family_discovery import experiment as cross_family


def main():
    reports = {"refinement": refinement(), "feature_discovery": features()}
    for name, r in reports.items():
        with open(name + "-report.json", "w", encoding="utf-8") as f:
            json.dump(r, f, sort_keys=True, allow_nan=False)
        print(json.dumps({"experiment": name, "status": r["status"],
                          "baseline_errors": r["baseline_errors"],
                          "candidate_errors": r.get("refined_errors", r.get("feature_errors")),
                          "audit_count": len(r["audit"]),
                          "total_ns": r["total_ns"],
                          "rsi_verified": r["rsi_verified"]}, sort_keys=True))

    report = cross_family()
    with open("cross_family-report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, sort_keys=True, allow_nan=False)
    print(json.dumps({"experiment": "cross_family", "status": report["status"],
                      "source_ns": report["source_ns"], "total_ns": report["total_ns"],
                      "arms": report["arms"], "calibration_ns": report["calibration_ns"],
                      "fixed_baselines_ns": report["fixed_baselines_ns"],
                      "cold_net_saving_ns": report["cold_net_saving_ns"],
                      "warm_net_saving_ns": report["warm_net_saving_ns"],
                      "cost_scope": report["cost_scope"], "rsi_verified": False}, sort_keys=True))


if __name__ == "__main__":
    main()
