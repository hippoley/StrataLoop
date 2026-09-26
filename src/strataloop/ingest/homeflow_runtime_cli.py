from __future__ import annotations

import argparse
import json
from dataclasses import asdict

from .homeflow import iter_homeflow_jsonl
from .homeflow_runtime import (
    evaluate_runtime_observations,
    load_runtime_observation_jsonl,
)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Evaluate NLUSLOT/HomeFlow runtime observations separately from "
            "text-to-GraphDelta semantic correctness."
        )
    )
    parser.add_argument("targets")
    parser.add_argument("predictions")
    parser.add_argument(
        "--failures-out",
        help="Optional JSONL path for runtime FailureEpisode records.",
    )
    args = parser.parse_args()

    targets = list(iter_homeflow_jsonl(args.targets))
    observations = load_runtime_observation_jsonl(args.predictions)
    result = evaluate_runtime_observations(targets, observations)

    print(
        json.dumps(
            {
                "target_turns": result.report.target_turns,
                "observed_turns": result.report.observed_turns,
                "missing_observations": result.report.missing_observations,
                "failures": result.report.failures,
                "reason_counts": result.report.reason_counts,
                "scenario_trials": result.report.scenario_trials,
                "scenario_failures": result.report.scenario_failures,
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
