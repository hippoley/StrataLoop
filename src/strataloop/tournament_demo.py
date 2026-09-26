from .tournament import format_report, run_tournament


def main() -> None:
    results = run_tournament()
    print(format_report(results))
    print("\nReceipts for StrataLoop:")
    for receipt in results["strataloop"].receipts:
        print(
            f"- {receipt.failure_id}: {receipt.proposal.kind.value} "
            f"{receipt.before_score:.3f}->{receipt.heldout_score:.3f}, "
            f"regression={receipt.regression_delta:+.3f}, accepted={receipt.accepted}"
        )


if __name__ == "__main__":
    main()
