"""Administrative utility to resolve orphaned in-flight budget reservations into audited OUTCOME_UNKNOWN records.

Preserves:
1. Append-only ledger history (never rewrites existing records).
2. Conservative financial exposure (moves reserved amount to uncertain expenditure).
3. Cumulative effective expenditure unchanged.
4. Idempotent resolution.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from auditor.evaluation.budget_guard import (  # noqa: E402
    DEFAULT_PROJECT_LEDGER_PATH,
    BenchmarkBudgetGuard,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Administratively resolve orphaned DISPATCH_STARTED budget tickets into OUTCOME_UNKNOWN."
    )
    parser.add_argument(
        "--ticket-id",
        type=str,
        default=None,
        help="Specific reservation ticket ID to resolve (e.g. tkt-20457d5c).",
    )
    parser.add_argument(
        "--check-stale",
        action="store_true",
        help="List all orphaned DISPATCH_STARTED tickets currently present in the ledger without modifying it.",
    )
    parser.add_argument(
        "--ledger-path",
        type=Path,
        default=DEFAULT_PROJECT_LEDGER_PATH,
        help="Path to project budget ledger (default: data/results/.benchmark_budget_ledger.json).",
    )
    parser.add_argument(
        "--reason",
        type=str,
        default="Administratively transitioned orphaned DISPATCH_STARTED to OUTCOME_UNKNOWN; external billing status uncertain.",
        help="Audit explanation for this administrative resolution.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not args.ledger_path.exists():
        print(f"ERROR: Ledger file not found at {args.ledger_path}", file=sys.stderr)
        return 1

    guard = BenchmarkBudgetGuard(ledger_path=args.ledger_path)

    if args.check_stale:
        orphaned = guard.find_orphaned_dispatch_started_tickets()
        print(f"\nFound {len(orphaned)} orphaned DISPATCH_STARTED ticket(s) in {args.ledger_path}:")
        for rec in orphaned:
            print(
                f"  - Ticket: {rec.ticket_id:<14} | Unit: {rec.unit_id:<22} | "
                f"Attempt: {rec.attempt_index} | Reserved: ${rec.reserved_cost_usd:.6f} USD | Run: {rec.run_id}"
            )
        print(f"Current active reservations: ${guard.active_reservations_usd:.6f} USD")
        print(f"Current uncertain spend:     ${guard.total_uncertain_usd:.6f} USD")
        print(f"Cumulative effective spend:  ${guard.cumulative_effective_cost():.6f} USD\n")
        return 0

    if not args.ticket_id:
        print("ERROR: Specify --ticket-id <ticket_id> or --check-stale.", file=sys.stderr)
        return 1

    eff_before = guard.cumulative_effective_cost()
    active_before = guard.active_reservations_usd
    uncertain_before = guard.total_uncertain_usd

    try:
        resolved = guard.administratively_resolve_stale_dispatch_started(
            ticket_id=args.ticket_id,
            reason=args.reason,
            run_id="administrative_resolution",
        )
    except Exception as e:
        print(f"ERROR: Failed to resolve ticket {args.ticket_id}: {e}", file=sys.stderr)
        return 1

    if not resolved:
        print(f"Notice: Ticket {args.ticket_id} was already settled in a terminal state (no-op).")
        return 0

    eff_after = guard.cumulative_effective_cost()
    active_after = guard.active_reservations_usd
    uncertain_after = guard.total_uncertain_usd

    print(f"\nSuccessfully resolved ticket {args.ticket_id} to OUTCOME_UNKNOWN:")
    print(f"  Active reservations: ${active_before:.6f} -> ${active_after:.6f} USD")
    print(f"  Uncertain spend:     ${uncertain_before:.6f} -> ${uncertain_after:.6f} USD")
    print(f"  Cumulative effective: ${eff_before:.6f} -> ${eff_after:.6f} USD (strictly unchanged)\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
