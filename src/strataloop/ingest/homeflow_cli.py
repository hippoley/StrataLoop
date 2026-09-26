from __future__ import annotations

import argparse
import json

from .homeflow import iter_homeflow_jsonl, profile_homeflow
from .provenance import sha256_file


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Profile a HomeFlow JSONL corpus without uploading it."
    )
    parser.add_argument("path")
    args = parser.parse_args()

    profile = profile_homeflow(iter_homeflow_jsonl(args.path))
    print(
        json.dumps(
            {
                "sha256": sha256_file(args.path),
                "turns": profile.turns,
                "conversations": profile.conversations,
                "multi_turn_conversations": profile.multi_turn_conversations,
                "scenario_counts": profile.scenario_counts,
                "operation_counts": profile.operation_counts,
                "risk_counts": profile.risk_counts,
                "streaming_turns": profile.streaming_turns,
                "must_not_execute_turns": profile.must_not_execute_turns,
                "need_clarification_turns": profile.need_clarification_turns,
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
