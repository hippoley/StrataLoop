from __future__ import annotations

import argparse
import json
from dataclasses import asdict

from .homeflow_eval import evaluate_homeflow_jsonl


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Compare HomeFlow target JSONL with actual/predicted GraphDelta JSONL "
            "and emit observed StrataLoop failures."
        )
    )
    parser.add_argument("targets")
    parser.add_argument("predictions")
    parser.add_argument(
        "--failures-out",
        help="Optional JSONL path for emitted FailureEpisode records.",
    )
    args = parser.parse_args()

    result = evaluate_homeflow_jsonl(args.targets, args.predictions)
    print(
        json.dumps(
            {
                "turns": result.report.turns,
                "predictions": result.report.predictions,
                "missing_predictions": result.report.missing_predictions,
                "correct": result.report.correct,
                "failures": result.report.failures,
                "accuracy": result.report.accuracy,
                "scenario_trials": result.report.scenario_trials,
                "scenario_failures": result.report.scenario_failures,
                "scenario_accuracy": result.report.scenario_accuracy,
                "mismatch_counts": result.report.mismatch_counts,
                "diagnostic_counts": result.report.diagnostic_counts,
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
    )

    if args.failures_out:
        with open(args.failures_out, "w", encoding="utf-8") as handle:
            for episode in result.episodes:
                handle.write(
                    json.dumps(
                        asdict(episode),
                        ensure_ascii=False,
                        sort_keys=True,
                    )
                    + "\n"
                )


if __name__ == "__main__":
    main()
